"""Регрессионный живой тест двух исправленных багов (Xvfb).

Запуск: DISPLAY=:99 python tests/regression_move_paste.py

Баг 1: карточка объекта не обновлялась одиночным кликом по строке
       реестра — кнопка «Переместить» в карточке действовала на прошлый
       объект (например, коммутатор вместо выбранного монитора).
Баг 2: после копирования кода из карточки Ctrl+V не вставлялся
       в поле сканирования (фокус не попадал в поле).
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tkinter as tk  # noqa: E402

# Глушим модальные диалоги: в headless-режиме они ждут клика вечно.
import tkinter.messagebox as _mb  # noqa: E402
from tkinter import ttk  # noqa: E402

from gui.app import App  # noqa: E402

_QUIET: list[str] = []
_mb.showerror = lambda *a, **k: _QUIET.append(str(a))
_mb.showinfo = lambda *a, **k: _QUIET.append(str(a))
_mb.askyesno = lambda *a, **k: True
from gui import widgets as _w  # noqa: E402

_w.notify_error = lambda master, err: _QUIET.append(str(err))
_w.notify_info = lambda master, txt: _QUIET.append(txt)
_w.ask_yesno = lambda master, txt: True

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "regress.db")
if os.path.exists(DB):
    os.remove(DB)

app = App(db_file=DB)
app.update()

failures = []


def check(name, ok, detail=""):
    print(f"[{'OK' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))
    if not ok:
        failures.append(name)


def walk(widget):
    for child in widget.winfo_children():
        yield child
        yield from walk(child)


def card_labels(page):
    return [w for w in walk(page.side) if isinstance(w, tk.Label)]


def card_title(page):
    """Заголовок карточки — наименование объекта (первая метка карточки)."""
    card = page.side.winfo_children()
    if not card:
        return None
    for lbl in walk(card[0]):
        if isinstance(lbl, tk.Label) and lbl.cget("text"):
            text = str(lbl.cget("text"))
            if text.startswith("Карточка объекта"):
                continue
            return text
    return None


items_page = app.pages["items"]
kids = items_page.table.tree.get_children()


def select_by_inv(inv):
    for k in kids:
        if items_page.table.tree.item(k, "values")[0] == inv:
            items_page.table.tree.selection_set(k)
            items_page.table.tree.event_generate("<Button-1>", when="now")
            items_page.table.tree.event_generate("<ButtonRelease-1>", when="now")
            return True
    return False


# ── БАГ 1: карточка следует за одиночным кликом ────────────────────
select_by_inv("305-009")  # двойной клик по коммутатору в прошлом сценарии
items_page.show_card()
app.update()
check(
    "карточка после выбора коммутатора",
    "Коммутатор" in str(card_title(items_page)),
    str(card_title(items_page)),
)

# ОДИНАРНЫЙ клик по монитору — карточка обязана обновиться
select_by_inv("305-004")
app.update()
check(
    "БАГ 1: карточка обновилась одиночным кликом (монитор)",
    "Монитор" in str(card_title(items_page)),
    f"в карточке: {card_title(items_page)}",
)

# диалог «Переместить» теперь показывает выбранную единицу с инв. №
captured = {}
import gui.widgets as gw  # noqa: E402

orig_ask_form = gw.ask_form


def spy_ask_form(master, title, fields):
    captured["title"] = title
    captured["fields"] = fields
    return None


gw.ask_form = spy_ask_form
import gui.views.items_view as iv  # noqa: E402

iv.w.ask_form = spy_ask_form

move_btn = next(
    (
        b
        for b in walk(items_page.side)
        if isinstance(b, ttk.Button) and b.cget("text") == "Переместить"
    ),
    None,
)
check("кнопка «Переместить» есть в карточке", move_btn is not None)
if move_btn is not None:
    move_btn.invoke()
    app.update()
    item_field = next(f for f in captured["fields"] if f["key"] == "item")
    value = str(item_field.get("value"))
    check(
        "БАГ 1: диалог «Переместить» показывает выбранную единицу",
        "305-004" in value and "Монитор" in value,
        value,
    )

# то же для «В ремонт»
repair_btn = next(
    (
        b
        for b in walk(items_page.side)
        if isinstance(b, ttk.Button) and b.cget("text") == "В ремонт"
    ),
    None,
)
if repair_btn is not None:
    repair_btn.invoke()
    app.update()
    item_field = next(f for f in captured["fields"] if f["key"] == "item")
    value = str(item_field.get("value"))
    check(
        "диалог «В ремонт» показывает выбранную единицу",
        "305-004" in value and "Монитор" in value,
        value,
    )

# вкладка «История»: диалог перемещения выбранной единицы
import gui.views.history_view as hv  # noqa: E402

hv.w.ask_form = spy_ask_form
app.show_page("history")
hist = app.pages["history"]
app.update()
for label, item_id in hist._items:
    if "305-004" in label:
        hist.item_var.set(label)
        break
hist.refresh_events()
app.update()
hist_btn = next(
    (
        b
        for b in walk(hist)
        if isinstance(b, ttk.Button) and b.cget("text") == "Переместить"
    ),
    None,
)
if hist_btn is not None:
    hist_btn.invoke()
    app.update()
    item_field = next(f for f in captured["fields"] if f["key"] == "item")
    value = str(item_field.get("value"))
    check(
        "История: диалог «Переместить» показывает выбранную единицу",
        "305-004" in value and "Монитор" in value,
        value,
    )

# ── БАГ 2: вставка кода в поле сканирования ────────────────────────
app.show_page("items")
app.update()
select_by_inv("305-004")
app.update()
items_page.show_card()
app.update()
qr_label = next(
    (
        b
        for b in walk(items_page.side)
        if isinstance(b, tk.Label) and b.cget("cursor") == "hand2"
    ),
)
qr_label.event_generate("<Button-1>", x=5, y=5, when="now")
app.update()
code = None
for _ in range(20):
    try:
        code = app.clipboard_get()
        break
    except tk.TclError:
        time.sleep(0.05)
        app.update()
check("код скопирован из карточки", code == "INV:305-004:4", str(code))

# переход на вкладку «Инвентаризация» — фокус должен сам встать в поле
app.show_page("stocktake")
st_page = app.pages["stocktake"]
app.update()
focused_is_entry = app.focus_get() is st_page.scan_entry
check(
    "БАГ 2: фокус автоматически в поле сканирования",
    focused_is_entry,
    str(app.focus_get()),
)

# Ctrl+V вставляет скопированный код
if focused_is_entry:
    st_page.scan_entry.event_generate("<Control-v>", when="now")
    app.update()
    pasted = st_page.scan_var.get()
    check(
        "БАГ 2: Ctrl+V вставляет код в поле",
        pasted == code,
        f"«{pasted}»",
    )

# кнопка «Вставить» принимает код без клавиатуры
st_page.scan_var.set("")
app.update()
paste_btn = next(
    (
        b
        for b in walk(st_page)
        if isinstance(b, ttk.Button) and b.cget("text") == "Вставить"
    ),
)
check("кнопка «Вставить» есть", paste_btn is not None)
st_page.stocktake_id = None  # сеанс не начат — process_scan покажет инфо
app.update()


# начнём сеанс и проверим полный сценарий кнопкой «Вставить»
def fake_start(master, title, fields):
    if title == "Новая инвентаризация":
        return {"cabinet": "305", "performed_by": "Тест"}
    return None


iv.w.ask_form = fake_start
import gui.views.stocktake_view as svi  # noqa: E402

svi.w.ask_form = fake_start
st_page.start_new()
app.update()
iv.w.ask_form = spy_ask_form
svi.w.ask_form = spy_ask_form
check(
    "сеанс инвентаризации начат",
    "идёт" in st_page.status_line.cget("text"),
    st_page.status_line.cget("text"),
)
paste_btn = next(
    (
        b
        for b in walk(st_page)
        if isinstance(b, ttk.Button) and b.cget("text") == "Вставить"
    ),
)
paste_btn.invoke()
app.update()
found = st_page.found_table.tree.get_children()
check(
    "БАГ 2: кнопка «Вставить» приняла код, единица найдена",
    len(found) == 1,
    f"строк найдено: {len(found)}",
)

app.after(300, app.destroy)
app.mainloop()

gw.ask_form = orig_ask_form
if os.path.exists(DB):
    os.remove(DB)

print()
if failures:
    print(f"ПРОВАЛЕНО: {len(failures)} — {failures}")
    sys.exit(1)
print("ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ")
