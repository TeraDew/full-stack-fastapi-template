import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from tests.utils.tag import create_random_tag


def test_create_tag(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    data = {"title": "Foo", "description": "Fighters"}
    response = client.post(
        f"{settings.API_V1_STR}/tags/",
        headers=superuser_token_headers,
        json=data,
    )
    assert response.status_code == 200
    content = response.json()
    assert content["title"] == data["title"]
    assert content["description"] == data["description"]
    assert "id" in content
    assert "owner_id" in content


def test_read_tag(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    tag = create_random_tag(db)
    response = client.get(
        f"{settings.API_V1_STR}/tags/{tag.id}",
        headers=superuser_token_headers,
    )
    assert response.status_code == 200
    content = response.json()
    assert content["title"] == tag.title
    assert content["description"] == tag.description
    assert content["id"] == str(tag.id)
    assert content["owner_id"] == str(tag.owner_id)


def test_read_tag_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    response = client.get(
        f"{settings.API_V1_STR}/tags/{uuid.uuid4()}",
        headers=superuser_token_headers,
    )
    assert response.status_code == 404
    content = response.json()
    assert content["detail"] == "Tag not found"


def test_read_tag_not_enough_permissions(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    tag = create_random_tag(db)
    response = client.get(
        f"{settings.API_V1_STR}/tags/{tag.id}",
        headers=normal_user_token_headers,
    )
    assert response.status_code == 403
    content = response.json()
    assert content["detail"] == "Not enough permissions"


def test_read_tags(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    create_random_tag(db)
    create_random_tag(db)
    response = client.get(
        f"{settings.API_V1_STR}/tags/",
        headers=superuser_token_headers,
    )
    assert response.status_code == 200
    content = response.json()
    assert len(content["data"]) >= 2


def test_update_tag(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    tag = create_random_tag(db)
    data = {"title": "Updated title", "description": "Updated description"}
    response = client.put(
        f"{settings.API_V1_STR}/tags/{tag.id}",
        headers=superuser_token_headers,
        json=data,
    )
    assert response.status_code == 200
    content = response.json()
    assert content["title"] == data["title"]
    assert content["description"] == data["description"]
    assert content["id"] == str(tag.id)
    assert content["owner_id"] == str(tag.owner_id)


def test_update_tag_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    data = {"title": "Updated title", "description": "Updated description"}
    response = client.put(
        f"{settings.API_V1_STR}/tags/{uuid.uuid4()}",
        headers=superuser_token_headers,
        json=data,
    )
    assert response.status_code == 404
    content = response.json()
    assert content["detail"] == "Tag not found"


def test_update_tag_not_enough_permissions(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    tag = create_random_tag(db)
    data = {"title": "Updated title", "description": "Updated description"}
    response = client.put(
        f"{settings.API_V1_STR}/tags/{tag.id}",
        headers=normal_user_token_headers,
        json=data,
    )
    assert response.status_code == 403
    content = response.json()
    assert content["detail"] == "Not enough permissions"


def test_delete_tag(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    tag = create_random_tag(db)
    response = client.delete(
        f"{settings.API_V1_STR}/tags/{tag.id}",
        headers=superuser_token_headers,
    )
    assert response.status_code == 200
    content = response.json()
    assert content["message"] == "Tag deleted successfully"


def test_delete_tag_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    response = client.delete(
        f"{settings.API_V1_STR}/tags/{uuid.uuid4()}",
        headers=superuser_token_headers,
    )
    assert response.status_code == 404
    content = response.json()
    assert content["detail"] == "Tag not found"


def test_delete_tag_not_enough_permissions(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    tag = create_random_tag(db)
    response = client.delete(
        f"{settings.API_V1_STR}/tags/{tag.id}",
        headers=normal_user_token_headers,
    )
    assert response.status_code == 403
    content = response.json()
    assert content["detail"] == "Not enough permissions"
