from app.schemas.base import Schema


class SystemConfigUpdate(Schema):
    show_hide_banner: bool


class SystemConfigRead(SystemConfigUpdate):
    id: int
    tenant_id: int
