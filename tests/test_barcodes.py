"""Unit-тесты сервиса имущества и QR/штрихкодов (ISSUE-12, ISSUE-13)."""

from __future__ import annotations

import datetime

import pytest

from src.services import items as items_service
from src.services.errors import (
    DuplicateInventoryNumberError,
    ItemNotFoundError,
)

from .conftest import get_barcode


class TestEan13:
    """Тесты генерации контрольного разряда EAN-13."""

    def test_check_digit_known_value(self):
        """Контрольный разряд классического примера EAN-13 равен 1."""
        assert items_service.ean13_check_digit("400638133393") == 1

    def test_generated_code_is_13_digits(self, session, cabinets):
        """Сгенерированный штрихкод — 13 цифр с корректным разрядом."""
        cab305, _ = cabinets
        item = items_service.register_item(
            session,
            inventory_number="305-0011",
            name="Принтер HP LaserJet",
            cabinet_id=cab305.id,
        )
        item.purchase_date = datetime.date(2026, 11, 10)
        bc = items_service.assign_barcode(session, item, code_type="ean13")
        assert bc.code_type == "ean13"
        assert len(bc.code) == 13 and bc.code.isdigit()
        payload = bc.code[:12]
        assert bc.code.endswith(str(items_service.ean13_check_digit(payload)))

    def test_check_digit_rejects_bad_input(self):
        """Короткая строка вместо 12 цифр — ValueError."""
        with pytest.raises(ValueError):
            items_service.ean13_check_digit("12345")


class TestBarcodes:
    """Тесты присвоения и поиска по QR/штрихкоду."""

    def test_qr_payload_contains_inventory_number(self, session, items_with_codes):
        """QR-код строится по схеме INV:<инв.номер>:<id>."""
        item = items_with_codes[0]
        code = get_barcode(session, item.id)
        assert code == f"INV:{item.inventory_number}:{item.id}"

    def test_find_by_code_returns_item(self, session, items_with_codes):
        """Поиск по отсканированному коду возвращает единицу."""
        item = items_with_codes[1]
        code = get_barcode(session, item.id)
        found = items_service.find_by_code(session, code)
        assert found.id == item.id

    def test_find_by_unknown_code_raises(self, session):
        """Неизвестный код приводит к ошибке ItemNotFoundError."""
        with pytest.raises(ItemNotFoundError):
            items_service.find_by_code(session, "INV:NOPE:999")


class TestRegisterItem:
    """Тесты регистрации единиц имущества."""

    def test_register_item_assigns_defaults(self, session, cabinets):
        """Новая единица получает статус in_use и категорию по умолчанию."""
        cab305, _ = cabinets
        item = items_service.register_item(
            session,
            inventory_number="305-0099",
            name="Клавиатура Logitech K120",
            cabinet_id=cab305.id,
        )
        assert item.status == "in_use"
        assert item.category == "ПК"

    def test_duplicate_inventory_number_rejected(self, session):
        """Повторная регистрация занятого номера отклоняется."""
        items_service.register_item(
            session, inventory_number="305-0010", name="Мышь A4Tech"
        )
        with pytest.raises(DuplicateInventoryNumberError):
            items_service.register_item(
                session, inventory_number="305-0010", name="Мышь A4Tech-2"
            )
