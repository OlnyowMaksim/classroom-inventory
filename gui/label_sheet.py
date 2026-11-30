"""Печать этикеток с QR-кодом и штрихкодом EAN-13 на листе A4 (PDF)."""

from __future__ import annotations

import io

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from .pdf_fonts import ensure_fonts

from src.models import Barcode, InventoryItem
from .widgets import ean13_pil, qr_pil

LABEL_W = 70 * mm  # ширина этикетки
LABEL_H = 37 * mm  # высота этикетки
GAP_X = 4 * mm
GAP_Y = 4 * mm
MARGIN = 10 * mm


def build_labels_pdf(
    items_list: list[InventoryItem], session, path: str
) -> int:
    """Формирует PDF со этикетками (QR + EAN-13) для переданных объектов.

    Возвращает количество размещённых этикеток.
    """
    ensure_fonts()
    c = canvas.Canvas(path, pagesize=A4)
    page_w, page_h = A4
    cols = int((page_w - 2 * MARGIN + GAP_X) // (LABEL_W + GAP_X))
    rows = int((page_h - 2 * MARGIN + GAP_Y) // (LABEL_H + GAP_Y))
    placed = 0

    codes: dict[int, dict[str, str]] = {}
    for item in items_list:
        pair = {"qr": "", "ean13": ""}
        for bc in session.query(Barcode).filter_by(item_id=item.id).all():
            pair[bc.code_type] = bc.code
        codes[item.id] = pair

    def draw_label(item, x, y):
        pair = codes[item.id]
        c.setFont("Doc-Bold", 8)
        c.drawString(x, y + LABEL_H - 10, item.name[:38])
        c.setFont("Doc", 7)
        c.drawString(x, y + LABEL_H - 19, f"инв. № {item.inventory_number}")
        # QR-код слева
        if pair["qr"]:
            img = qr_pil(pair["qr"], box_size=4, border=1)
            size = 20 * mm
            c.drawImage(
                ImageReader(io.BytesIO(_png_bytes(img))),
                x + 2 * mm, y + 2 * mm, size, size, preserveAspectRatio=True,
            )
        # EAN-13 справа
        if pair["ean13"]:
            bar = ean13_pil(pair["ean13"])
            c.drawImage(
                ImageReader(io.BytesIO(_png_bytes(bar))),
                x + 26 * mm, y + 3 * mm, 40 * mm, 14 * mm,
                preserveAspectRatio=True,
            )
        c.setFont("Doc", 6)
        c.drawString(x + 26 * mm, y + LABEL_H - 26, pair["ean13"] or "")

    for item in items_list:
        if placed and placed % (cols * rows) == 0 and placed > 0:
            c.showPage()
        idx = placed % (cols * rows)
        row, col = divmod(idx, cols)
        x = MARGIN + col * (LABEL_W + GAP_X)
        y = page_h - MARGIN - (row + 1) * LABEL_H - row * GAP_Y
        draw_label(item, x, y)
        placed += 1

    c.save()
    return placed


def _png_bytes(pil_image) -> bytes:
    """Кодирует PIL-изображение в PNG-байты."""
    buf = io.BytesIO()
    pil_image.save(buf, format="PNG")
    return buf.getvalue()
