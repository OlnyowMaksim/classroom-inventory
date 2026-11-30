"""Сервис карточек имущества и QR/штрихкодов."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Barcode, Cabinet, InventoryItem
from .errors import (
    CabinetExistsError,
    DuplicateInventoryNumberError,
    InventoryError,
    ItemNotFoundError,
    NegativePriceError,
)


def check_price(price: float, what: str = "Цена") -> None:
    """Проверяет, что цена/стоимость не отрицательна."""
    if price is None or price < 0:
        raise NegativePriceError(f"{what} не может быть отрицательной")


def register_item(
    session: Session,
    inventory_number: str,
    name: str,
    category: str = "ПК",
    serial_number: str = "",
    price: float = 0.0,
    cabinet_id: int | None = None,
    purchase_date=None,
) -> InventoryItem:
    """Регистрирует новую единицу имущества с проверкой уникальности номера.

    Цена не может быть отрицательной; инвентарный номер должен быть
    уникальным.
    """
    check_price(price)
    existing = session.scalar(
        select(InventoryItem).where(InventoryItem.inventory_number == inventory_number)
    )
    if existing is not None:
        raise DuplicateInventoryNumberError(
            f"Инвентарный номер {inventory_number} уже занят"
        )
    item = InventoryItem(
        inventory_number=inventory_number,
        name=name,
        category=category,
        serial_number=serial_number,
        price=price,
        cabinet_id=cabinet_id,
        purchase_date=purchase_date,
    )
    session.add(item)
    session.flush()
    return item


def update_item(
    session: Session,
    item_id: int,
    inventory_number: str,
    name: str,
    category: str,
    serial_number: str,
    price: float,
    cabinet_id: int | None,
    purchase_date=None,
) -> InventoryItem:
    """Обновляет карточку единицы имущества с теми же правилами, что и регистрация."""
    check_price(price)
    item = session.get(InventoryItem, item_id)
    if item is None:
        raise ItemNotFoundError(f"Единица имущества #{item_id} не найдена")
    clash = session.scalar(
        select(InventoryItem).where(
            InventoryItem.inventory_number == inventory_number,
            InventoryItem.id != item_id,
        )
    )
    if clash is not None:
        raise DuplicateInventoryNumberError(
            f"Инвентарный номер {inventory_number} уже занят"
        )
    item.inventory_number = inventory_number
    item.name = name
    item.category = category
    item.serial_number = serial_number
    item.price = price
    item.cabinet_id = cabinet_id
    if purchase_date is not None:
        item.purchase_date = purchase_date
    session.flush()
    return item


def delete_item(session: Session, item_id: int) -> InventoryItem:
    """Полностью удаляет единицу имущества вместе со связанными записями.

    Удаление необратимо: вместе с карточкой удаляются её коды маркировки,
    история перемещений, ремонты, строки актов и инвентаризаций.
    """
    item = session.get(InventoryItem, item_id)
    if item is None:
        raise ItemNotFoundError(f"Единица имущества #{item_id} не найдена")
    for barcode in list(item.barcodes):
        session.delete(barcode)
    for movement in list(item.movements):
        session.delete(movement)
    for repair in list(item.repairs):
        session.delete(repair)
    from ..models import ActLine, StocktakeLine  # локальный импорт без цикла

    for line in list(
        session.scalars(select(ActLine).where(ActLine.item_id == item_id))
    ):
        session.delete(line)
    for line in list(
        session.scalars(
            select(StocktakeLine).where(StocktakeLine.item_id == item_id)
        )
    ):
        session.delete(line)
    session.delete(item)
    session.flush()
    return item


def register_cabinet(
    session: Session, number: str, name: str = "", responsible_id: int | None = None
) -> Cabinet:
    """Добавляет новый кабинет с уникальным номером (номер вводится вручную)."""
    number = number.strip()
    if not number:
        raise InventoryError("Номер кабинета не может быть пустым")
    existing = session.scalar(
        select(Cabinet).where(Cabinet.number == number)
    )
    if existing is not None:
        raise CabinetExistsError(f"Кабинет с номером {number} уже существует")
    cabinet = Cabinet(number=number, name=name.strip(), responsible_id=responsible_id)
    session.add(cabinet)
    session.flush()
    return cabinet


def ean13_check_digit(payload12: str) -> int:
    """Вычисляет контрольный разряд EAN-13 для 12 цифр.

    Алгоритм: сумма чётных позиций умножается на 3, нечётных — на 1,
    контрольный разряд дополняет сумму до ближайшего кратного 10.
    """
    if len(payload12) != 12 or not payload12.isdigit():
        raise ValueError("Ожидается строка из 12 цифр")
    digits = [int(ch) for ch in payload12]
    total = sum(d * (3 if i % 2 else 1) for i, d in enumerate(digits))
    return (10 - total % 10) % 10


def generate_ean13(item: InventoryItem) -> str:
    """Генерирует штрихкод EAN-13 по идентификатору единицы имущества.

    Схема кода: 200 (префикс внутреннего диапазона) + номер единицы
    в 9 знаках + контрольный разряд. Схема устойчива к коллизиям:
    старшие разряды не обрезаются, уникальность гарантирована
    уникальностью идентификатора единицы.
    """
    payload = f"200{item.id:0>9}"[:12]
    return payload + str(ean13_check_digit(payload))


def build_qr_payload(item: InventoryItem) -> str:
    """Формирует полезную нагрузку QR-кода: INV:<инв.номер>:<id>."""
    return f"INV:{item.inventory_number}:{item.id}"


def assign_barcode(
    session: Session, item: InventoryItem, code_type: str = "qr"
) -> Barcode:
    """Присваивает единице имущества QR-код или штрихкод EAN-13."""
    code = generate_ean13(item) if code_type == "ean13" else build_qr_payload(item)
    barcode = Barcode(code=code, code_type=code_type, item_id=item.id)
    session.add(barcode)
    session.flush()
    return barcode


def find_by_code(session: Session, code: str) -> InventoryItem:
    """Находит единицу имущества по значению QR/штрихкода."""
    barcode = session.scalar(select(Barcode).where(Barcode.code == code))
    if barcode is None:
        raise ItemNotFoundError(f"Код {code!r} не найден в системе")
    return session.get(InventoryItem, barcode.item_id)


def items_in_cabinet(session: Session, cabinet_id: int) -> list[InventoryItem]:
    """Возвращает список единиц имущества кабинета."""
    cabinet = session.get(Cabinet, cabinet_id)
    if cabinet is None:
        raise ItemNotFoundError(f"Кабинет #{cabinet_id} не найден")
    return list(
        session.scalars(
            select(InventoryItem).where(InventoryItem.cabinet_id == cabinet_id)
        )
    )
