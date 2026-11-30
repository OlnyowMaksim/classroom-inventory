"""Сервис перемещений имущества между кабинетами."""

from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import InventoryItem, Movement
from .errors import ItemNotFoundError, SameCabinetError, WrongItemLocationError


def register_movement(
    session: Session,
    item_id: int,
    from_cabinet_id: int,
    to_cabinet_id: int,
    from_user_id: int | None = None,
    to_user_id: int | None = None,
    reason: str = "",
) -> Movement:
    """Регистрирует перемещение единицы имущества в другой кабинет.

    Правила: кабинеты должны различаться; единица должна фактически
    находиться в кабинете-источнике. Перемещение меняет текущий
    кабинет единицы и создаёт запись истории.
    """
    if from_cabinet_id == to_cabinet_id:
        raise SameCabinetError("Кабинет-источник и кабинет-приёмник совпадают")
    item = session.get(InventoryItem, item_id)
    if item is None:
        raise ItemNotFoundError(f"Единица имущества #{item_id} не найдена")
    if item.cabinet_id != from_cabinet_id:
        raise WrongItemLocationError(
            f"{item.name} находится в кабинете #{item.cabinet_id}, "
            f"а не в #{from_cabinet_id}"
        )
    movement = Movement(
        item_id=item_id,
        from_cabinet_id=from_cabinet_id,
        to_cabinet_id=to_cabinet_id,
        from_user_id=from_user_id,
        to_user_id=to_user_id,
        reason=reason,
    )
    item.cabinet_id = to_cabinet_id
    session.add(movement)
    session.flush()
    return movement


def movement_history(session: Session, item_id: int) -> list[Movement]:
    """Возвращает историю перемещений единицы имущества."""
    item = session.get(InventoryItem, item_id)
    if item is None:
        raise ItemNotFoundError(f"Единица имущества #{item_id} не найдена")
    return sorted(item.movements, key=lambda m: m.moved_at)
