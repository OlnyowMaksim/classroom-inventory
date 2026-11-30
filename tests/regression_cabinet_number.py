"""Живая проверка отчёта о недостачах: в отчёте номер кабинета, не id.

Запуск: DISPLAY=:99 python tests/regression_cabinet_number.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tkinter.messagebox as _mb  # noqa: E402

_QUIET: list[str] = []
_mb.showerror = lambda *a, **k: _QUIET.append(str(a))
_mb.showinfo = lambda *a, **k: _QUIET.append(str(a))
_mb.askyesno = lambda *a, **k: True

from gui import widgets as gw  # noqa: E402
from gui.app import App  # noqa: E402

gw.notify_error = lambda master, err: _QUIET.append(str(err))
gw.notify_info = lambda master, txt: _QUIET.append(txt)
gw.ask_yesno = lambda master, txt: True

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cabnum.db")
if os.path.exists(DB):
    os.remove(DB)

app = App(db_file=DB)
app.update()
failures = []


def check(name, ok, detail=""):
    print(f"[{'OK' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))
    if not ok:
        failures.append(name)


# начинаем инвентаризацию кабинета 305
def fake_start(master, title, fields):
    if title == "Новая инвентаризация":
        return {"cabinet": "305", "performed_by": "Тест"}
    return None


orig_ask_form = gw.ask_form
gw.ask_form = fake_start
import gui.views.stocktake_view as svi  # noqa: E402

svi.w.ask_form = fake_start
app.show_page("stocktake")
st_page = app.pages["stocktake"]
app.update()
st_page.start_new()
app.update()
gw.ask_form = orig_ask_form
svi.w.ask_form = orig_ask_form
check(
    "сеанс начат",
    "идёт" in st_page.status_line.cget("text")
    and "305" in st_page.status_line.cget("text"),
    st_page.status_line.cget("text"),
)

# сканируем одну единицу, завершаем — отчёт о недостачах
session = app.new_session()
from src.models import Barcode  # noqa: E402

code = session.query(Barcode).first().code
session.close()
st_page.scan_var.set(code)
st_page.process_scan()
app.update()
st_page.finish()
app.update()

report_text = st_page.report_label.cget("text")
print("Текст отчёта:")
print("  " + report_text.replace("\n", "\n  "))
check(
    "в отчёте «Кабинет: 305» (не id=1)",
    "Кабинет: 305" in report_text and "Кабинет: 1\n" not in report_text,
    report_text.splitlines()[1] if len(report_text.splitlines()) > 1 else "",
)

# и в PDF
from gui.report_missing import build_missing_report_pdf  # noqa: E402

pdf = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cabnum.pdf")
build_missing_report_pdf(st_page._last_report, pdf)
raw = open(pdf, "rb").read()
check("PDF создан", os.path.exists(pdf) and len(raw) > 1000, f"{len(raw)} байт")

app.after(300, app.destroy)
app.mainloop()
os.remove(DB)
os.remove(pdf)

print()
if failures:
    print(f"ПРОВАЛЕНО: {failures}")
    sys.exit(1)
print("ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ")
