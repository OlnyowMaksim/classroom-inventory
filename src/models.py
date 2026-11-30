"""ORM-модели данных модуля учёта инвентаря кабинета информатики."""

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class User(Base):
    """Сотрудник, работающий с системой (зав. кабинетом, завхоз, администратор)."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(30), nullable=False, default="custodian")

    cabinets: Mapped[list["Cabinet"]] = relationship(back_populates="responsible")


class Cabinet(Base):
    """Кабинет (помещение), в котором размещается имущество."""

    __tablename__ = "cabinets"

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(10), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    responsible_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))

    responsible: Mapped[User | None] = relationship(back_populates="cabinets")
    items: Mapped[list["InventoryItem"]] = relationship(back_populates="cabinet")


class InventoryItem(Base):
    """Единица имущества (системный блок, монитор, проектор и т. п.)."""

    __tablename__ = "inventory_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    inventory_number: Mapped[str] = mapped_column(
        String(30), nullable=False, unique=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False, default="ПК")
    serial_number: Mapped[str] = mapped_column(String(60), nullable=False, default="")
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="in_use"
    )  # in_use | in_repair | written_off
    purchase_date: Mapped[date | None] = mapped_column(Date)
    price: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cabinet_id: Mapped[int | None] = mapped_column(ForeignKey("cabinets.id"))

    cabinet: Mapped[Cabinet | None] = relationship(back_populates="items")
    barcodes: Mapped[list["Barcode"]] = relationship(back_populates="item")
    movements: Mapped[list["Movement"]] = relationship(back_populates="item")
    repairs: Mapped[list["Repair"]] = relationship(back_populates="item")


class Barcode(Base):
    """QR-код или штрихкод, присвоенный единице имущества."""

    __tablename__ = "barcodes"
    __table_args__ = (UniqueConstraint("code", name="uq_barcode_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    code_type: Mapped[str] = mapped_column(String(10), nullable=False, default="qr")
    item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"))
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )

    item: Mapped[InventoryItem] = relationship(back_populates="barcodes")


class Movement(Base):
    """Перемещение единицы имущества между кабинетами."""

    __tablename__ = "movements"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"))
    from_cabinet_id: Mapped[int | None] = mapped_column(ForeignKey("cabinets.id"))
    to_cabinet_id: Mapped[int] = mapped_column(ForeignKey("cabinets.id"))
    from_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    to_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    moved_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )
    reason: Mapped[str] = mapped_column(String(200), nullable=False, default="")

    item: Mapped[InventoryItem] = relationship(back_populates="movements")


class Repair(Base):
    """Ремонт единицы имущества: приёмка, исполнитель, результат."""

    __tablename__ = "repairs"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"))
    started_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    defect: Mapped[str] = mapped_column(String(300), nullable=False)
    performed_by: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    result: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    item: Mapped[InventoryItem] = relationship(back_populates="repairs")


class TransferAct(Base):
    """Акт приёма-передачи имущества между ответственными лицами."""

    __tablename__ = "transfer_acts"

    id: Mapped[int] = mapped_column(primary_key=True)
    act_number: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    act_date: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    from_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    to_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(
        String(10), nullable=False, default="draft"
    )  # draft | signed

    lines: Mapped[list["ActLine"]] = relationship(
        back_populates="act", cascade="all, delete-orphan"
    )


class ActLine(Base):
    """Позиция акта приёма-передачи (конкретная единица имущества)."""

    __tablename__ = "act_lines"

    id: Mapped[int] = mapped_column(primary_key=True)
    act_id: Mapped[int] = mapped_column(ForeignKey("transfer_acts.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"))
    condition_note: Mapped[str] = mapped_column(String(200), nullable=False, default="")

    act: Mapped[TransferAct] = relationship(back_populates="lines")


class Stocktake(Base):
    """Инвентаризация: сеанс проверки фактического наличия имущества."""

    __tablename__ = "stocktakes"

    id: Mapped[int] = mapped_column(primary_key=True)
    cabinet_id: Mapped[int] = mapped_column(ForeignKey("cabinets.id"))
    started_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    performed_by: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    status: Mapped[str] = mapped_column(
        String(10), nullable=False, default="active"
    )  # active | finished

    lines: Mapped[list["StocktakeLine"]] = relationship(
        back_populates="stocktake", cascade="all, delete-orphan"
    )
    # кабинет, по которому идёт инвентаризация (для вывода его номера)
    cabinet: Mapped["Cabinet"] = relationship()


class StocktakeLine(Base):
    """Строка инвентаризации: отметка о фактическом наличии единицы."""

    __tablename__ = "stocktake_lines"
    __table_args__ = (
        UniqueConstraint("stocktake_id", "item_id", name="uq_stocktake_item"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    stocktake_id: Mapped[int] = mapped_column(ForeignKey("stocktakes.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"))
    found: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    scanned_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )

    stocktake: Mapped[Stocktake] = relationship(back_populates="lines")
