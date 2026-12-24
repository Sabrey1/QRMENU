"""Collect all version 1 routes in one router."""

from fastapi import APIRouter

from app.api.v1.routers import admin_users, excel, auth, banners, categories, menu_items, public, system_config, tenant_members, tenants, uploads

router = APIRouter()
router.include_router(public.routers)
router.include_router(excel.router)
router.include_router(uploads.router)
router.include_router(auth.router)
router.include_router(admin_users.router)
router.include_router(banners.router)
router.include_router(tenants.router)
router.include_router(system_config.router)
router.include_router(tenant_members.router)
router.include_router(categories.router)
router.include_router(menu_items.router)
