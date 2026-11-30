"""Unit-тесты перемещений, ремонтов и актов приёма-передачи (ISSUE-15, 16)."""

from __future__ import annotations

import pytest

from src.services import acts as acts_service
from src.services import movements as movements_service
from src.services import repairs as repairs_service
from src.services.errors import (
    ActAlreadySignedError,
    ActiveRepairError,
    EmptyActError,
    SameCabinetError,
    WrongItemLocationError,
)


class TestMovements:
    """Тесты регистрации перемещений."""

    def test_movement_updates_item_location(self, session, cabinets, items_with_codes):
        """Перемещение меняет кабинет единицы и пишет историю."""
        cab305, cab306 = cabinets
        item = items_with_codes[0]
        mv = movements_service.register_movement(
            session, item.id, cab305.id, cab306.id, reason="Передача в лабораторию"
        )
        assert mv.from_cabinet_id == cab305.id
        assert item.cabinet_id == cab306.id
        assert len(movements_service.movement_history(session, item.id)) == 1

    def test_movement_to_same_cabinet_rejected(
        self, session, cabinets, items_with_codes
    ):
        """Перемещение в тот же кабинет отклоняется."""
        cab305, _ = cabinets
        with pytest.raises(SameCabinetError):
            movements_service.register_movement(
                session, items_with_codes[0].id, cab305.id, cab305.id
            )

    def test_movement_from_wrong_location_rejected(
        self, session, cabinets, items_with_codes
    ):
        """Нельзя передать единицу из кабинета, где её нет."""
        cab305, cab306 = cabinets
        with pytest.raises(WrongItemLocationError):
            movements_service.register_movement(
                session, items_with_codes[0].id, cab306.id, cab305.id
            )


class TestRepairs:
    """Тесты жизненного цикла ремонта."""

    def test_repair_changes_item_status(self, session, items_with_codes):
        """Приёмка в ремонт переводит единицу в статус in_repair."""
        item = items_with_codes[0]
        repair = repairs_service.send_to_repair(
            session, item.id, "Не запускается, мигает индикатор"
        )
        assert item.status == "in_repair"
        assert repair.finished_at is None

    def test_second_active_repair_rejected(self, session, items_with_codes):
        """Повторная приёмка в ремонт при незавершённом — ошибка."""
        item = items_with_codes[0]
        repairs_service.send_to_repair(session, item.id, "Не работает")
        with pytest.raises(ActiveRepairError):
            repairs_service.send_to_repair(session, item.id, "Снова не работает")

    def test_finish_repair_returns_item(self, session, items_with_codes):
        """Завершение ремонта возвращает единицу в эксплуатацию."""
        item = items_with_codes[0]
        repair = repairs_service.send_to_repair(session, item.id, "Замена БП")
        repairs_service.finish_repair(
            session, repair.id, result="Заменён БП", cost=3500
        )
        assert item.status == "in_use"
        assert repair.finished_at is not None
        assert repair.cost == 3500


class TestActs:
    """Тесты актов приёма-передачи."""

    def test_sign_act_with_lines(self, session, users, items_with_codes):
        """Акт с позициями подписывается успешно."""
        custodian, storekeeper = users
        act = acts_service.create_act(
            session, "АП-2026-011", custodian.id, storekeeper.id
        )
        acts_service.add_line(session, act, items_with_codes[0].id, "Исправно")
        acts_service.add_line(
            session, act, items_with_codes[1].id, "Царапина на корпусе"
        )
        acts_service.sign_act(session, act)
        assert act.status == "signed"

    def test_sign_empty_act_rejected(self, session, users):
        """Пустой акт подписать нельзя."""
        custodian, storekeeper = users
        act = acts_service.create_act(
            session, "АП-2026-012", custodian.id, storekeeper.id
        )
        with pytest.raises(EmptyActError):
            acts_service.sign_act(session, act)

    def test_add_line_to_signed_act_rejected(self, session, users, items_with_codes):
        """В подписанный акт нельзя добавить позицию."""
        custodian, storekeeper = users
        act = acts_service.create_act(
            session, "АП-2026-013", custodian.id, storekeeper.id
        )
        acts_service.add_line(session, act, items_with_codes[0].id)
        acts_service.sign_act(session, act)
        with pytest.raises(ActAlreadySignedError):
            acts_service.add_line(session, act, items_with_codes[2].id)
