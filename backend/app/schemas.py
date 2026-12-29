from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=1024)

class PostCreate(BaseModel):
    content: str = Field(min_length=1, max_length=3000)
    publish_at: datetime | None = None
    image_url: HttpUrl | None = None
    image_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")

    @field_validator("content")
    @classmethod
    def not_blank(cls, value):
        value = value.strip()
        if not value: raise ValueError("Le contenu ne peut pas Ãªtre vide")
        return value

    @field_validator("publish_at")
    @classmethod
    def utc_date(cls, value):
        if value is not None:
            if value.tzinfo is None or value.utcoffset() is None: raise ValueError("Fuseau horaire obligatoire")
            return value.astimezone(timezone.utc)
        return value

class ImportedPost(PostCreate):
    publish_at: datetime

class ImportBatch(BaseModel):
    posts: list[ImportedPost] = Field(min_length=1, max_length=500)

class PostRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    content: str
    status: str
    created_at: datetime
    publish_at: datetime | None
    image_url: str | None
    image_id: str | None

    @field_validator("created_at", "publish_at")
    @classmethod
    def ensure_utc(cls, value):
        if value is None: return None
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


class PostBatch(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)

    @field_validator("ids")
    @classmethod
    def unique_positive_ids(cls, values):
        if any(value <= 0 for value in values) or len(values) != len(set(values)):
            raise ValueError("Identifiants invalides ou en double")
        return sorted(values)

class AttemptRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    post_id: int
    mode: str
    outcome: str
    started_at: datetime
    finished_at: datetime | None
    error: str | None
    remote_id: str | None

    @field_validator("started_at", "finished_at")
    @classmethod
    def utc(cls, value):
        if value is None: return None
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
