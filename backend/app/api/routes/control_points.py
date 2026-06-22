import uuid
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import or_
from sqlmodel import col, func, select

from app import crud
from app.api.deps import CurrentUser, SessionDep
from app.models import (
    ControlPoint,
    ControlPointCreate,
    ControlPointPublic,
    ControlPointsPublic,
    ControlPointTagLink,
    ControlPointUpdate,
    Message,
    Tag,
    UserTagLink,
)

router = APIRouter(prefix="/control-points", tags=["control-points"])


@router.get("/", response_model=ControlPointsPublic)
def read_control_points(
    session: SessionDep, current_user: CurrentUser, skip: int = 0, limit: int = 100
) -> Any:
    """
    获取当前用户的所有控制点列表（包含各点的标签信息）
    """
    # 1. 查列表
    if current_user.is_superuser:
        count_statement = select(func.count()).select_from(ControlPoint)
        count = session.exec(count_statement).one()
        statement = (
            select(ControlPoint)
            .order_by(col(ControlPoint.created_at).desc())
            .offset(skip)
            .limit(limit)
        )
        control_points = session.exec(statement).all()

    else:
        count_statement = (
            select(func.count(func.distinct(ControlPoint.id)))
            .select_from(ControlPoint)
            .outerjoin(ControlPointTagLink)
            .outerjoin(UserTagLink, ControlPointTagLink.tag_id == UserTagLink.tag_id)
            .where(
                or_(
                    ControlPoint.owner_id == current_user.id,
                    UserTagLink.user_id == current_user.id,
                )  # type: ignore[arg-type]
            )
        )
        count = session.exec(count_statement).one()
        statement = (
            select(ControlPoint)
            .outerjoin(ControlPointTagLink)
            .outerjoin(UserTagLink, ControlPointTagLink.tag_id == UserTagLink.tag_id)
            .where(
                or_(
                    ControlPoint.owner_id == current_user.id,
                    UserTagLink.user_id == current_user.id,
                )
            )
            .group_by(ControlPoint.id)
            .order_by(col(ControlPoint.created_at).desc())
            .offset(skip)
            .limit(limit)
        )
        control_points = session.exec(statement).all()

    # 2. 查总数
    control_point_public = [
        ControlPointPublic.model_validate(cp) for cp in control_points
    ]

    return ControlPointsPublic(data=control_point_public, count=count)


@router.get("/{id}", response_model=ControlPointPublic)
def read_control_point(session: SessionDep, current_user: CurrentUser, id: uuid.UUID):
    """
    获取特定ID的控制点（包含各点的标签信息）
    """
    control_point = session.get(ControlPoint, id)
    if not control_point:
        raise HTTPException(status_code=404, detail="Control point not found")
    if not current_user.is_superuser and (control_point.owner_id != current_user.id):
        allowed_user_ids = {
            u.id for tag in control_point.tags for u in tag.shared_users
        }
        if current_user.id not in allowed_user_ids:
            raise HTTPException(status_code=403, detail="Not enough permissions")
    return control_point


@router.post("/", response_model=ControlPointPublic)
def create_control_point(
    *,
    session: SessionDep,
    current_user: CurrentUser,
    cp_in: ControlPointCreate,
    # 允许前端在 URL 或者是 Body 里传入一组 tag 的 uuid（选填）
    tag_ids: list[uuid.UUID] = Query(default=[]),
) -> Any:
    """
    创建控制点接口（支持同步绑定标签）
    """
    # 直接调用刚才写好的 crud，优雅、省心
    control_point = crud.create_control_point(
        session=session,
        control_point_in=cp_in,
        tag_ids=tag_ids,
        owner_id=current_user.id,
    )
    return control_point


@router.put("/{id}", response_model=ControlPointPublic)
def update_control_point(
    *,
    session: SessionDep,
    current_user: CurrentUser,
    id: uuid.UUID,
    control_point_in: ControlPointUpdate,
) -> Any:
    """
    Update a control point.
    """
    db_control_point = session.get(ControlPoint, id)
    if not db_control_point:
        raise HTTPException(status_code=404, detail="Control point not found")
    if not current_user.is_superuser and (db_control_point.owner_id != current_user.id):
        raise HTTPException(status_code=403, detail="Not enough permissions")
    update_dict = control_point_in.model_dump(exclude_unset=True)

    # 2. 💡 核心拦截：同样在更新时检查并转换
    clean_coords_val = update_dict.get("clean_coords")
    if clean_coords_val is not None and isinstance(clean_coords_val, dict):
        current_coords = db_control_point.clean_coords or {}
        merged_coords = current_coords | clean_coords_val
        update_dict["clean_coords"] = merged_coords

    if "tag_ids" in update_dict:
        tag_ids = update_dict.pop("tag_ids")
        if tag_ids is not None:
            statement = select(Tag).where(Tag.id.in_(tag_ids))
            new_tags = session.scalars(statement).all()
            db_control_point.tags.clear()
            db_control_point.tags.extend(new_tags)
    db_control_point.sqlmodel_update(update_dict)
    session.add(db_control_point)
    session.commit()
    session.refresh(db_control_point)
    return db_control_point


@router.delete("/{id}")
def delete_control_point(
    session: SessionDep, current_user: CurrentUser, id: uuid.UUID
) -> Message:
    """
    Delete an tag.
    """
    control_point = session.get(ControlPoint, id)
    if not control_point:
        raise HTTPException(status_code=404, detail="Control point not found")
    if not current_user.is_superuser and (control_point.owner_id != current_user.id):
        raise HTTPException(status_code=403, detail="Not enough permissions")
    session.delete(control_point)
    session.commit()
    return Message(message="Control point deleted successfully")
