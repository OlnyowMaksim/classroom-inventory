"""Сервис актов приёма-передачи имущества."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import ActLine, InventoryItem, TransferAct
from .errors import (
    ActAlreadySignedError,
    EmptyActError,
    ItemNotFoundError,
)


def create_act(
    session: Session,
    act_number: str,
    from_user_id: int | None = None,
    to_user_id: int | None = None,
) -> TransferAct:
    """Создаёт черновик акта приёма-передачи."""
    act = TransferAct(
        act_number=act_number, from_user_id=from_user_id, to_user_id=to_user_id
    )
    session.add(act)
    session.flush()
    return act


def add_line(
    session: Session,
    act: TransferAct,
    item_id: int,
    condition_note: str = "Исправно",
) -> ActLine:
    """Добавляет позицию в акт приёма-передачи."""
    if act.status == "signed":
        raise ActAlreadySignedError(
            f"Акт {act.act_number} уже подписан и не подлежит изменению"
        )
    if session.get(InventoryItem, item_id) is None:
        raise ItemNotFoundError(f"Единица имущества #{item_id} не найдена")
    line = ActLine(act_id=act.id, item_id=item_id, condition_note=condition_note)
    session.add(line)
    session.flush()
    return line


def sign_act(session: Session, act: TransferAct) -> TransferAct:
    """Подписывает акт; пустой акт подписать нельзя."""
    if act.status == "signed":
        raise ActAlreadySignedError(f"Акт {act.act_number} уже подписан")
    lines = list(session.scalars(select(ActLine).where(ActLine.act_id == act.id)))
    if not lines:
        raise EmptyActError(f"Акт {act.act_number} не содержит позиций")
    act.status = "signed"
    session.flush()
    return act
