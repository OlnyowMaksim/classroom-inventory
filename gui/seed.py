"""Демонстрационные данные: кабинет №305, имущество, коды, история."""

from __future__ import annotations

from datetime import datetime, timedelta

from src.models import Barcode, Cabinet, InventoryItem, Movement, Repair, User
from src.services import items


def populate(session) -> None:
    """Заполняет пустую базу правдоподобным набором демонстрации.

    2 сотрудника, 3 кабинета, 12 единиц имущества с QR/EAN-13 кодами,
    по две записи истории (перемещение и ремонт) для наглядности.
    """
    custodian = User(full_name="Баикин К.А.", role="custodian")
    keeper = User(full_name="Смирнова Е.В.", role="keeper")
    session.add_all([custodian, keeper])
    session.flush()

    c305 = Cabinet(
        number="305",
        name="Кабинет информатики",
        responsible_id=custodian.id,
    )
    c306 = Cabinet(
        number="306",
        name="Лаборатория программирования",
        responsible_id=keeper.id,
    )
    c_storage = Cabinet(
        number="С-1",
        name="Комната хранения",
        responsible_id=keeper.id,
    )
    session.add_all([c305, c306, c_storage])
    session.flush()

    base = datetime.now() - timedelta(days=400)
    rows = [
        ("305-001", "Системный блок Astro A50", "ПК",
         "SN-AB501", 38000, 12, c305.id),
        ("305-002", "Системный блок Astro A50", "ПК",
         "SN-AB502", 38000, 12, c305.id),
        ("305-003", "Системный блок Astro A50", "ПК",
         "SN-AB503", 38000, 12, c305.id),
        ("305-004", "Монитор Philips 242V8", "Монитор",
         "SN-PH24-08", 12500, 12, c305.id),
        ("305-005", "Монитор Philips 242V8", "Монитор",
         "SN-PH24-09", 12500, 12, c305.id),
        ("305-006", "Монитор Philips 242V8", "Монитор",
         "SN-PH24-10", 12500, 12, c305.id),
        ("305-007", "Проектор Epson EB-X500", "Проектор",
         "SN-EPX500", 42000, 10, c305.id),
        ("305-008", "МФУ HP LaserJet M141", "Принтер",
         "SN-HP141", 15500, 9, c305.id),
        ("305-009", "Коммутатор D-Link DGS-1024", "Сеть",
         "SN-DL1024", 7900, 8, c305.id),
        ("305-010", "Колонки Genius SP-HF180", "Аудио",
         "SN-GN180", 3200, 8, c305.id),
        ("305-011", "Интерактивная доска IQBoard", "Доска",
         "SN-IQB-78", 55000, 24, c305.id),
        ("305-012", "Пылесос для техники", "Уборка",
         "SN-PV-02", 4500, 6, c_storage.id),
    ]
    for number, name, cat, serial, price, age_months, cab_id in rows:
        session.add(
            InventoryItem(
                inventory_number=number,
                name=name,
                category=cat,
                serial_number=serial,
                price=price,
                purchase_date=(base + timedelta(days=30 * age_months)).date(),
                cabinet_id=cab_id,
            )
        )
    session.flush()

    # каждому объекту — QR и EAN-13
    for item in session.query(InventoryItem).all():
        session.add(
            Barcode(
                code=items.build_qr_payload(item),
                code_type="qr",
                item_id=item.id,
            )
        )
        session.add(
            Barcode(
                code=items.generate_ean13(item),
                code_type="ean13",
                item_id=item.id,
            )
        )
    session.flush()

    # история: проектор ездил в ремонт, пылесос передавали в 306 и вернули
    projector = session.query(InventoryItem).filter_by(
        inventory_number="305-007"
    ).one()
    vacuum = session.query(InventoryItem).filter_by(
        inventory_number="305-012"
    ).one()
    session.add(
        Repair(
            item_id=projector.id,
            started_at=datetime.now() - timedelta(days=60),
            finished_at=datetime.now() - timedelta(days=47),
            defect="Перегрев и аварийное отключение лампы",
            performed_by="СЦ «ПроекторСервис»",
            result="Заменён блок питания и фильтр",
            cost=4800,
        )
    )
    session.add_all(
        [
            Movement(
                item_id=vacuum.id,
                from_cabinet_id=c_storage.id,
                to_cabinet_id=c306.id,
                from_user_id=keeper.id,
                to_user_id=custodian.id,
                moved_at=datetime.now() - timedelta(days=30),
                reason="Временная передача на неделю для уборки",
            ),
            Movement(
                item_id=vacuum.id,
                from_cabinet_id=c306.id,
                to_cabinet_id=c_storage.id,
                from_user_id=custodian.id,
                to_user_id=keeper.id,
                moved_at=datetime.now() - timedelta(days=23),
                reason="Возврат в комнату хранения",
            ),
        ]
    )
    session.commit()
