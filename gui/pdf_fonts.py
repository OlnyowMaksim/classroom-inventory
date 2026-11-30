"""Регистрация кириллических TTF-шрифтов для reportlab PDF-документов.

Helvetica (встроенный шрифт reportlab) не содержит кириллицу, поэтому
для русских документов регистрируем DejaVu Sans, если он есть в системе.
"""

from __future__ import annotations

import os

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

REGISTERED = False

CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
)

BOLD_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
)


def ensure_fonts() -> None:
    """Регистрирует шрифты DejaVu (или Arial на Windows) один раз.

    После вызова в документах доступны имена шрифтов
    ``Doc`` (обычный) и ``Doc-Bold`` (жирный) с поддержкой кириллицы.
    Если ни один файл не найден, остаются стандартные Helvetica —
    документы с латиницей продолжат работать.
    """
    global REGISTERED
    if REGISTERED:
        return
    for path in CANDIDATES:
        if os.path.exists(path):
            pdfmetrics.registerFont(TTFont("Doc", path))
            break
    else:
        REGISTERED = True
        return
    for path in BOLD_CANDIDATES:
        if os.path.exists(path):
            pdfmetrics.registerFont(TTFont("Doc-Bold", path))
            break
    else:
        pdfmetrics.registerFont(TTFont("Doc-Bold", CANDIDATES[0]))
    REGISTERED = True
