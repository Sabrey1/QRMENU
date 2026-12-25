from datetime import datetime, timezone

import re

from pydantic import Field, computed_field, model_validator

from app.schemas.base import Schema, UpdateSchema


class TenantCreate(Schema):
    name: str = Field(max_length=100)
    slug: str | None = Field(default=None, max_length=500)
    logo_url: str | None = Field(default=None, max_length=500)
    currency_code: str = Field(max_length=3)
    display_template: str = Field(default="default_template", min_length=1, max_length=100, pattern=r"^[a-z0-9_]+$")
    is_published: bool = True


class TenantUpdate(UpdateSchema):
    non_nullable_fields = frozenset({"name", "currency_code", "display_template", "is_published"})

    name: str | None = Field(default=None, max_length=100)
    slug: str | None = Field(default=None, max_length=500)
    logo_url: str | None = Field(default=None, max_length=500)
    currency_code: str | None = Field(default=None, max_length=3)
    display_template: str | None = Field(default=None, min_length=1, max_length=100, pattern=r"^[a-z0-9_]+$")
    is_published: bool | None = None


class TenantExpiryGenerate(Schema):
    months: int | None = Field(default=None, ge=1, le=24)
    expires_at: datetime | None = None
    forever: bool = False

    @model_validator(mode="after")
    def require_one_expiry_option(self):
        option_count = int(self.months is not None) + int(self.expires_at is not None) + int(self.forever)
        if option_count != 1:
            raise ValueError("Provide exactly one of months, expires_at, or forever")
        return self


class TenantRead(TenantCreate):
    id: int
    plan: str
    never_expires: bool
    trial_started_at: datetime
    trial_ends_at: datetime
    paid_until: datetime
    created_at: datetime

    @computed_field
    @property
    def access_status(self) -> str:
        access_until = max(self.trial_ends_at, self.paid_until)
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        return "active" if self.never_expires or access_until > now else "expired"

    @computed_field
    @property
    def menu_url(self) -> str | None:
        if not self.slug or not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", self.slug):
            return None
        return f"https://{self.slug}.sabrey.xyz"
