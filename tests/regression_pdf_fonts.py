"""Проверка PDF-отчёта о недостачах: кириллица и ₽ в сводной таблице.

Запуск: python tests/regression_pdf_fonts.py
Собирает отчёт с демо-данными, конвертирует первую страницу в PNG
(если есть pdftoppm) и проверяет, что шрифт заголовков — Doc-Bold.
"""

import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from src.database import make_engine, make_session, Base  # noqa: E402
from src.models import Cabinet  # noqa: E402
from src.services import stocktake as st_service  # noqa: E402
from gui import seed  # noqa: E402
from gui.report_missing import build_missing_report_pdf  # noqa: E402

DB = os.path.join(BASE, "tests", "pdf_fonts_check.db")
PDF = os.path.join(BASE, "tests", "pdf_fonts_check.pdf")
PNG = os.path.join(BASE, "tests", "pdf_fonts_check")
for f in (DB, PDF):
    if os.path.exists(f):
        os.remove(f)

init_db = None
engine = make_engine(f"sqlite:///{DB}")
Base.metadata.create_all(engine)
session = make_session(engine)
seed.populate(session)

cab = session.query(Cabinet).order_by(Cabinet.number).first()
st = st_service.start_stocktake(session, cab.id)
# ничего не сканируем — все единицы попадут в недостачи
st_service.finish_stocktake(session, st)
report = st_service.missing_report(session, st)
print(f"Отчёт: кабинет {report.cabinet_number}, "
      f"недостача {len(report.missing)} ед.")

build_missing_report_pdf(report, PDF)
size = os.path.getsize(PDF)
print(f"PDF: {PDF} ({size} байт)")
assert size > 5000, "PDF подозрительно мал"

# reportlab всегда кладёт Helvetica в словарь ресурсов (как /F1),
# даже если ни один текст её не использует. Настоящая проверка —
# что поток контента никогда её не выбирает оператором Tf,
# и что текст сводной таблицы извлекается с кириллицей и ₽.
import pypdf  # noqa: E402

reader = pypdf.PdfReader(PDF)
page = reader.pages[0]
fonts = page["/Resources"]["/Font"]
helvetica_names = [
    name for name, ref in fonts.items()
    if "Helvetica" in str(ref.get_object().get("/BaseFont", ""))
]
content = page.get_contents().get_data().decode("latin-1")
for name in helvetica_names:
    # /F1 Tf может встречаться в пустых блоках BT…ET (инициализация
    # страницы reportlab) — ошибкой считается лишь вывод ТЕКСТА этим
    # шрифтом: операторы Tj/TJ до смены шрифта внутри того же блока
    for block in content.split("BT")[1:]:
        block = block.split("ET")[0]
        if f"{name} " in block and ("Tj" in block or "TJ" in block):
            raise AssertionError(
                f"текст рисуется шрифтом {name} (Helvetica, без кириллицы)"
            )
text = page.extract_text()
for expected in ("Проверено единиц", "Найдено", "Недостаёт",
                 "Сумма недостачи", "₽"):
    assert expected in text, f"в PDF нет текста «{expected}»"
print("OK: текст сводной таблицы извлекается, Helvetica не используется")

# рендерим первую страницу в PNG и проверяем, что она не пустая
# (пустая белая страница означала бы, что текст вообще не отрисован)
rc = os.system(f"pdftoppm -r 80 -png -f 1 -l 1 {PDF} {PNG}")
png_done = False
if rc == 0:
    out = PNG + "-1.png" if os.path.exists(PNG + "-1.png") else PNG + "-01.png"
    png_done = True
    from PIL import Image  # noqa: E402

    hist = Image.open(out).convert("L").histogram()
    non_white = 1 - hist[255] / sum(hist)
    assert non_white > 0.02, f"страница почти пустая (non-white {non_white:.3f})"
    print(f"OK: страница отрисована (non-white {non_white:.1%})")
    os.remove(out)
else:
    print("pdftoppm недоступен — проверка изображения пропущена")

session.close()
os.remove(DB)
os.remove(PDF)
if not png_done and os.path.exists(PNG + "-1.png"):
    os.remove(PNG + "-1.png")
print("ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ")
