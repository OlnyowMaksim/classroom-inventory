"""Главное окно desktop-приложения «Учёт инвентаря кабинета информатики»."""

from __future__ import annotations

import os
import sqlite3
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from src.database import Base, make_engine, make_session
from . import seed
from .views import acts_view, history_view, items_view, stocktake_view

APP_TITLE = "Учёт инвентаря кабинета информатики — v0.1.0"
DB_NAME = "inventory.db"
APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def db_path() -> str:
    """Путь к БД рядом с программой (портативный режим)."""
    return os.path.join(APP_DIR, DB_NAME)


def _families() -> dict[str, str]:
    """Семейства шрифтов Tk в нижнем регистре -> оригинальное имя."""
    try:
        from tkinter import font as tkfont

        return {f.lower(): f for f in tkfont.families()}
    except Exception:  # noqa: BLE001 - до создания root список недоступен
        return {}


def _pick_font() -> str:
    """Возвращает первый доступный в системе UI-шрифт с кириллицей."""
    families = _families()
    for candidate in (
        "segoe ui", "ubuntu", "noto sans", "dejavu sans",
    ):
        if candidate in families:
            return families[candidate]
    return "DejaVu Sans"


def _pick_mono() -> str:
    """Возвращает доступный моноширинный шрифт с кириллицей."""
    families = _families()
    for candidate in ("consolas", "ubuntu mono", "dejavu sans mono"):
        if candidate in families:
            return families[candidate]
    return "DejaVu Sans Mono"


def _build_style_dict() -> dict:
    family = _pick_font()
    mono = _pick_mono()
    return {
        "bg": "#f5f6fa",
        "card": "#ffffff",
        "accent": "#2563eb",
        "accent_dark": "#1e40af",
        "ok": "#16a34a",
        "warn": "#d97706",
        "bad": "#dc2626",
        "muted": "#6b7280",
        "border": "#e5e7eb",
        "font": (family, 10),
        "font_bold": (family, 10, "bold"),
        "font_title": (family, 11, "bold"),
        "font_xl_bold": (family, 15, "bold"),
        "font_name_bold": (family, 12, "bold"),
        "font_stat": (family, 18, "bold"),
        "font_small": (family, 9),
        "font_mono": (mono, 9),
        "font_mono_lg": (mono, 12),
    }


STYLE = _build_style_dict()


def _refresh_style_fonts() -> None:
    """Пересобирает шрифты STYLE после создания root-окна.

    tkfont.families() работает только при живом Tk: на этапе импорта
    список пуст, и все шрифты уходили в fallback без кириллицы.
    """
    fresh = _build_style_dict()
    STYLE.update(fresh)


