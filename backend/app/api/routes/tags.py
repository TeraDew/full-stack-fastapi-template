import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from sqlalchemy import or_
from sqlmodel import col, func, select

from app.api.deps import CurrentUser, SessionDep
from app.models import (
    Message,
    Tag,
    TagCreate,
    TagPublic,
    TagsPublic,
    TagUpdate,
    User,
    UserTagLink,
)

router = APIRouter(prefix="/tags", tags=["tags"])


@router.get("/", response_model=TagsPublic)
def read_tags(
    session: SessionDep, current_user: CurrentUser, skip: int = 0, limit: int = 100
) -> Any:
    """
    Retrieve tags.
    """

    if current_user.is_superuser:
        count_statement = select(func.count()).select_from(Tag)
        count = session.exec(count_statement).one()
        statement = (
            select(Tag).order_by(col(Tag.created_at).desc()).offset(skip).limit(limit)
        )
        tags = session.exec(statement).all()
    else:
        count_statement = (
            select(func.count(func.distinct(Tag.id)))
            .select_from(Tag)
            .outerjoin(UserTagLink)
            .where(
                or_(
                    Tag.owner_id == current_user.id,
                    UserTagLink.user_id == current_user.id,
                )
            )
        )
        count = session.exec(count_statement).one()
        statement = (
            select(Tag)
            .outerjoin(UserTagLink)
            .where(
                or_(
                    Tag.owner_id == current_user.id,
                    UserTagLink.user_id == current_user.id,
                )
            )
            .group_by(Tag.id)
            .order_by(col(Tag.created_at).desc())
            .offset(skip)
            .limit(limit)
        )
        tags = session.exec(statement).all()

    tags_public = [TagPublic.model_validate(tag) for tag in tags]
    return TagsPublic(data=tags_public, count=count)


@router.get("/{id}", response_model=TagPublic)
def read_tag(session: SessionDep, current_user: CurrentUser, id: uuid.UUID) -> Any:
    """
    Get tag by ID.
    """
    tag = session.get(Tag, id)
    if not tag:
        raise HTTPException(status_code=404, detail="Tag not found")
    if (
        not current_user.is_superuser
        and (tag.owner_id != current_user.id)
        and current_user not in tag.shared_users
    ):
        raise HTTPException(status_code=403, detail="Not enough permissions")
    return tag


@router.post("/", response_model=TagPublic)
def create_tag(
    *, session: SessionDep, current_user: CurrentUser, tag_in: TagCreate
) -> Any:
    """
    Create new tag.
    """
    tag = Tag.model_validate(tag_in, update={"owner_id": current_user.id})
    session.add(tag)
    session.commit()
    session.refresh(tag)
    return tag


@router.put("/{id}", response_model=TagPublic)
def update_tag(
    *,
    session: SessionDep,
    current_user: CurrentUser,
    id: uuid.UUID,
    tag_in: TagUpdate,
) -> Any:
    """
    Update a tag.
    """
    tag = session.get(Tag, id)
    if not tag:
        raise HTTPException(status_code=404, detail="Tag not found")
    if not current_user.is_superuser and (tag.owner_id != current_user.id):
        raise HTTPException(status_code=403, detail="Not enough permissions")
    update_dict = tag_in.model_dump(exclude_unset=True)

    if "shared_user_ids" in update_dict:
        user_ids = update_dict.pop("shared_user_ids")
        statement = select(User).where(User.id.in_(user_ids))
        db_users = session.scalars(statement).all()
        tag.shared_users.clear()
        tag.shared_users.extend(db_users)

    tag.sqlmodel_update(update_dict)
    session.add(tag)
    session.commit()
    session.refresh(tag)
    return tag


@router.delete("/{id}")
def delete_tag(
    session: SessionDep, current_user: CurrentUser, id: uuid.UUID
) -> Message:
    """
    Delete an tag.
    """
    tag = session.get(Tag, id)
    if not tag:
        raise HTTPException(status_code=404, detail="Tag not found")
    if not current_user.is_superuser and (tag.owner_id != current_user.id):
        raise HTTPException(status_code=403, detail="Not enough permissions")
    session.delete(tag)
    session.commit()
    return Message(message="Tag deleted successfully")
