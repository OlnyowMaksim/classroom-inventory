"""Генерация официального акта приёма-передачи в формате .docx."""

from __future__ import annotations

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

from src.models import Cabinet, InventoryItem, TransferAct, User

CENTER = WD_ALIGN_PARAGRAPH.CENTER
RIGHT = WD_ALIGN_PARAGRAPH.RIGHT
JUSTIFY = WD_ALIGN_PARAGRAPH.JUSTIFY


def build_act_docx(session, act: TransferAct, path: str) -> None:
    """Формирует печатную форму акта приёма-передачи имущества."""
    users = {u.id: u.full_name for u in session.query(User).all()}
    cabinets = {c.id: c.number for c in session.query(Cabinet).all()}
    from_user = users.get(act.from_user_id, "—")
    to_user = users.get(act.to_user_id, "—")

    doc = Document()
    for section in doc.sections:
        section.left_margin = Cm(2.5)
        section.right_margin = Cm(1.5)
        section.top_margin = Cm(2)
        section.bottom_margin = Cm(2)

    styles = doc.styles
    styles["Normal"].font.name = "Times New Roman"
    styles["Normal"].font.size = Pt(12)

    head = doc.add_paragraph()
    head.alignment = CENTER
    run = head.add_run(
        "АКТ ПРИЁМА-ПЕРЕДАЧИ ИМУЩЕСТВА\n"
        f"№ {act.act_number} от {act.act_date.strftime('%d.%m.%Y')}"
    )
    run.bold = True
    run.font.size = Pt(14)

    doc.add_paragraph()
    intro = doc.add_paragraph(
        f"Настоящий акт составлен в том, что {from_user} передаёт, "
        f"а {to_user} принимает следующее имущество:"
    )
    intro.alignment = JUSTIFY

    table = doc.add_table(rows=1, cols=5)
    table.style = "Table Grid"
    hdr = table.rows[0].cells
    for i, title in enumerate(
        ["№", "Инвентарный номер", "Наименование", "Кабинет", "Состояние"]
    ):
        hdr[i].text = title
        hdr[i].paragraphs[0].alignment = CENTER
        for p in hdr[i].paragraphs:
            for r in p.runs:
                r.bold = True
        hdr[i].vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    for i, line in enumerate(act.lines, start=1):
        item = session.get(InventoryItem, line.item_id)
        row = table.add_row().cells
        row[0].text = str(i)
        row[1].text = item.inventory_number
        row[2].text = item.name
        row[3].text = cabinets.get(item.cabinet_id, "—")
        row[4].text = line.condition_note or "Исправно"
        row[0].paragraphs[0].alignment = CENTER

    doc.add_paragraph()
    total = doc.add_paragraph()
    total.alignment = JUSTIFY
    total.add_run("Итого передано единиц: ").bold = True
    total.add_run(f"{len(act.lines)}.")

    note = doc.add_paragraph(
        "Имущество осмотрено, находится в состоянии, указанном в графе "
        "«Состояние». Претензий стороны друг к другу не имеют."
    )
    note.alignment = JUSTIFY

    doc.add_paragraph()
    signs = doc.add_table(rows=2, cols=2)
    signs.rows[0].cells[0].text = f"Передал: {from_user}"
    signs.rows[0].cells[1].text = f"Принял: {to_user}"
    signs.rows[1].cells[0].text = "Подпись: ______________"
    signs.rows[1].cells[1].text = "Подпись: ______________"

    status_line = doc.add_paragraph()
    status_line.alignment = RIGHT
    st_run = status_line.add_run(
        "Акт подписан" if act.status == "signed" else "ЧЕРНОВИК"
    )
    if act.status != "signed":
        st_run.font.color.rgb = None
    st_run.italic = True
    st_run.font.size = Pt(10)

    doc.save(path)
