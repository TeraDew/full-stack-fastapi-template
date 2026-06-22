from fastapi.testclient import TestClient
from sqlmodel import Session

from app import crud
from app.core.config import settings
from tests.utils.control_point import create_random_control_point
from tests.utils.tag import create_random_tag


def test_create_control_point_with_tags(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    # 1. 先生存两个临时的 Tag 用于绑定
    tag1 = create_random_tag(db)
    tag2 = create_random_tag(db)

    data = {
        "pt_title": "测试控制点-01",
        "pt_level": "二等",
        "address": "科技园南区",
        "clean_coords": {
            "x": "2105000.0",
            "y": 405000.0,
            "lon": 114.0,
            "lat": 22.5,
            "height": 12.3,
        },
        "images": ["/img1.jpg"],
    }

    # 2. 模拟前端通过 URL Query 传入 tag_ids
    response = client.post(
        f"{settings.API_V1_STR}/control-points/",
        headers=superuser_token_headers,
        params={"tag_ids": [str(tag1.id), str(tag2.id)]},
        json=data,
    )

    assert response.status_code == 200
    content = response.json()
    assert content["pt_title"] == data["pt_title"]
    assert "id" in content
    # 验证是否成功关联并返回了 tags 列表
    assert len(content["tags"]) == 2
    returned_tag_ids = [t["id"] for t in content["tags"]]
    assert str(tag1.id) in returned_tag_ids


def test_create_control_point_success(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    """测试提供完全合法的数据时，应当成功创建并返回"""
    tag = create_random_tag(db)

    correct_data = {
        "pt_title": "正规控制点-01",
        "clean_coords": {
            "x": 241500.0,  # 标准的 float
            "y": 405000.0,
        },
    }

    response = client.post(
        f"{settings.API_V1_STR}/control-points/",
        headers=superuser_token_headers,
        params={"tag_ids": [str(tag.id)]},
        json=correct_data,
    )

    # 期待绿灯通行
    assert response.status_code == 200
    content = response.json()
    assert content["pt_title"] == correct_data["pt_title"]

    # 💥 关键验证：如果改了 ControlPointPublic 覆盖，这里拿到的必须也是标准的结构化对象，而不是裸字典
    assert "x" in content["clean_coords"]
    assert content["clean_coords"]["x"] == 241500.0


def test_create_control_point_invalid_coords(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    """测试提供非法坐标数据时，FastAPI 应当在入口处硬性拦截"""

    bad_data = {
        "pt_title": "坏点位-02",
        "clean_coords": {
            "x": "一串根本无法转成数字的非法文本",  # 👈 故意下毒
            "y": 405000.0,
        },
    }

    response = client.post(
        f"{settings.API_V1_STR}/control-points/",
        headers=superuser_token_headers,
        json=bad_data,
    )

    # 🚨 这里的断言是灵魂！我们不期待 200，我们专门期待它返回 422 (参数错误)
    assert response.status_code == 422

    # 进一步甚至可以验证报错信息里是否准确提到了是 x 字段出错了
    error_detail = response.json()["detail"]
    assert error_detail[0]["loc"] == ["body", "clean_coords", "x"]
    assert (
        error_detail[0]["msg"]
        == "Input should be a valid number, unable to parse string as a number"
    )


def test_read_control_point_by_id(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    cp = create_random_control_point(db)

    response = client.get(
        f"{settings.API_V1_STR}/control-points/{cp.id}",
        headers=superuser_token_headers,
    )
    assert response.status_code == 200
    content = response.json()
    assert content["pt_title"] == cp.pt_title
    assert content["id"] == str(cp.id)


def test_read_control_points_permission_isolation(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    """
    测试数据隔离：普通用户请求列表时，不应该看到别人创建的控制点
    """
    # 1. 获取当前登录普通用户的 ID (从 db 或者是通过请求 me 接口，这里为了隔离我们直接创建属于其他人的数据)
    other_cp = create_random_control_point(db)  # 创建一个属于随机新用户的点

    # 2. 用 normal_user 令牌请求列表
    response = client.get(
        f"{settings.API_V1_STR}/control-points/",
        headers=normal_user_token_headers,
    )
    assert response.status_code == 200
    content = response.json()

    # 3. 确保返回的数据列表里，不包含刚才那个属于别人的点
    for item in content["data"]:
        assert item["id"] != str(other_cp.id)


def test_read_control_points_as_superuser_sees_specific_other_points(
    client: TestClient,
    db: Session,
    superuser_token_headers: dict[str, str],
    normal_user_token_headers: dict[str, str],
) -> None:
    normal_user = crud.get_user_by_email(session=db, email=settings.EMAIL_TEST_USER)
    assert normal_user is not None
    other_cp_1 = create_random_control_point(db, owner_id=normal_user.id)
    other_cp_2 = create_random_control_point(db, owner_id=normal_user.id)

    response = client.get(
        f"{settings.API_V1_STR}/control-points/",
        headers=superuser_token_headers,
    )
    assert response.status_code == 200
    content = response.json()

    assert len(content["data"]) >= 2

    cp_list = [x["id"] for x in content["data"]]

    assert str(other_cp_1.id) in cp_list
    assert str(other_cp_2.id) in cp_list


def test_update_control_point_and_tags(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    # 1. 创建带有一个旧标签的控制点
    old_tag = create_random_tag(db)
    new_tag = create_random_tag(db)
    cp = create_random_control_point(db, tag_ids=[old_tag.id])

    # 2. 更新控制点名字，并更改绑定的标签为 new_tag
    update_data = {
        "pt_title": "新改的控制点名称",
        "tag_ids": [
            str(new_tag.id)
        ],  # 你的路由代码里有对入参 tag_ids 的 pop 和清除逻辑
        "clean_coords": {
            "x": 241500.0,  # 标准的 float
            "y": 405000.0,
        },
    }

    response = client.put(
        f"{settings.API_V1_STR}/control-points/{cp.id}",
        headers=superuser_token_headers,
        json=update_data,
    )
    assert response.status_code == 200
    content = response.json()
    assert content["pt_title"] == update_data["pt_title"]

    # 3. 验证通过 read 接口查出来的 tags 是不是已经变更为新的了
    response_get = client.get(
        f"{settings.API_V1_STR}/control-points/{cp.id}",
        headers=superuser_token_headers,
    )
    content_get = response_get.json()
    returned_tag_ids = [t["id"] for t in content_get["tags"]]
    assert str(new_tag.id) in returned_tag_ids
    assert str(old_tag.id) not in returned_tag_ids


def test_update_control_point_and_tags_permission_isolation(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    # 1. 创建带有一个旧标签的控制点
    old_tag = create_random_tag(db)
    new_tag = create_random_tag(db)
    cp = create_random_control_point(db, tag_ids=[old_tag.id])

    # 2. 更新控制点名字，并更改绑定的标签为 new_tag
    update_data = {
        "pt_title": "新改的控制点名称",
        "tag_ids": [
            str(new_tag.id)
        ],  # 你的路由代码里有对入参 tag_ids 的 pop 和清除逻辑
        "clean_coords": {
            "x": 241500.0,  # 标准的 float
            "y": 405000.0,
        },
    }

    response = client.put(
        f"{settings.API_V1_STR}/control-points/{cp.id}",
        headers=normal_user_token_headers,
        json=update_data,
    )
    assert response.status_code == 403
    content = response.json()
    assert content["detail"] == "Not enough permissions"


def test_delete_control_point(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    cp = create_random_control_point(db)

    response = client.delete(
        f"{settings.API_V1_STR}/control-points/{cp.id}",
        headers=superuser_token_headers,
    )
    assert response.status_code == 200
    assert response.json()["message"] == "Control point deleted successfully"

    # 再次查询应该 404
    response_missing = client.get(
        f"{settings.API_V1_STR}/control-points/{cp.id}",
        headers=superuser_token_headers,
    )
    assert response_missing.status_code == 404
