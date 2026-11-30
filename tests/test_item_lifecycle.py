"""Тесты новых сервисных функций: цена, удаление, кабинеты."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from src.models import Barcode, InventoryItem, Movement, Repair
from src.services import items, movements, repairs
from src.services.errors import (
    CabinetExistsError,
    InventoryError,
    NegativePriceError,
)

from .conftest import get_barcode


class TestPriceValidation:
    """Цена единицы и стоимость ремонта не могут быть отрицательными."""

    def test_register_item_negative_price_rejected(self, session, cabinets):
        cab305, _ = cabinets
        with pytest.raises(NegativePriceError):
            items.register_item(
                session, "X-1", "Тестовая единица", price=-1, cabinet_id=cab305.id
            )

    def test_zero_price_allowed(self, session, cabinets):
        cab305, _ = cabinets
        item = items.register_item(
            session, "X-2", "Безвозмездно полученное", price=0, cabinet_id=cab305.id
        )
        assert item.price == 0.0

    def test_finish_repair_negative_cost_rejected(self, session, items_with_codes):
        item = items_with_codes[0]
        repair = repairs.send_to_repair(session, item.id, "Неисправность")
        with pytest.raises(NegativePriceError):
            repairs.finish_repair(session, repair.id, cost=-500)


class TestDeleteItem:
    """Удаление единицы затрагивает все связанные записи."""

    def test_delete_removes_everything(self, session, cabinets, items_with_codes):
        cab305, cab306 = cabinets
        item = items_with_codes[0]
        items.assign_barcode(session, item, "ean13")
        movements.register_movement(
            session, item.id, cab305.id, to_cabinet_id=cab306.id
        )
        repairs.send_to_repair(session, item.id, "Тест")
        session.flush()
        items.delete_item(session, item.id)
        session.flush()
        assert session.get(InventoryItem, item.id) is None
        assert (
            session.scalars(select(Barcode).where(Barcode.item_id == item.id)).all()
            == []
        )
        assert (
            session.scalars(select(Movement).where(Movement.item_id == item.id)).all()
            == []
        )
        assert (
            session.scalars(select(Repair).where(Repair.item_id == item.id)).all() == []
        )

    def test_delete_missing_item_raises(self, session):
        with pytest.raises(InventoryError):
            items.delete_item(session, 9999)


class TestRegisterCabinet:
    """Добавление кабинета с ручным вводом номера."""

    def test_register_cabinet(self, session):
        cab = items.register_cabinet(session, "307", "Лаборатория робототехники")
        session.flush()
        assert cab.id is not None
        assert cab.number == "307"
        assert cab.name == "Лаборатория робототехники"

    def test_duplicate_number_rejected(self, session, cabinets):
        cab305, _ = cabinets
        with pytest.raises(CabinetExistsError):
            items.register_cabinet(session, "305")

    def test_empty_number_rejected(self, session):
        with pytest.raises(InventoryError):
            items.register_cabinet(session, "   ")


class TestBarcodeStillWorks:
    """Регрессия: коды после правок работают как раньше."""

    def test_qr_payload_format(self, session, items_with_codes):
        item = items_with_codes[0]
        code = get_barcode(session, item.id)
        assert code == f"INV:{item.inventory_number}:{item.id}"
