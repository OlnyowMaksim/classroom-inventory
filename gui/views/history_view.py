"""Вкладка «История»: перемещения и ремонты по каждой единице."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from src.models import Cabinet, InventoryItem
from src.services import movements, repairs
from src.services.errors import InventoryError
from .. import widgets as w

STATUSES = {
    "in_use": "в эксплуатации",
    "in_repair": "в ремонте",
    "written_off": "списано",
}


class HistoryPage(tk.Frame):
    """Выбор единицы имущества и две хронологические ленты событий."""

    def __init__(self, master, app):
        super().__init__(master, bg=app.style_opts["bg"])
        self.app = app
        self._build()

    def _build(self):
        head = ttk.Frame(self)
        head.pack(fill=tk.X)
        ttk.Label(
            head, text="История перемещений и ремонтов",
            font=self.app.style_opts["font_xl_bold"],
            background=self.app.style_opts["bg"],
        ).pack(side=tk.LEFT)

        picker = ttk.Frame(self)
        picker.pack(fill=tk.X, pady=(10, 6))
        ttk.Label(picker, text="Единица имущества:").pack(side=tk.LEFT)
        self.item_var = tk.StringVar()
        self.item_box = ttk.Combobox(
            picker, textvariable=self.item_var, state="readonly", width=44
        )
        self.item_box.pack(side=tk.LEFT, padx=(6, 0))
        self.item_box.bind(
            "<<ComboboxSelected>>", lambda e: self.refresh_events()
        )

        body = ttk.Frame(self)
        body.pack(fill=tk.BOTH, expand=True)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        # перемещения
        left = tk.Frame(body, bg=self.app.style_opts["card"], padx=14, pady=12)
        left.grid(row=0, column=0, sticky="nsew")
        tk.Label(left, text="Перемещения", bg=self.app.style_opts["card"],
                 font=self.app.style_opts["font_title"]).pack(anchor="w")
        self.move_table = w.Table(
            left,
            columns=("date", "from", "to", "reason"),
            headers=["Дата", "Из кабинета", "В кабинет", "Причина"],
            widths=[80, 160, 160, 150],
        )
        self.move_table.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

        # ремонты
        right = tk.Frame(body, bg=self.app.style_opts["card"], padx=14, pady=12)
        right.grid(row=0, column=1, sticky="nsew", padx=(12, 0))
        tk.Label(right, text="Ремонты", bg=self.app.style_opts["card"],
                 font=self.app.style_opts["font_title"]).pack(anchor="w")
        self.repair_table = w.Table(
            right,
            columns=("started", "finished", "defect", "result", "cost"),
            headers=["Принят", "Завершён", "Неисправность",
                     "Результат", "Стоимость, ₽"],
            widths=[75, 75, 150, 150, 80],
        )
        self.repair_table.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

        # панель действий по выбранной единице
        actions = ttk.Frame(self)
        actions.pack(fill=tk.X, pady=(10, 0))
        ttk.Label(actions, text="Действия:").pack(side=tk.LEFT)
        ttk.Button(actions, text="Переместить",
                   command=self.move_item).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(actions, text="Отправить в ремонт",
                   command=self.send_repair).pack(side=tk.LEFT)
        ttk.Button(actions, text="Завершить ремонт",
                   command=self.finish_repair).pack(side=tk.LEFT)
        self.item_info = tk.Label(
            actions, text="", background=self.app.style_opts["bg"],
            fg=self.app.style_opts["muted"],
        )
        self.item_info.pack(side=tk.RIGHT)

    # ── данные ────────────────────────────────────────────────────────
    def on_show(self):
        session = self.app.new_session()
        try:
            self._items = []
            for item in (
                session.query(InventoryItem).order_by(InventoryItem.id).all()
            ):
                label = f"{item.inventory_number} — {item.name}"
                self._items.append((label, item.id))
            self.item_box.configure(values=[lbl for lbl, _ in self._items])
            if self._items and not self.item_var.get():
                self.item_var.set(self._items[0][0])
            self.refresh_events()
        finally:
            session.close()

    def _selected_item_id(self):
        current = self.item_var.get()
        for label, item_id in getattr(self, "_items", []):
            if label == current:
                return item_id
        return None

    def refresh_events(self):
        item_id = self._selected_item_id()
        if item_id is None:
            return
        session = self.app.new_session()
        try:
            item = session.get(InventoryItem, item_id)
            moves = movements.movement_history(session, item_id)
            reps = repairs.repair_history(session, item_id)
            cabinets = {
                c.id: f"{c.number} — {c.name}" if c.name else c.number
                for c in session.query(Cabinet).all()
            }
            self.move_table.set_rows(
                [
                    (
                        m.moved_at.strftime("%d.%m.%Y"),
                        cabinets.get(m.from_cabinet_id, "—"),
                        cabinets.get(m.to_cabinet_id, "—"),
                        m.reason,
                    )
                    for m in moves
                ]
            )
            self.repair_table.set_rows(
                [
                    (
                        r.started_at.strftime("%d.%m.%Y"),
                        r.finished_at.strftime("%d.%m.%Y")
                        if r.finished_at
                        else "—",
                        r.defect,
                        r.result or "—",
                        f"{r.cost:,.0f}".replace(",", " "),
                    )
                    for r in reps
                ]
            )
            self.item_info.config(
                text=(
                    f"Текущий кабинет: {item.cabinet.number}, статус: "
                    f"{STATUSES.get(item.status, item.status)}"
                )
            )
        finally:
            session.close()

    # ── действия ──────────────────────────────────────────────────────
    def move_item(self):
        item_id = self._selected_item_id()
        if item_id is None:
            return
        session = self.app.new_session()
        try:
            item = session.get(InventoryItem, item_id)
            cabinets = session.query(Cabinet).order_by(Cabinet.number).all()
            fields = [
                {"key": "item", "label": "Единица",
                 "value": f"{item.inventory_number} — {item.name}",
                 "disabled": True},
                {
                    "key": "from",
                    "label": "Из кабинета",
                    "value": item.cabinet.number if item.cabinet else "—",
                    "disabled": True,
                },
                {"key": "to", "label": "В кабинет",
                 "options": [c.number for c in cabinets
                             if c.id != item.cabinet_id]},
                {"key": "reason", "label": "Причина"},
            ]
            data = w.ask_form(self, "Перемещение имущества", fields)
            if not data:
                return
            target = next(
                (c for c in cabinets if c.number == data["to"]), None
            )
            movements.register_movement(
                session,
                item_id=item.id,
                from_cabinet_id=item.cabinet_id,
                to_cabinet_id=target.id,
                reason=data["reason"],
            )
            session.commit()
            self.refresh_events()
            w.notify_info(self, "Перемещение зарегистрировано.")
        except InventoryError as exc:
            session.rollback()
            w.notify_error(self, exc)
        finally:
            session.close()

    def send_repair(self):
        item_id = self._selected_item_id()
        if item_id is None:
            return
        session = self.app.new_session()
        try:
            item = session.get(InventoryItem, item_id)
            fields = [
                {"key": "item", "label": "Единица",
                 "value": f"{item.inventory_number} — {item.name}",
                 "disabled": True},
                {"key": "defect", "label": "Неисправность*"},
                {"key": "performed_by", "label": "Исполнитель"},
            ]
            data = w.ask_form(self, "Приёмка в ремонт", fields)
            if not data or not data["defect"].strip():
                w.notify_info(self, "Укажите неисправность.")
                return
            repairs.send_to_repair(
                session, item_id=item.id, defect=data["defect"].strip(),
                performed_by=data["performed_by"].strip(),
            )
            session.commit()
            self.refresh_events()
            w.notify_info(self, "Единица передана в ремонт.")
        except InventoryError as exc:
            session.rollback()
            w.notify_error(self, exc)
        finally:
            session.close()

    def finish_repair(self):
        """Завершение активного ремонта выбранной единицы."""
        item_id = self._selected_item_id()
        if item_id is None:
            return
        session = self.app.new_session()
        try:
            active = [
                r for r in repairs.repair_history(session, item_id)
                if r.finished_at is None
            ]
            if not active:
                w.notify_info(self, "По этой единице нет активного ремонта.")
                return
            repair = active[0]
            fields = [
                {"key": "item", "label": "Ремонт",
                 "value": f"#{repair.id}: {repair.defect}", "disabled": True},
                {"key": "result", "label": "Результат",
                 "value": "Ремонт выполнен"},
                {"key": "cost", "label": "Стоимость, ₽", "value": "0"},
            ]
            data = w.ask_form(self, "Завершение ремонта", fields)
            if not data:
                return
            repairs.finish_repair(
                session,
                repair_id=repair.id,
                result=data["result"].strip() or "Ремонт выполнен",
                cost=float(data["cost"] or 0),
            )
            session.commit()
            self.refresh_events()
            w.notify_info(self, "Ремонт завершён, единица в эксплуатации.")
        except (InventoryError, ValueError) as exc:
            session.rollback()
            w.notify_error(self, exc)
        finally:
            session.close()
