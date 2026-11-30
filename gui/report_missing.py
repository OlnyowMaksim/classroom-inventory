"""PDF-отчёт о недостающем имуществе по итогам инвентаризации."""

from __future__ import annotations

from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from .pdf_fonts import ensure_fonts
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def build_missing_report_pdf(report, path: str) -> None:
    """Строит PDF-отчёт о недостачах для объекта MissingReport."""
    ensure_fonts()
    doc = SimpleDocTemplate(
        path,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Отчёт о недостающем имуществе №{report.stocktake_id}",
    )
    h1 = ParagraphStyle(
        "H1", fontName="Doc-Bold", fontSize=15, spaceAfter=6
    )
    normal = ParagraphStyle("N", fontName="Doc", fontSize=10, leading=14)
    bold = ParagraphStyle("B", fontName="Doc-Bold", fontSize=10)

    story = [
        Paragraph("ОТЧЁТ О НЕДОСТАЮЩЕМ ИМУЩЕСТВЕ", h1),
        Paragraph(
            f"Инвентаризация №{report.stocktake_id} — кабинет "
            f"{report.cabinet_number}. Сформирован "
            f"{datetime.now().strftime('%d.%m.%Y %H:%M')}.",
            normal,
        ),
        Spacer(1, 8 * mm),
    ]

    summary = Table(
        [
            ["Проверено единиц", "Найдено", "Недостаёт", "Сумма недостачи"],
            [
                str(report.checked),
                str(report.found),
                str(len(report.missing)),
                f"{report.missing_total_price:,.2f} ₽".replace(",", " "),
            ],
        ],
        colWidths=[42 * mm] * 4,
    )
    summary.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563eb")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                # Doc-Bold (DejaVu/Arial), а не Helvetica-Bold: у встроенной
                # Helvetica нет кириллицы и знака ₽ — печатались квадратики
                ("FONTNAME", (0, 0), (-1, 0), "Doc-Bold"),
                ("FONTNAME", (0, 1), (-1, 1), "Doc-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                 [colors.white, colors.HexColor("#f1f5f9")]),
            ]
        )
    )
    story += [summary, Spacer(1, 8 * mm)]

    if report.missing:
        rows = [[
            Paragraph("<b>Инв. №</b>", normal),
            Paragraph("<b>Наименование</b>", normal),
            Paragraph("<b>Категория</b>", normal),
            Paragraph("<b>Цена, ₽</b>", normal),
        ]]
        for item in report.missing:
            rows.append(
                [
                    Paragraph(item.inventory_number, normal),
                    Paragraph(item.name, normal),
                    Paragraph(item.category, normal),
                    Paragraph(f"{item.price:,.2f}".replace(",", " "), normal),
                ]
            )
        rows.append(
            [
                Paragraph("", normal),
                Paragraph("<b>Итого</b>", normal),
                Paragraph("", normal),
                Paragraph(
                    f"<b>{report.missing_total_price:,.2f}</b>".replace(
                        ",", " "
                    ),
                    normal,
                ),
            ]
        )
        table = Table(rows, colWidths=[30 * mm, 78 * mm, 30 * mm, 34 * mm],
                      repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0),
                     colors.HexColor("#f1f5f9")),
                    ("GRID", (0, 0), (-1, -1), 0.5,
                     colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ALIGN", (3, 0), (3, -1), "RIGHT"),
                ]
            )
        )
        story.append(table)
    else:
        story.append(
            Paragraph(
                "Недостающее имущество не выявлено: все единицы кабинета "
                "подтверждены сканированием.",
                bold,
            )
        )

    story.append(Spacer(1, 14 * mm))
    sign = Table(
        [
            [
                Paragraph("Ответственный за инвентаризацию", normal),
                Paragraph("____________________", normal),
                Paragraph("Дата: ____________", normal),
            ]
        ],
        colWidths=[70 * mm, 55 * mm, 45 * mm],
    )
    story.append(sign)
    doc.build(story)
