import uuid
from datetime import date, datetime, timezone

from pydantic import EmailStr
from sqlalchemy import DateTime
from sqlmodel import JSON, Field, Relationship, SQLModel


def get_datetime_utc() -> datetime:
    return datetime.now(timezone.utc)


class UserTagLink(SQLModel, table=True):
    """用户与标签的多对多关联表"""

    user_id: uuid.UUID = Field(
        foreign_key="user.id", primary_key=True, ondelete="CASCADE"
    )
    tag_id: uuid.UUID = Field(
        foreign_key="tag.id", primary_key=True, ondelete="CASCADE"
    )


# Shared properties
class UserBase(SQLModel):
    email: EmailStr = Field(unique=True, index=True, max_length=255)
    is_active: bool = True
    is_superuser: bool = False
    full_name: str | None = Field(default=None, max_length=255)


# Properties to receive via API on creation
class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=128)


class UserRegister(SQLModel):
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)


# Properties to receive via API on update, all are optional
class UserUpdate(UserBase):
    email: EmailStr | None = Field(default=None, max_length=255)  # type: ignore[assignment]
    password: str | None = Field(default=None, min_length=8, max_length=128)


class UserUpdateMe(SQLModel):
    full_name: str | None = Field(default=None, max_length=255)
    email: EmailStr | None = Field(default=None, max_length=255)


class UpdatePassword(SQLModel):
    current_password: str = Field(min_length=8, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


# Database model, database table inferred from class name
class User(UserBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    hashed_password: str
    created_at: datetime | None = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),  # type: ignore
    )
    items: list["Item"] = Relationship(back_populates="owner", cascade_delete=True)
    control_points: list["ControlPoint"] = Relationship(back_populates="owner")
    tags: list["Tag"] = Relationship(back_populates="owner")

    shared_tags: list["Tag"] = Relationship(
        back_populates="shared_users", link_model=UserTagLink
    )


# Shared properties
class ItemBase(SQLModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=255)


# Properties to receive on item creation
class ItemCreate(ItemBase):
    pass


# Properties to receive on item update
class ItemUpdate(ItemBase):
    title: str | None = Field(default=None, min_length=1, max_length=255)  # type: ignore[assignment]


# Database model, database table inferred from class name
class Item(ItemBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    created_at: datetime | None = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),  # type: ignore
    )
    owner_id: uuid.UUID = Field(
        foreign_key="user.id", nullable=False, ondelete="CASCADE"
    )
    owner: User | None = Relationship(back_populates="items")


# Properties to return via API, id is always required
class ItemPublic(ItemBase):
    id: uuid.UUID
    owner_id: uuid.UUID
    created_at: datetime | None = None


class ItemsPublic(SQLModel):
    data: list[ItemPublic]
    count: int


# Generic message
class Message(SQLModel):
    message: str


# JSON payload containing access token
class Token(SQLModel):
    access_token: str
    token_type: str = "bearer"


# Contents of JWT token
class TokenPayload(SQLModel):
    sub: str | None = None


