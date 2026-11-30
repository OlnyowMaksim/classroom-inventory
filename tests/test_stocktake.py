"""Unit-тесты сервиса инвентаризации и отчёта о недостачах (ISSUE-14)."""

from __future__ import annotations

import pytest

from src.services import stocktake as st_service
from src.services.errors import (
    AlreadyScannedError,
    ItemNotInCabinetError,
    StocktakeNotActiveError,
)

from .conftest import get_barcode


class TestStocktake:
    """Тесты сеанса инвентаризации и сканирования."""

    def test_scan_marks_item_found(self, session, cabinets, items_with_codes):
        """Сканирование QR отмечает единицу найденной."""
        cab305, _ = cabinets
        st = st_service.start_stocktake(session, cab305.id, "Ольнёв М.А.")
        code = get_barcode(session, items_with_codes[0].id)
        line = st_service.scan_code(session, st, code)
        assert line.found is True

    def test_scan_foreign_item_rejected(
        self, session, cabinets, users, items_with_codes
    ):
        """Единица из другого кабинета не принимается."""
        cab305, cab306 = cabinets
        item = items_with_codes[0]
        item.cabinet_id = cab306.id
        st = st_service.start_stocktake(session, cab305.id)
        code = get_barcode(session, item.id)
        with pytest.raises(ItemNotInCabinetError):
            st_service.scan_code(session, st, code)

    def test_scan_after_finish_rejected(self, session, cabinets, items_with_codes):
        """После завершения инвентаризации сканирование запрещено."""
        cab305, _ = cabinets
        st = st_service.start_stocktake(session, cab305.id)
        st_service.finish_stocktake(session, st)
        code = get_barcode(session, items_with_codes[0].id)
        with pytest.raises(StocktakeNotActiveError):
            st_service.scan_code(session, st, code)

    def test_double_scan_rejected(self, session, cabinets, items_with_codes):
        """Повторное сканирование той же единицы запрещено."""
        cab305, _ = cabinets
        st = st_service.start_stocktake(session, cab305.id)
        code = get_barcode(session, items_with_codes[0].id)
        st_service.scan_code(session, st, code)
        with pytest.raises(AlreadyScannedError):
            st_service.scan_code(session, st, code)


class TestMissingReport:
    """Тесты отчёта о недостающем имуществе."""

    def test_unscanned_items_reported_missing(
        self, session, cabinets, items_with_codes
    ):
        """Не отсканированные единицы попадают в отчёт о недостачах."""
        cab305, _ = cabinets
        st = st_service.start_stocktake(session, cab305.id)
        # отсканированы только две единицы из трёх
        for item in items_with_codes[:2]:
            st_service.scan_code(session, st, get_barcode(session, item.id))
        st_service.finish_stocktake(session, st)

        report = st_service.missing_report(session, st)
        assert report.checked == 3
        assert report.found == 2
        assert len(report.missing) == 1
        assert report.missing[0].inventory_number == "305-0003"
        assert report.missing_total_price == 33000.0
        # в отчёте номер кабинета, а не его id в базе (баг «Кабинет: 1»)
        assert report.cabinet_number == "305"

    def test_full_scan_report_is_empty(self, session, cabinets, items_with_codes):
        """При полном сканировании отчёт пуст."""
        cab305, _ = cabinets
        st = st_service.start_stocktake(session, cab305.id)
        for item in items_with_codes:
            st_service.scan_code(session, st, get_barcode(session, item.id))
        st_service.finish_stocktake(session, st)

        report = st_service.missing_report(session, st)
        assert report.missing == []
        assert report.cabinet_number == "305"
        assert report.missing_total_price == 0.0
