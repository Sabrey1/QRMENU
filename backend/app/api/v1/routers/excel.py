from io import BytesIO
from typing import Literal
from zipfile import BadZipFile, ZipFile

from fastapi import APIRouter, Body, HTTPException, Response
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.dependencies import CurrentUser, Db
from app.models.categories import Category
from app.models.menu_items import Menu_Items
from app.models.tenants import Tenant
from app.schemas.categories import CategoryCreate
from app.schemas.menu_items import MenuItemCreate
from app.services import categories, menu_items, tenants

router = APIRouter(prefix="/api/tenants/{tenant_id}/excel", tags=["Excel"])
Kind = Literal["categories", "menu-items"]
MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
FIELDS = {
    "categories": ("name", "description", "sort_order", "is_active"),
    "menu-items": ("name", "category", "price", "currency", "currency_symbol", "description", "image_url", "sort_order", "is_available", "is_active"),
}


@router.get("/{kind}")
def download(tenant_id: int, kind: Kind, db: Db, user: CurrentUser, template: bool = False):
    tenants.require_membership(db, tenant_id, user)
    book = Workbook()
    sheet = book.active
    sheet.title = "Categories" if kind == "categories" else "Menu items"
    fields = FIELDS[kind]
    sheet.append(fields)
    sheet.freeze_panes = "A2"
    for i, cell in enumerate(sheet[1], 1):
        cell.font = Font(bold=True, color="24583D")
        sheet.column_dimensions[get_column_letter(i)].width = 24
    if not template:
        cats = categories.list_for_tenant(db, tenant_id)
        names = {cat.id: cat.name for cat in cats}
        records = cats if kind == "categories" else menu_items.list_for_tenant(db, tenant_id)
        for record in records:
            sheet.append([names[record.category_id] if key == "category" else getattr(record, key) for key in fields])
            for cell in sheet[sheet.max_row]:
                if isinstance(cell.value, str):
                    cell.data_type = "s"
    output = BytesIO()
    book.save(output)
    return Response(output.getvalue(), media_type=MIME)


@router.post("/{kind}")
def upload(tenant_id: int, kind: Kind, db: Db, user: CurrentUser, content: bytes = Body(media_type=MIME)):
    tenants.require_membership(db, tenant_id, user, manage=True)
    if len(content) > 5_000_000:
        raise HTTPException(413, "Workbook exceeds 5 MB")
    fields = FIELDS[kind]
    cats = categories.list_for_tenant(db, tenant_id)
    category_ids = {cat.name: cat.id for cat in cats}
    tenant = db.get(Tenant, tenant_id) if kind == "menu-items" else None
    model, schema = (Category, CategoryCreate) if kind == "categories" else (Menu_Items, MenuItemCreate)
    count = 0
    try:
        with ZipFile(BytesIO(content)) as archive:
            if sum(entry.file_size for entry in archive.infolist()) > 25_000_000:
                raise HTTPException(413, "Workbook is too large")
        book = load_workbook(BytesIO(content), read_only=True)
        try:
            sheet = book.worksheets[0]
            rows = sheet.iter_rows(max_col=len(fields) + 1)
            header = next(rows, ())
            if tuple(c.value for c in header) != (*fields, None):
                raise ValueError("Use the column headers from the downloaded template")
            for number, cells in enumerate(rows, 2):
                if number > 10001:
                    raise ValueError("Maximum 10,000 rows per workbook")
                if all(c.value is None for c in cells):
                    continue
                if any(c.data_type == "f" for c in cells):
                    raise ValueError(f"Row {number}: replace formulas with values")
                data = {key: cell.value for key, cell in zip(fields, cells) if cell.value is not None}
                if kind == "menu-items":
                    category = data.pop("category", None)
                    if category not in category_ids:
                        raise ValueError(f"Row {number}: enter an existing category name")
                    data["category_id"] = category_ids[category]
                try:
                    record = schema(tenant_id=tenant_id, **data)
                except ValidationError as exc:
                    problem = exc.errors()[0]
                    raise ValueError(f"Row {number}, {problem['loc'][0]}: {problem['msg']}") from exc
                record_data = record.model_dump()
                if kind == "menu-items":
                    record_data["currency"] = record.currency or tenant.currency_code
                    record_data["currency_symbol"] = record.currency_symbol or menu_items.currency_symbol_for(record_data["currency"])
                db.add(model(**record_data))
                db.flush()
                count += 1
        finally:
            book.close()
        if not count:
            raise ValueError("Workbook contains no data rows")
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, f"Row {number}: duplicate or conflicting record") from exc
    except (ValueError, KeyError, BadZipFile) as exc:
        db.rollback()
        raise HTTPException(422, str(exc)) from exc
    return {"count": count}
