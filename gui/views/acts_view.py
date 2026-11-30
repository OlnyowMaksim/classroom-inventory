"""Вкладка «Акты приёма-передачи»: черновики, позиции, подпись, экспорт."""

from __future__ import annotations

from datetime import date as date_cls

import tkinter as tk
from tkinter import ttk

from src.models import Cabinet, InventoryItem, TransferAct, User
from src.services import acts
from src.services.errors import InventoryError
from .. import widgets as w


class ActsPage(tk.Frame):
    """Список актов слева, позиции выбранного акта справа."""

    def __init__(self, master, app):
        super().__init__(master, bg=app.style_opts["bg"])
        self.app = app
        self.act_id = None
        self._build()
        self.refresh()

    def _build(self):
        head = ttk.Frame(self)
        head.pack(fill=tk.X)
        ttk.Label(
            head, text="Акты приёма-передачи", font=self.app.style_opts["font_xl_bold"],
            background=self.app.style_opts["bg"],
        ).pack(side=tk.LEFT)
        ttk.Button(head, text="+ Новый акт", command=self.create_act).pack(
            side=tk.RIGHT
        )

        body = ttk.Frame(self)
        body.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
        body.columnconfigure(0, weight=2)
        body.columnconfigure(1, weight=3)
        body.rowconfigure(0, weight=1)

        left = tk.Frame(body, bg=self.app.style_opts["card"], padx=14, pady=12)
        left.grid(row=0, column=0, sticky="nsew")
        tk.Label(left, text="Акты", bg=self.app.style_opts["card"],
                 font=self.app.style_opts["font_title"]).pack(anchor="w")
        self.acts_table = w.Table(
            left,
            columns=("number", "date", "from", "to", "status", "lines"),
            headers=["№ акта", "Дата", "Передал", "Принял",
                     "Статус", "Позиций"],
            widths=[90, 80, 140, 140, 90, 70],
            on_double=self.select_act,
        )
        self.acts_table.pack(fill=tk.BOTH, expand=True, pady=(8, 0))
        self.acts_table.on_select(lambda: self.select_act())

        right = tk.Frame(body, bg=self.app.style_opts["card"], padx=14, pady=12)
        right.grid(row=0, column=1, sticky="nsew", padx=(12, 0))
        tk.Label(right, text="Позиции акта", bg=self.app.style_opts["card"],
                 font=self.app.style_opts["font_title"]).pack(anchor="w")
        self.lines_table = w.Table(
            right,
            columns=("num", "name", "cab", "note"),
            headers=["Инв. №", "Наименование", "Кабинет", "Состояние"],
            widths=[90, 200, 80, 140],
        )
        self.lines_table.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

        actions = ttk.Frame(right)
        actions.pack(fill=tk.X, pady=(10, 0))
        ttk.Button(actions, text="+ Добавить позицию",
                   command=self.add_line).pack(side=tk.LEFT)
        ttk.Button(actions, text="Подписать",
                   command=self.sign_act).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(actions, text="Экспорт в Word",
                   command=self.export_docx).pack(side=tk.LEFT)

    # ── данные ────────────────────────────────────────────────────────
    def refresh(self):
        session = self.app.new_session()
        try:
            users = {u.id: u.full_name for u in session.query(User).all()}
            rows = []
            for act in (
                session.query(TransferAct).order_by(TransferAct.id.desc()).all()
            ):
                rows.append(
                    (
                        act.act_number,
                        act.act_date.strftime("%d.%m.%Y"),
                        users.get(act.from_user_id, "—"),
                        users.get(act.to_user_id, "—"),
                        "подписан" if act.status == "signed" else "черновик",
                        str(len(act.lines)),
                    )
                )
            self.acts_table.set_rows(rows)
            if self.act_id is not None:
                self._load_lines(session, self.act_id)
        finally:
            session.close()

    def select_act(self):
        row = self.acts_table.selected()
        if not row:
            return
        session = self.app.new_session()
        try:
            act = (
                session.query(TransferAct)
                .filter_by(act_number=row[0])
                .one()
            )
            self.act_id = act.id
            self._load_lines(session, act.id)
        finally:
            session.close()

    def _load_lines(self, session, act_id):
        act = session.get(TransferAct, act_id)
        cabinets = {
            c.id: c.number for c in session.query(Cabinet).all()
        }
        rows = []
        for line in act.lines:
            item = session.get(InventoryItem, line.item_id)
            rows.append(
                (
                    item.inventory_number,
                    item.name,
                    cabinets.get(item.cabinet_id, "—"),
                    line.condition_note or "Исправно",
                )
            )
        self.lines_table.set_rows(rows)

    # ── действия ──────────────────────────────────────────────────────
    def create_act(self):
        session = self.app.new_session()
        try:
            users = session.query(User).order_by(User.id).all()
            known = [u.full_name for u in users]
            fields = [
                {"key": "number", "label": "Номер акта*",
                 "value": self._next_number(session)},
                {"key": "from", "label": "Передаёт (ФИО)",
                 "options": known, "editable": True},
                {"key": "to", "label": "Принимает (ФИО)",
                 "options": known, "editable": True},
                {"key": "date", "label": "Дата",
                 "value": date_cls.today().isoformat(), "type": "date"},
            ]
            data = w.ask_form(self, "Новый акт приёма-передачи", fields)
            if not data or not data["number"].strip():
                return
            if not data["from"].strip() or not data["to"].strip():
                w.notify_info(self, "Укажите ФИО передающего и принимающего.")
                return
            act_date = (
                date_cls.fromisoformat(data["date"])
                if data["date"].strip()
                else date_cls.today()
            )
            act = acts.create_act(
                session,
                act_number=data["number"].strip(),
                from_user_id=self._user_id(session, data["from"]),
                to_user_id=self._user_id(session, data["to"]),
            )
            act.act_date = act_date
            session.commit()
            self.act_id = act.id
            self.refresh()
        except (InventoryError, ValueError) as exc:
            session.rollback()
            w.notify_error(self, exc)
        finally:
            session.close()

    @staticmethod
    def _user_id(session, full_name: str) -> int:
        """Ищет сотрудника по ФИО; незнакомое ФИО создаёт нового пользователя."""
        full_name = full_name.strip()
        existing = session.query(User).filter_by(full_name=full_name).first()
        if existing is not None:
            return existing.id
        user = User(full_name=full_name, role="custodian")
        session.add(user)
        session.flush()
        return user.id

    def _next_number(self, session):
        from datetime import date

        year = date.today().year
        count = session.query(TransferAct).count() + 1
        return f"{year}-{count:03d}"

    def add_line(self):
        if self.act_id is None:
            w.notify_info(self, "Выберите акт в списке слева.")
            return
        session = self.app.new_session()
        try:
            act = session.get(TransferAct, self.act_id)
            if act.status == "signed":
                w.notify_info(self, "Акт подписан и не подлежит изменению.")
                return
            free_items = [
                it for it in session.query(InventoryItem).all()
                if it.status != "written_off"
            ]
            if not free_items:
                w.notify_info(self, "Нет имущества для добавления.")
                return
            options = [
                f"{it.inventory_number} — {it.name}" for it in free_items
            ]
            fields = [
                {"key": "item", "label": "Единица", "options": options},
                {"key": "note", "label": "Состояние", "value": "Исправно"},
            ]
            data = w.ask_form(self, f"Позиция акта {act.act_number}", fields)
            if not data:
                return
            idx = options.index(data["item"])
            acts.add_line(
                session, act, free_items[idx].id,
                condition_note=data["note"].strip() or "Исправно",
            )
            session.commit()
            self.refresh()
        except InventoryError as exc:
            session.rollback()
            w.notify_error(self, exc)
        finally:
            session.close()

    def sign_act(self):
        if self.act_id is None:
            w.notify_info(self, "Выберите акт в списке слева.")
            return
        session = self.app.new_session()
        try:
            act = session.get(TransferAct, self.act_id)
            acts.sign_act(session, act)
            session.commit()
            self.refresh()
            w.notify_info(self, f"Акт {act.act_number} подписан.")
        except InventoryError as exc:
            session.rollback()
            w.notify_error(self, exc)
        finally:
            session.close()

    def export_docx(self):
        """Экспорт выбранного акта в документ Word (.docx)."""
        if self.act_id is None:
            w.notify_info(self, "Выберите акт в списке слева.")
            return
        session = self.app.new_session()
        try:
            act = session.get(TransferAct, self.act_id)
            if act.status != "signed" and not w.ask_yesno(
                self,
                "Акт ещё не подписан. Экспортировать черновик?",
            ):
                return
            path = w.save_dialog(
                self,
                "Экспорт акта в Word",
                f"акт_{act.act_number}.docx",
                [("Документ Word", "*.docx")],
            )
            if not path:
                return
            from ..act_document import build_act_docx

            build_act_docx(session, act, path)
            w.notify_info(self, f"Акт сохранён: {path}")
        finally:
            session.close()