class App(tk.Tk):
    """Корневое окно с боковой навигацией и страницами-вкладками."""

    def __init__(self, db_file: str | None = None):
        super().__init__()
        self.withdraw()
        self.title(APP_TITLE)
        self.geometry("1180x740")
        self.minsize(1024, 640)

        path = db_file or db_path()
        fresh = not os.path.exists(path)
        self.engine = make_engine(f"sqlite:///{path}")
        Base.metadata.create_all(self.engine)
        self.session = make_session(self.engine)
        if fresh:
            seed.populate(self.session)

        _refresh_style_fonts()
        self._setup_style()
        self._build()

        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(60, self.deiconify)

    # ── оформление ────────────────────────────────────────────────────
    @property
    def style_opts(self) -> dict:
        """Палитра и шрифты, общие для всех страниц."""
        return STYLE

    def _setup_style(self):
        self.configure(bg=STYLE["bg"])
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(".", background=STYLE["bg"], font=STYLE["font"])
        style.configure("Card.TFrame", background=STYLE["card"])
        style.configure("Sidebar.TFrame", background="#111827")
        style.configure(
            "Nav.TButton",
            background="#111827",
            foreground="#d1d5db",
            font=STYLE["font"],
            anchor="w",
            padding=(16, 10),
            borderwidth=0,
        )
        style.map(
            "Nav.TButton",
            background=[("active", "#1f2937"), ("selected", STYLE["accent"])],
            foreground=[("active", "#ffffff"), ("selected", "#ffffff")],
        )
        style.configure("TLabel", background=STYLE["bg"])
        style.configure(
            "Card.TLabel", background=STYLE["card"], font=STYLE["font"]
        )
        style.configure(
            "Title.TLabel",
            background=STYLE["card"],
            font=STYLE["font_xl_bold"],
        )
        style.configure(
            "Stat.TLabel",
            background=STYLE["card"],
            font=STYLE["font_stat"],
        )
        style.configure("Muted.TLabel", background=STYLE["card"],
                        foreground=STYLE["muted"])
        style.configure("Treeview", rowheight=26, font=STYLE["font"])
        style.configure("Treeview.Heading", font=STYLE["font_bold"])
        style.configure("TButton", padding=(10, 5))

    # ── каркас ────────────────────────────────────────────────────────
    def _build(self):
        self.sidebar = ttk.Frame(self, style="Sidebar.TFrame", width=210)
        self.sidebar.pack(side=tk.LEFT, fill=tk.Y)
        self.sidebar.pack_propagate(False)

        brand = tk.Label(
            self.sidebar,
            text="Учёт инвентаря\nкабинета информатики",
            bg="#111827",
            fg="#ffffff",
            font=STYLE["font_title"],
            justify=tk.LEFT,
            padx=16,
            pady=18,
        )
        brand.pack(fill=tk.X)
        ttk.Separator(self.sidebar).pack(fill=tk.X)

        self.pages = {}
        self.nav_buttons = {}
        for key, title in self._nav_items():
            btn = ttk.Button(
                self.sidebar,
                text=title,
                style="Nav.TButton",
                cursor="hand2",
                command=lambda k=key: self.show_page(k),
            )
            btn.pack(fill=tk.X, pady=1)
            self.nav_buttons[key] = btn

        # нижний блок сайдбара: текущий пользователь
        self.user_var = tk.StringVar(value="")
        box = tk.Label(
            self.sidebar,
            textvariable=self.user_var,
            bg="#111827",
            fg="#9ca3af",
            font=STYLE["font_small"],
            anchor="w",
            padx=16,
        )
        box.pack(side=tk.BOTTOM, fill=tk.X, pady=10)
        self.refresh_user_label()

        self.content = tk.Frame(self, bg=STYLE["bg"])
        self.content.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=16, pady=14)

        for key, factory in self._page_factories():
            page = factory(self.content, self)
            page.pack_forget()
            self.pages[key] = page
        self.show_page("items")

    def _nav_items(self):
        return [
            ("items", "  Имущество"),
            ("stocktake", "  Инвентаризация"),
            ("history", "  История"),
            ("acts", "  Акты"),
        ]

    def _page_factories(self):
        return [
            ("items", lambda p, a: items_view.ItemsPage(p, a)),
            ("stocktake", lambda p, a: stocktake_view.StocktakePage(p, a)),
            ("history", lambda p, a: history_view.HistoryPage(p, a)),
            ("acts", lambda p, a: acts_view.ActsPage(p, a)),
        ]

    def show_page(self, key):
        for k, page in self.pages.items():
            page.pack_forget()
            self.nav_buttons[k].state(["!selected"])
        page = self.pages[key]
        page.pack(fill=tk.BOTH, expand=True)
        self.nav_buttons[key].state(["selected"])
        if hasattr(page, "on_show"):
            page.on_show()

    # ── сессия и БД ───────────────────────────────────────────────────
    def new_session(self):
        """Свежая сессия БД для операций представления."""
        return make_session(self.engine)

    def refresh_user_label(self):
        """Обновляет подпись текущего пользователя в сайдбаре."""
        self.user_var.set("Пользователь: Администратор")

    def db_reset(self):
        """Полный сброс базы к демо-данным (меню «Сервис»)."""
        if not messagebox.askyesno(
            "Сброс базы",
            "Удалить все данные и вернуть демонстрационный набор?",
            parent=self,
        ):
            return
        self.session.close()
        conn = sqlite3.connect(db_path())
        conn.executescript(
            "PRAGMA foreign_keys=OFF;"
            "DROP TABLE IF EXISTS stocktake_lines; DROP TABLE IF EXISTS stocktakes;"
            "DROP TABLE IF EXISTS act_lines; DROP TABLE IF EXISTS transfer_acts;"
            "DROP TABLE IF EXISTS repairs; DROP TABLE IF EXISTS movements;"
            "DROP TABLE IF EXISTS barcodes; DROP TABLE IF EXISTS inventory_items;"
            "DROP TABLE IF EXISTS cabinets; DROP TABLE IF EXISTS users;"
        )
        conn.commit()
        conn.close()
        Base.metadata.create_all(self.engine)
        self.session = make_session(self.engine)
        seed.populate(self.session)
        self.refresh_user_label()
        for page in self.pages.values():
            if hasattr(page, "on_show"):
                page.on_show()
        messagebox.showinfo("Готово", "База сброшена к демо-данным.", parent=self)

    def on_close(self):
        self.session.close()
        self.engine.dispose()
        self.destroy()


def run(db_file: str | None = None):
    """Точка входа desktop-приложения."""
    app = App(db_file=db_file)
    app.mainloop()


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else None)
