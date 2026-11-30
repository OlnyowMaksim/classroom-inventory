"""Вкладка «Инвентаризация»: сеанс сканирования и отчёт о недостачах."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from src.models import Cabinet, InventoryItem, Stocktake
from src.services import stocktake as st
from src.services.errors import InventoryError
from .. import widgets as w

STATUS_RU = {"active": "идёт", "finished": "завершена"}


class StocktakePage(tk.Frame):
    """Лента сеанса инвентаризации с полем ввода кода и отчётом."""

    def __init__(self, master, app):
        super().__init__(master, bg=app.style_opts["bg"])
        self.app = app
        self.stocktake_id = None
        self._build()
        self.refresh_sessions()

    def on_show(self):
        """При переходе на вкладку фокус сразу в поле сканирования.

        Без этого Ctrl+V после копирования кода из карточки «не работал»:
        вставка шла в неопределённый виджет, пока поле не выбрано кликом.
        """
        self.scan_entry.focus_set()

    # ── построение ────────────────────────────────────────────────────
    def _build(self):
        head = ttk.Frame(self)
        head.pack(fill=tk.X)
        ttk.Label(
            head, text="Инвентаризация", font=self.app.style_opts["font_xl_bold"],
            background=self.app.style_opts["bg"],
        ).pack(side=tk.LEFT)
        ttk.Button(
            head, text="Новая инвентаризация", command=self.start_new
        ).pack(side=tk.RIGHT)

        body = ttk.Frame(self)
        body.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)
        body.rowconfigure(0, weight=1)

        # левая колонка: сканер и найденное
        left = tk.Frame(body, bg=self.app.style_opts["card"], padx=14, pady=12)
        left.grid(row=0, column=0, sticky="nsew")
        tk.Label(
            left, text="Сканирование", bg=self.app.style_opts["card"],
            font=self.app.style_opts["font_title"],
        ).pack(anchor="w")
        hint = tk.Label(
            left,
            text="Поднесите QR/штрихкод сканером к полю ниже — ввод "
                 "обрабатывается автоматически (или введите код вручную "
                 "и нажмите Enter).",
            bg=self.app.style_opts["card"],
            fg=self.app.style_opts["muted"], wraplength=420, justify=tk.LEFT,
        )
        hint.pack(anchor="w", pady=(2, 8))

        scan_row = tk.Frame(left, bg=self.app.style_opts["card"])
        scan_row.pack(fill=tk.X)
        self.scan_var = tk.StringVar()
        self.scan_entry = ttk.Entry(scan_row, textvariable=self.scan_var,
                                    font=self.app.style_opts["font_mono_lg"])
        self.scan_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4)
        self.scan_entry.bind("<Return>", lambda e: self.process_scan())
        ttk.Button(scan_row, text="Вставить",
                   command=self.paste_from_clipboard).pack(
            side=tk.LEFT, padx=(8, 0)
        )
        ttk.Button(scan_row, text="Принять", command=self.process_scan).pack(
            side=tk.LEFT, padx=(8, 0)
        )

        self.status_line = tk.Label(
            left, text="Сеанс не начат", bg=self.app.style_opts["card"],
            fg=self.app.style_opts["muted"],
        )
        self.status_line.pack(anchor="w", pady=(10, 2))

        progress_row = tk.Frame(left, bg=self.app.style_opts["card"])
        progress_row.pack(fill=tk.X)
        self.progress = ttk.Progressbar(progress_row, mode="determinate")
        self.progress.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.progress_label = tk.Label(
            progress_row, text="0 / 0", bg=self.app.style_opts["card"],
            fg=self.app.style_opts["muted"],
        )
        self.progress_label.pack(side=tk.LEFT, padx=(8, 0))

        self.found_table = w.Table(
            left,
            columns=("time", "num", "name"),
            headers=["Время", "Инв. №", "Наименование"],
            widths=[80, 90, 280],
        )
        self.found_table.pack(fill=tk.BOTH, expand=True, pady=(10, 0))

        actions = ttk.Frame(left)
        actions.pack(fill=tk.X, pady=(10, 0))
        ttk.Button(actions, text="Завершить и сформировать отчёт",
                   command=self.finish).pack(side=tk.LEFT)
        ttk.Button(actions, text="Отменить сеанс",
                   command=self.abort).pack(side=tk.LEFT, padx=(8, 0))

        # правая колонка: отчёт о недостачах
        right = tk.Frame(body, bg=self.app.style_opts["card"], padx=14, pady=12)
        right.grid(row=0, column=1, sticky="nsew", padx=(12, 0))
        tk.Label(
            right, text="Отчёт о недостающем имуществе",
            bg=self.app.style_opts["card"],
            font=self.app.style_opts["font_title"],
        ).pack(anchor="w")
        self.report_label = tk.Label(
            right, text="Отчёт появится после завершения инвентаризации.",
            bg=self.app.style_opts["card"],
            fg=self.app.style_opts["muted"], wraplength=260,
            justify=tk.LEFT,
        )
        self.report_label.pack(anchor="w", pady=(4, 8))
        self.missing_table = w.Table(
            right,
            columns=("num", "name", "price"),
            headers=["Инв. №", "Наименование", "Цена, ₽"],
            widths=[90, 160, 80],
        )
        self.missing_table.pack(fill=tk.BOTH, expand=True)
        ttk.Button(right, text="Сохранить отчёт (PDF)",
                   command=self.save_report).pack(anchor="w", pady=(10, 0))

    # ── список сеансов ────────────────────────────────────────────────
    def refresh_sessions(self):
        session = self.app.new_session()
        try:
            active = (
                session.query(Stocktake)
                .filter_by(status="active")
                .order_by(Stocktake.id.desc())
                .first()
            )
            if active is not None:
                self._load_session(active.id)
            else:
                self.stocktake_id = None
                self.status_line.config(
                    text="Сеанс не начат", fg=self.app.style_opts["muted"]
                )
        finally:
            session.close()

    # ── сеанс ─────────────────────────────────────────────────────────
    def start_new(self):
        session = self.app.new_session()
        try:
            if (
                session.query(Stocktake).filter_by(status="active").count() > 0
            ):
                w.notify_info(
                    self,
                    "Сначала завершите или отмените текущую инвентаризацию.",
                )
                return
            cabinets = session.query(Cabinet).order_by(Cabinet.number).all()
            users = session.query(Cabinet).first()
            fields = [
                {
                    "key": "cabinet",
                    "label": "Кабинет",
                    "options": [c.number for c in cabinets],
                },
                {"key": "performed_by", "label": "Проводит"},
            ]
            data = w.ask_form(self, "Новая инвентаризация", fields)
            if not data:
                return
            cabinet = next(
                (c for c in cabinets if c.number == data["cabinet"]), None
            )
            created = st.start_stocktake(
                session,
                cabinet_id=cabinet.id,
                performed_by=data["performed_by"].strip()
                or (users.responsible.full_name if users and users.responsible
                    else ""),
            )
            session.commit()
            self._load_session(created.id)
        except InventoryError as exc:
            session.rollback()
            w.notify_error(self, exc)
        finally:
            session.close()

    def _load_session(self, stocktake_id):
        self.stocktake_id = stocktake_id
        session = self.app.new_session()
        try:
            sk = session.get(Stocktake, stocktake_id)
            cabinet = session.get(Cabinet, sk.cabinet_id)
            self.status_line.config(
                text=(
                    f"Сеанс #{sk.id} — кабинет {cabinet.number}, "
                    f"статус: {STATUS_RU.get(sk.status, sk.status)}"
                ),
                fg=(self.app.style_opts["ok"] if sk.status == "active"
                    else self.app.style_opts["muted"]),
            )
            lines = sorted(sk.lines, key=lambda ln: ln.scanned_at)
            rows = []
            for ln in lines:
                item = session.get(InventoryItem, ln.item_id)
                rows.append(
                    (
                        ln.scanned_at.strftime("%H:%M:%S"),
                        item.inventory_number,
                        item.name,
                    )
                )
            self.found_table.set_rows(rows)
            self._update_progress(session, sk)
        finally:
            session.close()

    def _update_progress(self, session, sk):
        total = (
            session.query(InventoryItem)
            .filter_by(cabinet_id=sk.cabinet_id)
            .count()
        )
        found = len([ln for ln in sk.lines if ln.found])
        self.progress.configure(maximum=max(total, 1), value=found)
        self.progress_label.config(text=f"{found} / {total}")
        return total, found

    # ── сканирование ──────────────────────────────────────────────────
    def paste_from_clipboard(self):
        """Вставляет код из буфера обмена в поле и сразу принимает его."""
        try:
            code = self.clipboard_get()
        except tk.TclError:
            w.notify_info(self, "Буфер обмена пуст.")
            return
        self.scan_var.set(code.strip())
        self.process_scan()

    def process_scan(self):
        if self.stocktake_id is None:
            w.notify_info(self, "Сначала начните сеанс инвентаризации.")
            return
        code = self.scan_var.get().strip()
        if not code:
            return
        session = self.app.new_session()
        try:
            sk = session.get(Stocktake, self.stocktake_id)
            st.scan_code(session, sk, code)
            session.commit()
            self.scan_var.set("")
            self._load_session(self.stocktake_id)
            self.status_line.config(
                fg=self.app.style_opts["ok"], text=self.status_line.cget(
                    "text"
                ) + ""
            )
        except InventoryError as exc:
            session.rollback()
            self.scan_var.set("")
            w.notify_error(self, exc)
            self._load_session(self.stocktake_id)
        finally:
            session.close()

    # ── завершение ────────────────────────────────────────────────────
    def finish(self):
        if self.stocktake_id is None:
            return
        session = self.app.new_session()
        try:
            sk = session.get(Stocktake, self.stocktake_id)
            st.finish_stocktake(session, sk)
            session.commit()
            report = st.missing_report(session, sk)
            self._render_report(report)
            self._load_session(sk.id)
        except InventoryError as exc:
            session.rollback()
            w.notify_error(self, exc)
        finally:
            session.close()

    def abort(self):
        """Отменяет активный сеанс, удаляя его записи."""
        if self.stocktake_id is None:
            return
        if not messagebox.askyesno(
            "Отмена сеанса", "Удалить текущий сеанс инвентаризации?"
        ):
            return
        session = self.app.new_session()
        try:
            sk = session.get(Stocktake, self.stocktake_id)
            if sk.status == "active":
                session.delete(sk)
                session.commit()
            self.stocktake_id = None
            self.found_table.set_rows([])
            self.status_line.config(text="Сеанс не начат")
            self.refresh_sessions()
        finally:
            session.close()

    # ── отчёт ─────────────────────────────────────────────────────────
    def _render_report(self, report):
        parts = [
            f"Инвентаризация #{report.stocktake_id}",
            f"Кабинет: {report.cabinet_number}",
            f"Проверено: {report.checked}",
            f"Найдено: {report.found}",
            f"Недостача: {len(report.missing)} ед. "
            f"на {report.missing_total_price:,.0f} ₽".replace(",", " "),
        ]
        self.report_label.config(
            text="\n".join(parts), fg=self.app.style_opts["bad"]
            if report.missing else self.app.style_opts["ok"]
        )
        rows = [
            (
                item.inventory_number,
                item.name,
                f"{item.price:,.0f}".replace(",", " "),
            )
            for item in report.missing
        ]
        self.missing_table.set_rows(rows)
        self._last_report = report

    def save_report(self):
        report = getattr(self, "_last_report", None)
        if report is None:
            w.notify_info(self, "Сначала завершите инвентаризацию.")
            return
        path = w.save_dialog(
            self,
            "Сохранить отчёт о недостачах",
            f"nedostachi_{report.stocktake_id}.pdf",
            [("PDF-файл", "*.pdf")],
        )
        if not path:
            return
        from ..report_missing import build_missing_report_pdf

        build_missing_report_pdf(report, path)
        w.notify_info(self, f"Отчёт сохранён: {path}")