class NewPassword(SQLModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class ControlPointTagLink(SQLModel, table=True):
    """控制点与标签的多对多关联表"""

    control_point_id: uuid.UUID = Field(
        foreign_key="controlpoint.id", primary_key=True, ondelete="CASCADE"
    )
    tag_id: uuid.UUID = Field(
        foreign_key="tag.id", primary_key=True, ondelete="CASCADE"
    )


class CleanCoordsModel(SQLModel):
    """用于存储由 parse_coords() 解析后的结构化坐标"""

    x: float | None = Field(default=None, description="高斯克吕格 X 坐标 (北方向)")
    y: float | None = Field(default=None, description="高斯克吕格 Y 坐标 (东方向)")
    lon: float | None = Field(None, description="经度 (longitude)")
    lat: float | None = Field(None, description="纬度 (latitude)")
    height: float | None = Field(None, description="高程 (longitude)")


class ControlPointBase(SQLModel):
    """点之记核心字段"""

    pt_title: str = Field(..., description="点名")
    pt_level: str | None = Field(None, description="等级")
    bury_date: date | None = Field(
        None, description="埋石日期（支持 YYYY-MM-DD 字符串自动转换）"
    )
    bury_corp: str | None = Field(None, description="埋桩/埋石单位")
    survey_corp: str | None = Field(None, description="测量单位")

    # 坐标相关
    coords: str | None = Field(None, description="Word中的原始概略坐标文本")
    clean_coords: dict | None = Field(
        default=None, sa_type=JSON, description="解析后的结构化坐标(JSONB存储)"
    )

    # 属性描述
    address: str | None = Field(None, description="点位详细地址")
    sighting: str | None = Field(None, description="通视情况")
    marker_type: str | None = Field(None, description="标石类型")
    material: str | None = Field(None, description="标志材质")
    status: str | None = Field(None, description="踏勘情况")
    checker_name: str | None = Field(None, description="踏勘人员")
    remark: str | None = Field(None, description="备注")

    # 图片相关字段（对应你脚本中的图片提取逻辑）
    img_location_sketch: str | None = Field(
        None, description="所在地略图的文件存储路径/URL"
    )
    images: list[str] = Field(
        default=[],
        sa_type=JSON,
        description="所有关联现场照片的路径/URL列表（不限数量）",
    )

    class Config:
        from_attributes = True


# ==========================================
# 3. 业务路由衍生模型
# ==========================================
class ControlPointCreate(ControlPointBase):
    """用于从 Word 批量导入或前端手动创建时的请求模型"""

    clean_coords: CleanCoordsModel | None = Field(
        default=None, description="强类型校验的坐标数据"
    )


class ControlPointUpdate(ControlPointBase):
    """Properties to receive on control point update"""

    pt_title: str | None = Field(
        default=None, min_length=1, max_length=255, description="点名"
    )
    images: list[str] | None = Field(
        default=None, sa_type=JSON, description="所有关联现场照片的路径"
    )
    clean_coords: CleanCoordsModel | None = Field(default=None, sa_type=JSON)
    tag_ids: list[uuid.UUID] | None = Field(default=None)


class ControlPoint(ControlPointBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    created_at: datetime | None = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),  # type: ignore
    )
    owner_id: uuid.UUID = Field(foreign_key="user.id", nullable=False)
    owner: User | None = Relationship(back_populates="control_points")
    tags: list["Tag"] = Relationship(
        back_populates="control_points", link_model=ControlPointTagLink
    )


# Shared properties
class TagBase(SQLModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=255)


# Properties to receive on item creation
class TagCreate(TagBase):
    shared_user_ids: list[uuid.UUID] = Field(default_factory=list)



# Properties to receive on item update
class TagUpdate(TagBase):
    title: str | None = Field(default=None, min_length=1, max_length=255)  # type: ignore[assignment]
    description: str | None = Field(default=None, min_length=1, max_length=255)  # type: ignore[assignment]
    shared_user_ids: list[uuid.UUID] | None = Field(default=None)


class Tag(TagBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    created_at: datetime | None = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),  # type: ignore
    )
    owner_id: uuid.UUID = Field(
        foreign_key="user.id", nullable=False, ondelete="CASCADE"
    )
    owner: User | None = Relationship(back_populates="tags")
    control_points: list["ControlPoint"] | None = Relationship(
        back_populates="tags", link_model=ControlPointTagLink
    )

    shared_users: list["User"] = Relationship(
        back_populates="shared_tags", link_model=UserTagLink
    )


# Properties to return via API, id is always required
class UserPublic(UserBase):
    id: uuid.UUID
    created_at: datetime | None = None
    shared_tags: list[Tag]= Field(default_factory=list)


class UsersPublic(SQLModel):
    data: list[UserPublic]
    count: int


# Properties to return via API, id is always required
class TagPublic(TagBase):
    id: uuid.UUID
    owner_id: uuid.UUID
    created_at: datetime | None = None
    shared_users: list[UserPublic]= Field(default_factory=list)


class TagsPublic(SQLModel):
    data: list[TagPublic]
    count: int


class ControlPointPublic(ControlPointBase):
    id: uuid.UUID
    owner_id: uuid.UUID
    created_at: datetime
    tags: list[TagPublic]= Field(default_factory=list)  # 可以在查询时自动包含关联的标签信息
    clean_coords: CleanCoordsModel | None = None


class ControlPointsPublic(SQLModel):
    data: list[ControlPointPublic]
    count: int
