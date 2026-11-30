"""Общие фикстуры тестов: база данных в памяти и тестовые данные."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from src.database import Base, make_engine, make_session
from src.models import Cabinet, User
from src.services.items import assign_barcode, register_item


@pytest.fixture()
def session():
    """Сессия SQLAlchemy на чистной in-memory базе."""
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = make_session(engine)
    yield db
    db.close()


@pytest.fixture()
def users(session):
    """Два ответственных сотрудника: передающий и принимающий."""
    custodian = User(full_name="Ольнёв М.А.", role="custodian")
    storekeeper = User(full_name="Баикин К.А.", role="storekeeper")
    session.add_all([custodian, storekeeper])
    session.flush()
    return custodian, storekeeper


@pytest.fixture()
def cabinets(session, users):
    """Кабинет информатики №305 и кабинет №306."""
    custodian, _ = users
    cab305 = Cabinet(
        number="305", name="Кабинет информатики", responsible_id=custodian.id
    )
    cab306 = Cabinet(number="306", name="Лаборатория", responsible_id=custodian.id)
    session.add_all([cab305, cab306])
    session.flush()
    return cab305, cab306


@pytest.fixture()
def items_with_codes(session, cabinets):
    """Три единицы имущества в кабинете 305, каждой присвоен QR-код."""
    cab305, _ = cabinets
    created = []
    for number, name, price in [
        ("305-0001", "Системный блок DNS", 45000.0),
        ("305-0002", 'Монитор AOC 22"', 12000.0),
        ("305-0003", "Проектор Epson EB-X06", 33000.0),
    ]:
        item = register_item(
            session,
            inventory_number=number,
            name=name,
            category="Оборудование",
            price=price,
            cabinet_id=cab305.id,
        )
        assign_barcode(session, item, code_type="qr")
        created.append(item)
    session.flush()
    return created


def get_barcode(session, item_id: int) -> str:
    """Вспомогательная функция: QR-код единицы имущества."""
    from src.models import Barcode

    return session.scalar(select(Barcode.code).where(Barcode.item_id == item_id))
