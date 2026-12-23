from app.schemas.base import Schema


class SystemConfigUpdate(Schema):
    show_hide_banner: bool
    show_hide_appbar: bool


class SystemConfigRead(SystemConfigUpdate):
    id: int
    tenant_id: int
