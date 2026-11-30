"""Живая проверка копирования кода из карточки (под Xvfb).

Запуск: DISPLAY=:99 python tests/copy_code_live.py
Открывает карточку первой единицы, эмулирует клик по коду
и нажатия кнопок «⧉», проверяет буфер обмена и уведомление.
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tkinter as tk  # noqa: E402
from tkinter import ttk  # noqa: E402

from gui.app import App  # noqa: E402

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "copy_test.db")
if os.path.exists(DB):
    os.remove(DB)

app = App(db_file=DB)
app.update()

page = app.pages["items"]
page.table.tree.selection_set(page.table.tree.get_children()[0])
page.show_card()
app.update()


def walk(widget):
    for child in widget.winfo_children():
        yield child
        yield from walk(child)


def clipboard_retry():
    """Читает буфер обмена, переживая гонки X11-селекции."""
    for _ in range(20):
        try:
            return app.clipboard_get()
        except tk.TclError:
            time.sleep(0.05)
            app.update()
    raise AssertionError("буфер обмена пуст после ожидания")


card = page.side.winfo_children()[0]
code_labels = [
    w for w in walk(card) if isinstance(w, tk.Label) and w.cget("cursor") == "hand2"
]
assert len(code_labels) == 2, "ожидались метки QR и EAN-13"
qr_label = code_labels[0]
qr_code = qr_label.cget("text")
print("QR-код в карточке:", qr_code)

# шпион: фиксирует вызовы copy_code при кликах
copied = []
orig_copy = page.copy_code


def spy(code):
    orig_copy(code)
    copied.append(code)


page.copy_code = spy

# 1) клик по самому коду
# when="now": событие обрабатывается синхронно, а не через очередь X11
qr_label.event_generate("<Enter>", x=5, y=5, when="now")
for _ in range(5):
    qr_label.event_generate("<Button-1>", x=5, y=5, when="now")
    app.update()
    if copied:
        break
    time.sleep(0.05)
print("copied после клика:", copied)
assert copied and copied[0] == qr_code, f"клик не вызвал copy_code: {copied}"
assert clipboard_retry() == qr_code, "клик не скопировал код в буфер"
print("Буфер после клика:", qr_code)
assert clipboard_retry() == qr_code, "клик не скопировал код в буфер"
print("Буфер после клика:", qr_code)

# 2) кнопки «⧉» — обе (QR и EAN-13)
btns = [
    child
    for fr in walk(card)
    if isinstance(fr, (tk.Frame, ttk.Frame))
    for child in fr.winfo_children()
    if isinstance(child, ttk.Button) and child.cget("text") == "⧉"
]
assert len(btns) == 2, f"ожидались 2 кнопки, найдено {len(btns)}"
copied.clear()
for btn in btns:
    btn.invoke()
    app.update()
print("Кнопки скопировали:", copied)
assert set(copied) == {
    "INV:305-001:1",
    "2000000000015",
}, f"кнопки скопировали не те коды: {copied}"

# 3) всплывающее уведомление «Скопировано»
tops = [
    t
    for t in walk(app)
    if isinstance(t, tk.Toplevel)
    and t.winfo_children()
    and "Скопировано" in str(t.winfo_children()[0].cget("text"))
]
assert tops, "уведомление не появилось"
print("Уведомление:", tops[0].winfo_children()[0].cget("text"))

app.after(500, app.destroy)
app.mainloop()

if os.path.exists(DB):
    os.remove(DB)
print("OK: копирование кликом и кнопкой работает")
