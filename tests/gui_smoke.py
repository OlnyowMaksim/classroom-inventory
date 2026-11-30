"""Smoke-тест GUI под Xvfb: все вкладки, скриншоты, бизнес-сценарии.

Запуск: xvfb-run -a python tests/gui_smoke.py
Скриншоты сохраняются в tests/golden/.
"""

from __future__ import annotations

import os
import sys
import time
import tkinter as tk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.path.join(TESTS_DIR, "golden")
DB_FILE = os.path.join(TESTS_DIR, "gui_smoke.db")
os.makedirs(SHOTS, exist_ok=True)
if os.path.exists(DB_FILE):
    os.remove(DB_FILE)

from gui.app import APP_TITLE, App  # noqa: E402
from gui import seed  # noqa: E402,F401  (проверка импорта демо-модуля)
from src.database import Base, make_engine, make_session  # noqa: E402,F401
from src.models import Barcode, Cabinet, InventoryItem, TransferAct, User  # noqa: E402
from src.services import acts, items, movements, repairs, stocktake  # noqa: E402,F401
from src.services.errors import InventoryError  # noqa: E402

# Глушим модальные диалоги: в headless-режиме они ждут клика вечно.
import tkinter.messagebox as _mb  # noqa: E402

_QUIET: list[str] = []
_mb.showerror = lambda *a, **k: _QUIET.append(a[1] if len(a) > 1 else str(a))
_mb.showinfo = lambda *a, **k: _QUIET.append(a[1] if len(a) > 1 else str(a))
_mb.askyesno = lambda *a, **k: True
from gui import widgets as _w  # noqa: E402

_w.notify_error = lambda master, err: _QUIET.append(str(err))
_w.notify_info = lambda master, txt: _QUIET.append(txt)
_w.ask_yesno = lambda master, txt: True

PASSED: list[str] = []
FAILED: list[str] = []


def check(name, condition, detail=""):
    if condition:
        PASSED.append(name)
    else:
        FAILED.append(f"{name}: {detail}")
        print(f"FAIL {name} {detail}")


def shot(app, page_key, filename):
    app.show_page(page_key)
    app.update_idletasks()
    app.update()
    # даём X-серверу время отрисовать кадр (иначе первый снимок пуст)
    app.after(120, lambda: None)
    for _ in range(6):
        app.update()
        time.sleep(0.05)
    x, y = app.winfo_rootx(), app.winfo_rooty()
    w, h = app.winfo_width(), app.winfo_height()
    try:
        import mss

        with mss.mss() as sct:
            sct.shot(
                mon=-1,
                output=os.path.join(SHOTS, filename),
            )
        # mss делает снимок всего экрана; вырежем окно через PIL
        from PIL import Image

        img = Image.open(os.path.join(SHOTS, filename))
        max_w, max_h = sct_width_height()
        crop = img.crop((x, y, min(x + w, max_w), min(y + h, max_h)))
        if crop.width < 10 or crop.height < 10:
            raise RuntimeError(
                f"пустой кроп {crop.size}: окно ещё не отрисовано"
            )
        crop.save(os.path.join(SHOTS, filename))
        PASSED.append(f"скриншот {filename}")
    except Exception as exc:  # noqa: BLE001
        FAILED.append(f"скриншот {filename}: {exc}")
        print(f"FAIL скриншот {filename}: {exc}")


_screen_size = None


def sct_width_height():
    global _screen_size
    if _screen_size is None:
        import mss

        with mss.mss() as sct:
            box = sct.monitors[0]
            _screen_size = (box["width"], box["height"])
    return _screen_size


