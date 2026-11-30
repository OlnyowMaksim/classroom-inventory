"""Сервис ремонтов: приёмка в ремонт и завершение работ."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import InventoryItem, Repair
from .errors import ActiveRepairError, ItemNotFoundError
from .items import check_price


def send_to_repair(
    session: Session, item_id: int, defect: str, performed_by: str = ""
) -> Repair:
    """Отправляет единицу имущества в ремонт.

    Правило: по единице не должно быть незавершённого ремонта.
    Статус единицы меняется на in_repair.
    """
    item = session.get(InventoryItem, item_id)
    if item is None:
        raise ItemNotFoundError(f"Единица имущества #{item_id} не найдена")
    active = session.scalar(
        select(Repair).where(Repair.item_id == item_id, Repair.finished_at.is_(None))
    )
    if active is not None:
        raise ActiveRepairError(
            f"По {item.name} уже есть незавершённый ремонт #{active.id}"
        )
    repair = Repair(item_id=item_id, defect=defect, performed_by=performed_by)
    item.status = "in_repair"
    session.add(repair)
    session.flush()
    return repair


def finish_repair(
    session: Session,
    repair_id: int,
    result: str = "Ремонт выполнен",
    cost: float = 0.0,
    written_off: bool = False,
) -> Repair:
    """Завершает ремонт и возвращает единицу в эксплуатацию (или списывает)."""
    check_price(cost, "Стоимость ремонта")
    repair = session.get(Repair, repair_id)
    if repair is None:
        raise ItemNotFoundError(f"Ремонт #{repair_id} не найден")
    repair.finished_at = datetime.now()
    repair.result = result
    repair.cost = cost
    item = session.get(InventoryItem, repair.item_id)
    item.status = "written_off" if written_off else "in_use"
    session.flush()
    return repair


def repair_history(session: Session, item_id: int) -> list[Repair]:
    """Возвращает историю ремонтов единицы имущества."""
    return list(
        session.scalars(
            select(Repair).where(Repair.item_id == item_id).order_by(Repair.started_at)
        )
    )
