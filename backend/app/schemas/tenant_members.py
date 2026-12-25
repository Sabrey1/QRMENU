from datetime import datetime

from pydantic import Field, SecretStr, field_validator

from app.schemas.base import Schema, UpdateSchema


class TenantMemberCreate(Schema):
    tenant_id: int
    user_id: int
    role: str = Field(max_length=100)


class TenantMemberAccountCreate(Schema):
    tenant_id: int
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=255)
    password: SecretStr = Field(min_length=8, max_length=128)
    role: str = Field(max_length=100)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be empty")
        return value


class TenantMemberUpdate(UpdateSchema):
    non_nullable_fields = frozenset({"role", "name", "email", "password"})

    name: str | None = Field(default=None, min_length=1, max_length=100)
    email: str | None = Field(default=None, min_length=3, max_length=255)
    password: SecretStr | None = Field(default=None, min_length=8, max_length=128)
    role: str | None = Field(default=None, max_length=100)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be empty")
        return value


class TenantMemberRead(TenantMemberCreate):
    id: int
    created_at: datetime


class TenantMemberListEntry(TenantMemberRead):
    name: str
    email: str
