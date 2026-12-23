from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.dependencies import CurrentUser, Db
from app.models.system_config import SystemConfig
from app.schemas.system_config import SystemConfigRead, SystemConfigUpdate
from app.services import tenants
from app.services.common import commit

router = APIRouter(prefix="/api/tenants/{tenant_id}/system-config", tags=["System config"])


def get_config(db, tenant_id: int) -> SystemConfig:
    config = db.scalar(select(SystemConfig).where(SystemConfig.tenant_id == tenant_id))
    if not config:
        raise HTTPException(status_code=404, detail="System config not found")
    return config


@router.get("", response_model=SystemConfigRead)
def read_system_config(tenant_id: int, db: Db, user: CurrentUser):
    tenants.require_membership(db, tenant_id, user)
    return get_config(db, tenant_id)


@router.patch("", response_model=SystemConfigRead)
def update_system_config(tenant_id: int, data: SystemConfigUpdate, db: Db, user: CurrentUser):
    tenants.require_membership(db, tenant_id, user, manage=True)
    config = get_config(db, tenant_id)
    config.show_hide_banner = data.show_hide_banner
    config.show_hide_appbar = data.show_hide_appbar
    commit(db)
    db.refresh(config)
    return config
