from fastapi import APIRouter, HTTPException, Response, status
import hmac
from typing import Annotated
from fastapi import Header, Request
import qrcode
from qrcode.image.svg import SvgPathFillImage

from app.dependencies import CurrentUser, Db
from app.config import settings
from app.models.tenants import Tenant
from app.schemas.tenants import TenantCreate, TenantExpiryGenerate, TenantRead, TenantUpdate
from sqlalchemy import delete
from app.models.banners import Banner
from app.models.categories import Category
from app.models.menu_items import Menu_Items
from app.models.system_config import SystemConfig
from app.models.tenant_members import Tenant_Member
from app.services.common import commit
from app.services.tenant_members import require_owner
from app.services import tenants
from app.services.auth import user_from_token

router = APIRouter(prefix="/api/tenants", tags=["Tenants"])


@router.post("", response_model=TenantRead, status_code=status.HTTP_201_CREATED)
def create_tenant(data: TenantCreate, db: Db, user: CurrentUser):
    return tenants.create(db, data, user)


@router.get("", response_model=list[TenantRead])
def list_tenants(db: Db, user: CurrentUser):
    return tenants.list_for_user(db, user)


@router.get("/{tenant_id}", response_model=TenantRead)
def get_tenant(tenant_id: int, db: Db, user: CurrentUser):
    return tenants.require_membership(db, tenant_id, user)


@router.get("/{tenant_id}/qr-code", response_class=Response, responses={200: {"content": {"image/svg+xml": {}}}})
def get_menu_qr_code(tenant_id: int, db: Db, user: CurrentUser):
    tenant = tenants.require_membership(db, tenant_id, user)
    menu_url = TenantRead.model_validate(tenant).menu_url
    if not menu_url:
        raise HTTPException(status_code=422, detail="The shop needs a valid slug before a QR code can be generated")
    image = qrcode.make(menu_url, image_factory=SvgPathFillImage, border=4, box_size=10)
    return Response(content=image.to_string(), media_type="image/svg+xml", headers={"Cache-Control": "private, no-store"})


@router.patch("/{tenant_id}", response_model=TenantRead)
def update_tenant(tenant_id: int, data: TenantUpdate, db: Db, user: CurrentUser):
    return tenants.update(db, tenants.require_membership(db, tenant_id, user, manage=True), data)


@router.post("/{tenant_id}/generate-expire", response_model=TenantRead)
def generate_tenant_expiry(
    tenant_id: int,
    data: TenantExpiryGenerate,
    db: Db,
    request: Request,
    expiry_token: Annotated[str | None, Header(alias="X-Expiry-Management-Token")] = None,
):
    authorized = bool(
        settings.expiry_management_token
        and expiry_token
        and hmac.compare_digest(expiry_token, settings.expiry_management_token)
    )
    authorization = request.headers.get("Authorization", "")
    if not authorized and authorization.startswith("Bearer "):
        try:
            authorized = user_from_token(db, authorization[7:]).role == "developer"
        except HTTPException:
            authorized = False
    if not authorized:
        if not settings.expiry_management_token:
            raise HTTPException(status_code=503, detail="Expiry management token is not configured")
        raise HTTPException(status_code=401, detail="Expiry management authorization required")
    tenant = db.get(Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return tenants.generate_expire(db, tenant, data)


@router.delete("/{tenant_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tenant(tenant_id: int, db: Db, user: CurrentUser):
    require_owner(db, tenant_id, user)
    tenant = tenants.require_membership(db, tenant_id, user)
    for model in (Menu_Items, Category, Banner, Tenant_Member, SystemConfig):
        db.execute(delete(model).where(model.tenant_id == tenant_id))
    db.delete(tenant)
    commit(db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
