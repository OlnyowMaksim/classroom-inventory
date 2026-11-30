"""Вкладка «Имущество»: реестр единиц, QR/EAN-13, печать этикеток."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from src.models import Barcode, Cabinet, InventoryItem
from src.services import items, movements, repairs
from src.services.errors import InventoryError
from .. import widgets as w

CATEGORIES = ["ПК", "Монитор", "Ноутбук", "Проектор", "Принтер",
              "Сеть", "Аудио", "Доска", "Мебель", "Уборка", "Прочее"]
STATUSES = {
    "in_use": "в эксплуатации",
    "in_repair": "в ремонте",
    "written_off": "списано",
}


class ItemsPage(tk.Frame):
    """Список имущества с фильтрами, карточкой объекта и этикетками."""

    def __init__(self, master, app):
        super().__init__(master, bg=app.style_opts["bg"])
        self.app = app
        self._build()
        self.refresh()

    # ── построение ────────────────────────────────────────────────────
    def _build(self):
        head = ttk.Frame(self)
        head.pack(fill=tk.X)
        ttk.Label(
            head, text="Имущество кабинета", style="Title.TLabel",
            background=self.app.style_opts["bg"],
            font=self.app.style_opts["font_xl_bold"],
        ).pack(side=tk.LEFT)
        ttk.Button(
            head, text="+ Зарегистрировать", command=self.add_item
        ).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(
            head, text="Удалить", command=self.delete_item
        ).pack(side=tk.RIGHT)
        ttk.Button(
            head, text="Этикетки", command=self.print_labels
        ).pack(side=tk.RIGHT)
        ttk.Button(
            head, text="+ Кабинет", command=self.add_cabinet
        ).pack(side=tk.RIGHT, padx=(0, 6))

        filters = ttk.Frame(self)
        filters.pack(fill=tk.X, pady=(10, 6))
        ttk.Label(filters, text="Поиск по наименованию:").pack(side=tk.LEFT)
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh())
        ttk.Entry(filters, textvariable=self.search_var, width=32).pack(
            side=tk.LEFT, padx=(4, 14)
        )
        ttk.Label(filters, text="Кабинет:").pack(side=tk.LEFT)
        self.cabinet_var = tk.StringVar(value="Все")
        self.cabinet_box = ttk.Combobox(
            filters, textvariable=self.cabinet_var, state="readonly", width=12
        )
        self.cabinet_box.pack(side=tk.LEFT, padx=(4, 14))
        self.cabinet_box.bind("<<ComboboxSelected>>", lambda e: self.refresh())
        ttk.Label(filters, text="Категория:").pack(side=tk.LEFT)
        self.category_var = tk.StringVar(value="Все")
        ttk.Combobox(
            filters, textvariable=self.category_var, state="readonly",
            width=12, values=["Все"] + CATEGORIES,
        ).pack(side=tk.LEFT, padx=(4, 0))
        self.category_var.trace_add("write", lambda *_: self.refresh())

        body = ttk.Frame(self)
        body.pack(fill=tk.BOTH, expand=True)
        body.columnconfigure(0, weight=3)
        body.rowconfigure(0, weight=1)

        self.table = w.Table(
            body,
            columns=("num", "name", "cat", "cab", "status", "price"),
            headers=["Инв. №", "Наименование", "Категория",
                     "Кабинет", "Статус", "Цена, ₽"],
            widths=[90, 260, 100, 80, 120, 90],
            multiple=True,
            on_double=self.show_card,
        )
        self.table.grid(row=0, column=0, sticky="nsew")
        # карточка следует за выделением: обновляется и одиночным кликом,
        # иначе в карточке оставался прошлый объект и кнопки «Переместить»/
        # «В ремонт» действовали не на выбранную строку
        self.table.on_select(lambda: self.show_card())

        # правая колонка: сводка и коды выбранного объекта
        side = tk.Frame(body, bg=self.app.style_opts["bg"], width=280)
        side.grid(row=0, column=1, sticky="nsew", padx=(12, 0))
        body.columnconfigure(1, weight=1)
        self.side = side
        self._build_side_placeholder(side)

    def _build_side_placeholder(self, parent):
        for child in parent.winfo_children():
            child.destroy()
        card = tk.Frame(parent, bg=self.app.style_opts["card"],
                        padx=14, pady=14)
        card.pack(fill=tk.BOTH, expand=True)
        tk.Label(card, text="Карточка объекта", bg=self.app.style_opts["card"],
                 fg=self.app.style_opts["muted"],
                 font=self.app.style_opts["font"]).pack(anchor="w")

    def category_children_configure(self):
        pass

    # ── данные ────────────────────────────────────────────────────────
    def refresh(self):
        session = self.app.new_session()
        try:
            cabinets = session.query(Cabinet).order_by(Cabinet.number).all()
            self.cabinet_box.configure(
                values=["Все"] + [c.number for c in cabinets]
            )
            query = session.query(InventoryItem).order_by(InventoryItem.id)
            # поиск работает по наименованию товара; сравнение регистров
            # делаем в Python: SQLite LIKE не учитывает регистр только
            # для ASCII, а у нас кириллица
            text = self.search_var.get().strip().lower()
            all_items = query.all()
            if text:
                all_items = [
                    i for i in all_items if text in i.name.lower()
                ]
            if self.cabinet_var.get() != "Все":
                all_items = [
                    i for i in all_items
                    if i.cabinet and i.cabinet.number == self.cabinet_var.get()
                ]
            if self.category_var.get() != "Все":
                all_items = [
                    i for i in all_items if i.category == self.category_var.get()
                ]
            rows = []
            for item in all_items:
                rows.append(
                    (
                        item.inventory_number,
                        item.name,
                        item.category,
                        item.cabinet.number if item.cabinet else "—",
                        STATUSES.get(item.status, item.status),
                        f"{item.price:,.0f}".replace(",", " "),
                    )
                )
            self.table.set_rows(rows)
            # применяем текущую сортировку к новым данным
            if self.table._sort_state:
                col, ascending = next(iter(self.table._sort_state.items()))
                self.table._apply_sort(col, ascending)
        finally:
            session.close()

    # ── действия ──────────────────────────────────────────────────────
    def add_item(self):
        session = self.app.new_session()
        try:
            cabinets = session.query(Cabinet).order_by(Cabinet.number).all()
            if not cabinets:
                w.notify_info(self, "Сначала добавьте кабинет в базу.")
                return
            fields = [
                {"key": "inventory_number", "label": "Инвентарный номер*"},
                {"key": "name", "label": "Наименование*"},
                {"key": "category", "label": "Категория",
                 "options": CATEGORIES},
                {"key": "serial_number", "label": "Серийный номер"},
                {"key": "price", "label": "Цена, ₽", "value": "0",
                 "type": "number"},
                {"key": "purchase_date", "label": "Дата покупки",
                 "type": "date"},
                {"key": "cabinet", "label": "Кабинет",
                 "options": [c.number for c in cabinets]},
            ]
            data = w.ask_form(self, "Регистрация имущества", fields)
            if not data:
                return
            cabinet = next(
                (c for c in cabinets if c.number == data["cabinet"]), None
            )
            price = float(data["price"].replace(",", ".") or 0)
            purchase_date = None
            if data["purchase_date"]:
                from datetime import date as date_cls

                purchase_date = date_cls.fromisoformat(data["purchase_date"])
            item = items.register_item(
                session,
                inventory_number=data["inventory_number"].strip(),
                name=data["name"].strip(),
                category=data["category"],
                serial_number=data["serial_number"].strip(),
                price=price,
                cabinet_id=cabinet.id if cabinet else None,
                purchase_date=purchase_date,
            )
            items.assign_barcode(session, item, "qr")
            items.assign_barcode(session, item, "ean13")
            session.commit()
            self.refresh()
            w.notify_info(
                self,
                f"Зарегистрировано: {item.name}\n"
                f"QR и EAN-13 присвоены автоматически.",
            )
        except (InventoryError, ValueError) as exc:
            session.rollback()
            w.notify_error(self, exc)
        finally:
            session.close()

    def delete_item(self):
        """Удаляет выбранную единицу имущества со всеми связанными записями."""
        row = self.table.selected()
        if not row:
            w.notify_info(self, "Выберите строку в таблице.")
            return
        session = self.app.new_session()
        try:
            item = (
                session.query(InventoryItem)
                .filter_by(inventory_number=row[0])
                .one()
            )
            if not w.ask_yesno(
                self,
                f"Удалить «{item.name}» (инв. № {item.inventory_number})?\n"
                "Вместе с карточкой удалятся коды, история перемещений,\n"
                "ремонты и строки актов и инвентаризаций. Действие необратимо.",
            ):
                return
            items.delete_item(session, item.id)
            session.commit()
            self.refresh()
            self._build_side_placeholder(self.side)
            w.notify_info(self, f"Удалено: {item.name}")
        except InventoryError as exc:
            session.rollback()
            w.notify_error(self, exc)
        finally:
            session.close()

    def add_cabinet(self):
        """Добавляет новый кабинет: номер вводится вручную."""
        session = self.app.new_session()
        try:
            fields = [
                {"key": "number", "label": "Номер кабинета*"},
                {"key": "name", "label": "Название (необязательно)"},
            ]
            data = w.ask_form(self, "Новый кабинет", fields)
            if not data or not data["number"].strip():
                return
            cabinet = items.register_cabinet(
                session,
                number=data["number"],
                name=data["name"],
            )
            session.commit()
            self.refresh()
            w.notify_info(
                self, f"Кабинет {cabinet.number} добавлен в справочник."
            )
        except InventoryError as exc:
            session.rollback()
            w.notify_error(self, exc)
        finally:
            session.close()

    def show_card(self):
        row = self.table.selected()
        if not row:
            return
        inv_number = row[0]
        session = self.app.new_session()
        try:
            item = (
                session.query(InventoryItem)
                .filter_by(inventory_number=inv_number)
                .one()
            )
            # не перестраиваем карточку, если показан тот же объект
            if getattr(self, "_card_item_id", None) == item.id:
                return
            self._render_card(session, item)
        finally:
            session.close()

    def _render_card(self, session, item):
        for child in self.side.winfo_children():
            child.destroy()
        opts = self.app.style_opts
        card = tk.Frame(self.side, bg=opts["card"], padx=14, pady=12)
        card.pack(fill=tk.BOTH, expand=True)

        tk.Label(card, text=item.name, bg=opts["card"], wraplength=240,
                 font=self.app.style_opts["font_name_bold"]).pack(anchor="w")
        tk.Label(card, text=f"Инв. № {item.inventory_number}",
                 bg=opts["card"], fg=opts["muted"]).pack(anchor="w")

        rows = [
            ("Категория", item.category),
            ("Серийный №", item.serial_number or "—"),
            ("Кабинет", item.cabinet.number if item.cabinet else "—"),
            ("Статус", STATUSES.get(item.status, item.status)),
            ("Цена", f"{item.price:,.0f} ₽".replace(",", " ")),
            (
                "Дата покупки",
                item.purchase_date.strftime("%d.%m.%Y")
                if item.purchase_date
                else "—",
            ),
        ]
        grid = tk.Frame(card, bg=opts["card"])
        grid.pack(anchor="w", pady=8)
        for i, (k, v) in enumerate(rows):
            tk.Label(grid, text=k, bg=opts["card"], fg=opts["muted"],
                     anchor="w", width=12).grid(row=i, column=0, sticky="w")
            tk.Label(grid, text=str(v), bg=opts["card"], anchor="w").grid(
                row=i, column=1, sticky="w", padx=(8, 0)
            )

        ttk.Separator(card).pack(fill=tk.X, pady=6)
        tk.Label(card, text="Коды маркировки", bg=opts["card"],
                 font=self.app.style_opts["font_bold"]).pack(anchor="w")
        codes = session.query(Barcode).filter_by(item_id=item.id).all()
        for bc in codes:
            label = "QR-код" if bc.code_type == "qr" else "Штрихкод EAN-13"
            row = tk.Frame(card, bg=opts["card"])
            row.pack(anchor="w", fill=tk.X)
            tk.Label(row, text=label, bg=opts["card"], fg=opts["muted"],
                     width=16, anchor="w").pack(side=tk.LEFT)
            code_lbl = tk.Label(
                row, text=bc.code, bg=opts["card"], fg=opts["accent"],
                cursor="hand2", font=self.app.style_opts["font_mono"],
            )
            code_lbl.pack(side=tk.LEFT)
            copy_btn = ttk.Button(
                row, text="⧉", width=2,
                command=lambda c=bc.code: self.copy_code(c),
            )
            copy_btn.pack(side=tk.LEFT, padx=(6, 0))
            # копирование по клику на сам код и подсказка на кнопке
            code_lbl.bind(
                "<Button-1>", lambda e, c=bc.code: self.copy_code(c)
            )
            w.tooltip(
                code_lbl, "Клик — скопировать код\n"
                          "(вставка: Ctrl+V в поле сканирования)"
            )
            w.tooltip(copy_btn, "Скопировать код")
            # превью QR прямо в карточке
            if bc.code_type == "qr":
                photo = w.qr_pil(bc.code, box_size=3, border=1)
                from PIL import ImageTk

                self._qr_photo = ImageTk.PhotoImage(photo)
                tk.Label(card, image=self._qr_photo, bg=opts["card"]).pack(
                    anchor="w", pady=(4, 0)
                )
        btns = ttk.Frame(card)
        btns.pack(fill=tk.X, pady=(10, 0))
        ttk.Button(btns, text="Переместить",
                   command=lambda: self.move_item(item.id)).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(btns, text="В ремонт",
                   command=lambda: self.repair_item(item.id)).pack(side=tk.LEFT)
        self._card_item_id = item.id

    def copy_code(self, code):
        """Копирует код имущества в буфер обмена."""
        self.clipboard_clear()
        self.clipboard_append(code)
        self.update()
        w.flash_status(self, f"Скопировано: {code}")

    def move_item(self, item_id):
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
            self.refresh()
            self.show_card()
            w.notify_info(self, "Перемещение зарегистрировано.")
        except InventoryError as exc:
            session.rollback()
            w.notify_error(self, exc)
        finally:
            session.close()

    def repair_item(self, item_id):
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
                session,
                item_id=item.id,
                defect=data["defect"].strip(),
                performed_by=data["performed_by"].strip(),
            )
            session.commit()
            self.refresh()
            self.show_card()
            w.notify_info(self, "Единица передана в ремонт.")
        except InventoryError as exc:
            session.rollback()
            w.notify_error(self, exc)
        finally:
            session.close()

    def print_labels(self):
        """Печать этикеток выбранных объектов: PDF с QR и EAN-13."""
        session = self.app.new_session()
        try:
            selected = self.table.tree.selection()
            if not selected:
                w.notify_info(
                    self,
                    "Отметьте строки в таблице (Ctrl+клик), затем «Этикетки».",
                )
                return
            numbers = [
                self.table.tree.item(i, "values")[0] for i in selected
            ]
            objs = (
                session.query(InventoryItem)
                .filter(InventoryItem.inventory_number.in_(numbers))
                .all()
            )
            path = w.save_dialog(
                self,
                "Сохранить этикетки",
                "labels.pdf",
                [("PDF-файл", "*.pdf")],
            )
            if not path:
                return
            from ..label_sheet import build_labels_pdf

            build_labels_pdf(objs, session, path)
            w.notify_info(self, f"Этикетки сохранены: {path}")
        finally:
            session.close()
