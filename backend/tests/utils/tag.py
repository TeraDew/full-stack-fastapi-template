from sqlmodel import Session

from app import crud
from app.models import Tag, TagCreate
from tests.utils.user import create_random_user
from tests.utils.utils import random_lower_string


def create_random_tag(db: Session) -> Tag:
    user = create_random_user(db)
    owner_id = user.id
    assert owner_id is not None
    title = random_lower_string()
    description = random_lower_string()
    tag_in = TagCreate(title=title, description=description)
    return crud.create_tag(session=db, tag_in=tag_in, owner_id=owner_id)
