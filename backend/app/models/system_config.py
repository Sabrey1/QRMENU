from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class SystemConfig(Base):
    __tablename__ = "system_config"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), unique=True)
    show_hide_banner: Mapped[bool] = mapped_column(default=True, server_default="1", nullable=False)
    show_hide_appbar: Mapped[bool] = mapped_column(default=True, server_default="1", nullable=False)
