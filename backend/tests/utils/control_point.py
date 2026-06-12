import uuid
from datetime import date

from sqlmodel import Session

from app import crud
from app.models import CleanCoordsModel, ControlPoint, ControlPointCreate
from tests.utils.user import create_random_user
from tests.utils.utils import random_lower_string


def create_random_control_point(
    db: Session, owner_id: uuid.UUID | None = None, tag_ids: list[uuid.UUID] = []
) -> ControlPoint:
    if owner_id is None:
        user = create_random_user(db)
        owner_id = user.id

    assert owner_id is not None

    pt_title = random_lower_string()
    cp_in = ControlPointCreate(
        pt_title=pt_title,
        pt_level="一等",
        bury_date=date(2026, 6, 1),
        bury_corp=random_lower_string(),
        survey_corp=random_lower_string(),
        coords="B: 22, L: 114",
        clean_coords=CleanCoordsModel(lon=114.12, lat=22.34, height=50.0),
        address=random_lower_string(),
        sighting="良好",
        marker_type="混凝土标石",
        material="铜质中心标",
        status="踏勘合格",
        checker_name="杨工",
        remark="测试备注",
        img_location_sketch="/path/sketch.png",
        images=["/path/photo1.jpg", "/path/photo2.jpg"],
    )
    return crud.create_control_point(
        session=db, control_point_in=cp_in, owner_id=owner_id, tag_ids=tag_ids
    )