def main() -> int:
    app = App(db_file=DB_FILE)
    app.deiconify()
    app.geometry("1180x740+40+30")
    app.update()
    time.sleep(0.2)
    app.update()

    check("заголовок окна", APP_TITLE in app.title(), app.title())

    # подпись пользователя в сайдбаре — всегда «Администратор»
    check(
        "подпись пользователя — Администратор",
        app.user_var.get() == "Пользователь: Администратор",
        app.user_var.get(),
    )

    # ── вкладка «Имущество» ─────────────────────────────────────────
    app.show_page("items")
    items_page = app.pages["items"]
    items_page.refresh()
    app.update()
    rows = items_page.table.tree.get_children()
    check("реестр имущества не пуст", len(rows) >= 12, f"строк: {len(rows)}")
    shot(app, "items", "01_items.png")

    # поиск работает по наименованию: «монитор» находит 3 монитора
    items_page.search_var.set("монитор")
    app.update()
    found = items_page.table.tree.get_children()
    names = [
        items_page.table.tree.item(child, "values")[1] for child in found
    ]
    check(
        "поиск по наименованию «монитор»",
        len(found) == 3 and all("Монитор" in n for n in names),
        f"строк: {len(found)}, найдено: {names}",
    )
    # поиск по инвентарному номеру больше не находит строк
    items_page.search_var.set("305-001")
    app.update()
    check(
        "поиск не реагирует на инвентарный номер",
        len(items_page.table.tree.get_children()) == 0,
        "по инв. номеру что-то нашлось",
    )
    items_page.search_var.set("")
    app.update()

    # сортировка по столбцу «Цена»: клик по заголовку упорядочивает строки
    price_index = list(items_page.table.tree["columns"]).index("price")
    items_page.table.sort_by("price")
    app.update()
    prices = [
        float(
            items_page.table.tree.item(child, "values")[price_index]
            .replace(" ", "")
        )
        for child in items_page.table.tree.get_children()
    ]
    check(
        "сортировка по цене по возрастанию",
        prices == sorted(prices),
        f"порядок: {prices}",
    )
    items_page.table.sort_by("price")  # второй клик — по убыванию
    app.update()
    prices_desc = [
        float(
            items_page.table.tree.item(child, "values")[price_index]
            .replace(" ", "")
        )
        for child in items_page.table.tree.get_children()
    ]
    check(
        "повторный клик — сортировка по убыванию",
        prices_desc == sorted(prices_desc, reverse=True),
        f"порядок: {prices_desc}",
    )

    # карточка по двойному клику
    items_page = app.pages["items"]
    # строки могли пересоздаться после поиска/сортировки — ищем проектор
    projector_row = None
    for child in items_page.table.tree.get_children():
        if "Проектор" in items_page.table.tree.item(child, "values")[1]:
            projector_row = child
            break
    check("проектор найден в реестре", projector_row is not None)
    if projector_row:
        items_page.table.tree.selection_set(projector_row)
    items_page.show_card()
    app.update()
    card_texts = [
        lbl.cget("text")
        for lbl in items_page.side.winfo_children()[0].winfo_children()
        if isinstance(lbl, tk.Label)
    ]
    check(
        "карточка объекта открыта",
        any("Проектор" in t for t in card_texts),
        str(card_texts)[:200],
    )
    shot(app, "items", "02_item_card.png")

    # ── календарь в форме регистрации (tkcalendar подхватился) ────────
    from gui import widgets as w_mod

    check(
        "tkcalendar доступен: поля дат с календарём",
        w_mod.HAS_TKCALENDAR,
        "tkcalendar не установлен, поля дат — обычный ввод",
    )

    # ── добавление кабинета через сервис формы ────────────────────────
    session = app.new_session()
    from src.services.items import register_cabinet

    register_cabinet(session, number="307", name="Лаборатория robotics")
    session.commit()
    session.close()
    items_page.refresh()
    app.update()
    check(
        "кабинет 307 появился в фильтре",
        "307" in items_page.cabinet_box["values"],
        str(items_page.cabinet_box["values"]),
    )

    # ── регистрация единицы с датой из календаря ──────────────────────
    session = app.new_session()
    from datetime import date as d

    new_item = items.register_item(
        session,
        inventory_number="307-001",
        name="Ноутбук Acer Aspire 5",
        category="Ноутбук",
        price=52000,
        cabinet_id=session.query(Cabinet).filter_by(number="307").one().id,
        purchase_date=d(2026, 11, 1),
    )
    items.assign_barcode(session, new_item, "qr")
    items.assign_barcode(session, new_item, "ean13")
    session.commit()
    new_item_id = new_item.id
    session.close()
    items_page.refresh()
    app.update()
    items_page.search_var.set("Ноутбук Acer")
    app.update()
    check(
        "новая единица найдена поиском по наименованию",
        len(items_page.table.tree.get_children()) == 1,
        "ноутбук не найден",
    )
    items_page.search_var.set("")
    app.update()

    # ── отрицательная цена отклоняется сервисом ───────────────────────
    session = app.new_session()
    try:
        items.register_item(
            session, inventory_number="307-002", name="Тест", price=-100
        )
        negative_rejected = False
    except InventoryError:
        negative_rejected = True
    session.rollback()
    session.close()
    check("отрицательная цена отклоняется", negative_rejected)

    # ── удаление имущества ────────────────────────────────────────────
    session = app.new_session()
    items.delete_item(session, new_item_id)
    session.commit()
    left = session.query(InventoryItem).filter_by(id=new_item_id).count()
    session.close()
    check("удаление имущества работает", left == 0)
    items_page.refresh()
    app.update()

    # ── вкладка «Инвентаризация»: полный сценарий ───────────────────
    session = app.new_session()
    cabinet_305 = (
        session.query(Cabinet).filter_by(number="305").one()
    )
    qr_codes = [
        bc.code
        for bc in session.query(Barcode)
        .filter(Barcode.code_type == "qr")
        .join(InventoryItem, InventoryItem.id == Barcode.item_id)
        .filter(InventoryItem.cabinet_id == cabinet_305.id)
        .order_by(Barcode.item_id)
        .all()
    ]
    # EAN-13 второго объекта — для проверки сканирования штрихкода
    second_ean = (
        session.query(Barcode)
        .filter(Barcode.code_type == "ean13")
        .join(InventoryItem, InventoryItem.id == Barcode.item_id)
        .filter(InventoryItem.cabinet_id == cabinet_305.id)
        .order_by(Barcode.item_id)
        .offset(1)
        .first()
    )
    session.close()

    app.show_page("stocktake")
    st_page = app.pages["stocktake"]
    # начинаем сеанс напрямую сервисом (в GUI-диалог нельзя ввести в smoke)
    session = app.new_session()
    sk = stocktake.start_stocktake(
        session, cabinet_305.id, performed_by="Администратор"
    )
    session.commit()
    st_page._load_session(sk.id)
    app.update()

    # сканируем всё, кроме двух последних (они дадут недостачу);
    # второй по счёту код сканируем как EAN-13 — оба типа кодов работают
    scanned = 0
    for i, code in enumerate(qr_codes[:-2]):
        st_page.scan_var.set(second_ean.code if i == 1 else code)
        st_page.process_scan()
        app.update()
        scanned += 1
    # повторное сканирование должно быть отклонено (диалог заглушён)
    st_page.scan_var.set(qr_codes[0])
    st_page.process_scan()
    app.update()

    found_rows = st_page.found_table.tree.get_children()
    check(
        "сканирование отметило единицы",
        len(found_rows) == scanned,
        f"строк в таблице: {len(found_rows)}, ожидалось {scanned}",
    )
    shot(app, "stocktake", "03_stocktake_scan.png")

    # завершаем и формируем отчёт
    st_page.stocktake_id = sk.id
    st_page.finish()
    app.update()
    report = st_page._last_report
    check(
        "отчёт о недостачах: 2 единицы",
        len(report.missing) == 2,
        f"недостающих: {len(report.missing)}",
    )
    check(
        "прогресс 9 из 11",
        report.checked == 11 and report.found == 9,
        f"{report.found}/{report.checked}",
    )
    shot(app, "stocktake", "04_missing_report.png")

    # сохраняем PDF-отчёт
    from gui.report_missing import build_missing_report_pdf

    pdf_path = os.path.join(SHOTS, "missing_report.pdf")
    build_missing_report_pdf(report, pdf_path)
    check(
        "PDF-отчёт создан",
        os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 1000,
    )

    # ── вкладка «История» ───────────────────────────────────────────
    app.show_page("history")
    hist = app.pages["history"]
    hist.on_show()
    app.update()
    # выбираем проектор (есть ремонт в демо-данных)
    for label, item_id in hist._items:
        if "Проектор" in label:
            hist.item_var.set(label)
            break
    hist.refresh_events()
    app.update()
    rep_rows = hist.repair_table.tree.get_children()
    hist.move_table.tree.get_children()  # строки таблицы перемещений
    check(
        "история ремонтов проектора",
        len(rep_rows) == 1,
        f"строк ремонтов: {len(rep_rows)}",
    )
    shot(app, "history", "05_history.png")

    # перемещение пылесоса уже есть в демо-данных: 2 записи
    for label, item_id in hist._items:
        if "Пылесос" in label:
            hist.item_var.set(label)
            break
    hist.refresh_events()
    app.update()
    check(
        "история перемещений пылесоса",
        len(hist.move_table.tree.get_children()) == 2,
        f"строк: {len(hist.move_table.tree.get_children())}",
    )
    # кабинеты в перемещениях показываются полным названием
    move_vals = [
        hist.move_table.tree.item(child, "values")
        for child in hist.move_table.tree.get_children()
    ]
    check(
        "перемещения: полные названия кабинетов",
        all(
            "С-1 — Комната хранения" in v[1] or "306 — Лаборатория" in v[1]
            for v in move_vals
        )
        and all(
            "С-1 — Комната хранения" in v[2] or "306 — Лаборатория" in v[2]
            for v in move_vals
        ),
        str(move_vals)[:200],
    )

    # ── вкладка «Акты» ──────────────────────────────────────────────
    session = app.new_session()
    users = session.query(User).order_by(User.id).all()
    act = acts.create_act(
        session,
        "2026-001",
        from_user_id=users[0].id,
        to_user_id=users[1].id,
    )
    projector = (
        session.query(InventoryItem)
        .filter_by(inventory_number="305-007")
        .one()
    )
    board = (
        session.query(InventoryItem)
        .filter_by(inventory_number="305-011")
        .one()
    )
    acts.add_line(session, act, projector.id, "Исправно, после ремонта")
    acts.add_line(session, act, board.id, "Исправно")
    session.commit()
    act_id = act.id
    session.close()

    app.show_page("acts")
    acts_page = app.pages["acts"]
    acts_page.refresh()
    app.update()
    acts_page.acts_table.tree.selection_set(
        acts_page.acts_table.tree.get_children()[0]
    )
    acts_page.select_act()
    app.update()
    line_rows = acts_page.lines_table.tree.get_children()
    check(
        "акт содержит 2 позиции",
        len(line_rows) == 2,
        f"позиций: {len(line_rows)}",
    )
    shot(app, "acts", "06_acts.png")

    # подпись и экспорт
    acts_page.sign_act()
    app.update()
    from gui.act_document import build_act_docx

    session = app.new_session()
    act = session.get(TransferAct, act_id)
    docx_path = os.path.join(SHOTS, "act_2026-001.docx")
    build_act_docx(session, act, docx_path)
    session.close()
    check(
        "акт экспортирован в docx",
        os.path.exists(docx_path) and os.path.getsize(docx_path) > 4000,
    )

    # ── этикетки ────────────────────────────────────────────────────
    from gui.label_sheet import build_labels_pdf

    session = app.new_session()
    objs = session.query(InventoryItem).limit(7).all()
    labels_path = os.path.join(SHOTS, "labels.pdf")
    placed = build_labels_pdf(objs, session, labels_path)
    session.close()
    check("этикетки: 7 размещено", placed == 7, f"placed={placed}")
    check(
        "labels.pdf создан",
        os.path.exists(labels_path) and os.path.getsize(labels_path) > 1000,
    )

    app.destroy()

    print()
    print(f"ИТОГО: {len(PASSED)} успешно, {len(FAILED)} с ошибками")
    if FAILED:
        print("Ошибки:")
        for f in FAILED:
            print(" -", f)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
