"""Сервис инвентаризации: сканирование, завершение, отчёт о недостачах."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Cabinet, InventoryItem, Stocktake, StocktakeLine
from .errors import (
    AlreadyScannedError,
    ItemNotInCabinetError,
    StocktakeNotActiveError,
)
from .items import find_by_code, items_in_cabinet


@dataclass
class MissingReport:
    """Отчёт о недостающем имуществе по итогам инвентаризации."""

    stocktake_id: int
    cabinet_number: str
    checked: int
    found: int
    missing: list[InventoryItem]

    @property
    def missing_total_price(self) -> float:
        """Суммарная стоимость недостающих единиц."""
        return round(sum(item.price for item in self.missing), 2)


def start_stocktake(
    session: Session, cabinet_id: int, performed_by: str = ""
) -> Stocktake:
    """Открывает сеанс инвентаризации кабинета."""
    stocktake = Stocktake(cabinet_id=cabinet_id, performed_by=performed_by)
    session.add(stocktake)
    session.flush()
    return stocktake


def scan_code(session: Session, stocktake: Stocktake, code: str) -> StocktakeLine:
    """Отмечает единицу имущества найденной по отсканированному коду.

    Правила: инвентаризация должна быть активной; код — существующим;
    единица должна принадлежать кабинету; повторное сканирование запрещено.
    """
    if stocktake.status != "active":
        raise StocktakeNotActiveError(f"Инвентаризация #{stocktake.id} уже завершена")
    item = find_by_code(session, code)
    if item.cabinet_id != stocktake.cabinet_id:
        item_cabinet = session.get(Cabinet, item.cabinet_id)
        stocktake_cabinet = session.get(Cabinet, stocktake.cabinet_id)
        raise ItemNotInCabinetError(
            f"{item.name} числится в кабинете "
            f"«{item_cabinet.number if item_cabinet else item.cabinet_id}», "
            f"а инвентаризуется кабинет "
            "«"
            f"{stocktake_cabinet.number if stocktake_cabinet else stocktake.cabinet_id}"
            "»"
        )
    already = session.scalar(
        select(StocktakeLine).where(
            StocktakeLine.stocktake_id == stocktake.id,
            StocktakeLine.item_id == item.id,
        )
    )
    if already is not None:
        raise AlreadyScannedError(f"{item.name} уже отсканирован")
    line = StocktakeLine(stocktake_id=stocktake.id, item_id=item.id, found=True)
    session.add(line)
    session.flush()
    return line


def finish_stocktake(session: Session, stocktake: Stocktake) -> Stocktake:
    """Завершает инвентаризацию и фиксирует дату окончания."""
    if stocktake.status != "active":
        raise StocktakeNotActiveError(f"Инвентаризация #{stocktake.id} уже завершена")
    stocktake.status = "finished"
    stocktake.finished_at = datetime.now()
    session.flush()
    return stocktake


def missing_report(session: Session, stocktake: Stocktake) -> MissingReport:
    """Формирует отчёт о недостающем имуществе.

    Недостающими считаются единицы кабинета, по которым в данной
    инвентаризации нет отметки о наличии.
    """
    cabinet_items = items_in_cabinet(session, stocktake.cabinet_id)
    scanned_ids = set(
        session.scalars(
            select(StocktakeLine.item_id).where(
                StocktakeLine.stocktake_id == stocktake.id,
                StocktakeLine.found.is_(True),
            )
        )
    )
    missing = [item for item in cabinet_items if item.id not in scanned_ids]
    return MissingReport(
        stocktake_id=stocktake.id,
        # номер кабинета, а не его id в базе (иначе в отчёте
        # печаталось «Кабинет: 1» вместо реального номера)
        cabinet_number=stocktake.cabinet.number,
        checked=len(cabinet_items),
        found=len(cabinet_items) - len(missing),
        missing=missing,
    )
