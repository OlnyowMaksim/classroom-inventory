"""Общие виджеты и утилиты GUI: таблица, диалоги, календарь, QR/EAN-13."""

from __future__ import annotations

import tkinter as tk
from datetime import date as date_cls
from tkinter import filedialog, messagebox, ttk

import qrcode
from barcode import Code128
from barcode.writer import ImageWriter

try:  # tkcalendar может отсутствовать — тогда поле даты остаётся обычным вводом
    from tkcalendar import DateEntry
    HAS_TKCALENDAR = True
except ImportError:  # pragma: no cover - зависит от окружения
    DateEntry = None
    HAS_TKCALENDAR = False


def run_bg(widget, fn, on_done):
    """Выполняет fn в фоне и вызывает on_done(результат) в главном потоке."""
    import threading

    def worker():
        try:
            result, error = fn(), None
        except Exception as exc:  # noqa: BLE001 - показываем пользователю
            result, error = None, exc
        widget.after(0, lambda: on_done(result, error))

    threading.Thread(target=worker, daemon=True).start()


def tooltip(widget, text, delay=500):
    """Всплывающая подсказка при наведении на виджет."""
    tip = {"win": None, "job": None}

    def schedule(event):
        cancel(None)
        tip["job"] = widget.after(
            delay, lambda: show(event.x_root + 10, event.y_root + 12)
        )

    def cancel(event):
        if tip["job"] is not None:
            widget.after_cancel(tip["job"])
            tip["job"] = None
        if tip["win"] is not None:
            tip["win"].destroy()
            tip["win"] = None

    def show(x, y):
        win = tk.Toplevel(widget)
        win.wm_overrideredirect(True)
        win.wm_geometry(f"+{x}+{y}")
        tk.Label(
            win, text=text, justify=tk.LEFT, bg="#111827", fg="#f9fafb",
            padx=8, pady=4, font=("TkDefaultFont", 9),
        ).pack()
        tip["win"] = win

    widget.bind("<Enter>", schedule)
    widget.bind("<Leave>", cancel)
    widget.bind("<ButtonPress>", cancel)


def flash_status(master, text, timeout=2500):
    """Показывает короткое уведомление внизу окна и убирает его."""
    bar = {"win": None, "job": None}

    def close():
        if bar["job"] is not None:
            master.after_cancel(bar["job"])
            bar["job"] = None
        if bar["win"] is not None:
            try:
                bar["win"].destroy()
            except tk.TclError:  # окно могло быть закрыто пользователем
                pass
            bar["win"] = None

    close()
    win = tk.Toplevel(master)
    win.wm_overrideredirect(True)
    tk.Label(
        win, text=f"  {text}  ", bg="#16a34a", fg="#ffffff",
        padx=10, pady=5, font=("TkDefaultFont", 10, "bold"),
    ).pack()
    win.update_idletasks()
    x = master.winfo_rootx() + (
        master.winfo_width() - win.winfo_reqwidth()
    ) // 2
    y = master.winfo_rooty() + master.winfo_height() - win.winfo_reqheight() - 24
    win.wm_geometry(f"+{x}+{y}")
    bar["win"] = win
    bar["job"] = master.after(timeout, close)


class Table(tk.Frame):
    """Таблица на ttk.Treeview с полосами прокрутки и всплывающим меню."""

    def __init__(self, master, columns, headers, widths=None, on_double=None,
                 multiple=False):
        super().__init__(master)
        self.tree = ttk.Treeview(
            self, columns=columns, show="headings",
            selectmode="extended" if multiple else "browse",
        )
        for i, col in enumerate(columns):
            width = (widths or [120] * len(columns))[i]
            self.tree.heading(
                col, text=headers[i],
                command=lambda c=col: self.sort_by(c),
            )
            self.tree.column(col, width=width, anchor=tk.W, stretch=True)
        ysb = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.tree.yview)
        xsb = ttk.Scrollbar(self, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=ysb.set, xscrollcommand=xsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        ysb.grid(row=0, column=1, sticky="ns")
        xsb.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        if on_double is not None:
            self.tree.bind("<Double-1>", lambda e: on_double())
        # сортировка по любому столбцу: клики чередуют направление
        self._sort_state = {}
        self._menu = None

    def sort_by(self, col):
        """Сортирует строки по столбцу, чередуя направление по клику."""
        ascending = not self._sort_state.get(col, False)
        self._sort_state = {col: ascending}
        self._apply_sort(col, ascending)

    def _apply_sort(self, col, ascending):
        rows = [
            (self.tree.set(child, col), child)
            for child in self.tree.get_children("")
        ]
        rows.sort(key=lambda t: _sort_key(t[0]), reverse=not ascending)
        for _, child in rows:
            self.tree.move(child, "", tk.END)
        self._renumber_if_needed()

    def _renumber_if_needed(self):
        pass

    # -- данные ---------------------------------------------------------
    def set_rows(self, rows, tag_map=None, keep_selection=False):
        """Полностью заменяет содержимое таблицы."""
        selected_values = None
        if keep_selection:
            sel = self.selected()
            selected_values = tuple(sel) if sel else None
        self.tree.delete(*self.tree.get_children())
        for row in rows:
            self.tree.insert("", tk.END, values=row)
        if selected_values is not None:
            for child in self.tree.get_children(""):
                if tuple(self.tree.item(child, "values")) == selected_values:
                    self.tree.selection_set(child)
                    break

    def append(self, row):
        self.tree.insert("", tk.END, values=row)

    def selected(self):
        """Возвращает значения выбранной строки или None."""
        sel = self.tree.selection()
        return self.tree.item(sel[0], "values") if sel else None

    def on_select(self, callback):
        self.tree.bind("<<TreeviewSelect>>", lambda e: callback())


def _sort_key(value):
    """Ключ сортировки: числа с пробелами как числа, даты dd.mm.yyyy, прочее — текст."""
    text = str(value).strip()
    if not text or text == "—":
        return (2, "")
    # числа с пробелами-разделителями разрядов («58 200», «-5»)
    digits = text.replace(" ", "").replace("\u202f", "")
    try:
        return (0, float(digits))
    except ValueError:
        pass
    # даты в формате dd.mm.yyyy
    parts = text.split(".")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        return (1, f"{parts[2]}-{parts[1].zfill(2)}-{parts[0].zfill(2)}")
    return (2, text.lower())


class FormDialog(tk.Toplevel):
    """Модальный диалог с полями формы, описанными списком dicts.

    Типы полей:
      - обычный ввод (по умолчанию);
      - ``options`` — выпадающий список (readonly), если не задан
        ``editable``; при ``editable=True`` можно ввести своё значение
        (например, ФИО, которого нет в справочнике);
      - ``type="date"`` — поле даты с маленьким календарём для выбора
        (tkcalendar); при его отсутствии — обычный ввод ГГГГ-ММ-ДД;
      - ``type="number"`` — числовое поле, можно оставить только
        неотрицательные значения.
    """

    def __init__(self, master, title, fields, submit_text="Сохранить"):
        super().__init__(master)
        self.title(title)
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()
        self.result = None
        self.vars = {}
        self._entries = {}
        frm = ttk.Frame(self, padding=14)
        frm.pack(fill="both", expand=True)
        for i, f in enumerate(fields):
            ttk.Label(frm, text=f["label"]).grid(
                row=i, column=0, sticky="w", pady=4, padx=(0, 10)
            )
            self.vars[f["key"]] = self._make_field(frm, f, i)
        btns = ttk.Frame(frm)
        btns.grid(row=len(fields), column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(btns, text=submit_text, command=self._submit).pack(
            side=tk.LEFT, padx=4
        )
        ttk.Button(btns, text="Отмена", command=self.destroy).pack(side=tk.LEFT)
        self.bind("<Return>", lambda e: self._submit())
        self.bind("<Escape>", lambda e: self.destroy())

    def _make_field(self, frm, f, row):
        """Создаёт поле нужного типа и возвращает переменную значения."""
        ftype = f.get("type")
        if ftype == "date":
            return self._make_date_field(frm, f, row)
        var = tk.StringVar(value=f.get("value", ""))
        if f.get("options") is not None:
            state = "normal" if f.get("editable") else "readonly"
            widget = ttk.Combobox(
                frm, textvariable=var, values=f["options"], state=state, width=32
            )
        else:
            widget = ttk.Entry(frm, textvariable=var, width=35)
            if f.get("disabled"):
                widget.state(["disabled"])
            if ftype == "number":
                widget.configure(validate="key")
                widget.configure(
                    validatecommand=(
                        self.register(self._check_number), "%P", "%W"
                    )
                )
                widget.bind(
                    "<FocusOut>",
                    lambda e, v=var: v.set(v.get().strip()),
                )
        widget.grid(row=row, column=1, sticky="w", pady=4)
        self._entries[f["key"]] = widget
        return var

    def _make_date_field(self, frm, f, row):
        """Поле даты с календарём (tkcalendar) либо простым вводом."""
        initial = f.get("value") or ""
        if HAS_TKCALENDAR:
            kwargs = {
                "width": 32,
                "date_pattern": "y-mm-dd",
                "locale": "ru_RU",
                "firstweekday": "monday",
            }
            parsed = self._parse_iso(initial)
            if parsed is not None:
                kwargs["initial_date"] = parsed
            widget = DateEntry(frm, **kwargs)
            widget.grid(row=row, column=1, sticky="w", pady=4)
            self._entries[f["key"]] = widget
            # DateEntry сам хранит значение; синхронизируем через get()
            return _DateEntryProxy(widget)
        var = tk.StringVar(value=initial)
        widget = ttk.Entry(frm, textvariable=var, width=35)
        widget.grid(row=row, column=1, sticky="w", pady=4)
        self._entries[f["key"]] = widget
        return var

    @staticmethod
    def _parse_iso(text: str):
        try:
            return date_cls.fromisoformat(text.strip())
        except ValueError:
            return None

    @staticmethod
    def _check_number(new_value, widget_path):
        """Пускает только неотрицательные числа с точкой/запятой."""
        if new_value.startswith("-"):
            return False
        normalized = new_value.replace(",", ".")
        if normalized in ("", "."):
            return True
        try:
            float(normalized)
        except ValueError:
            return False
        return True

    def _submit(self):
        self.result = {}
        for key, var in self.vars.items():
            value = var.get()
            if isinstance(value, str):
                value = value.strip()
            self.result[key] = value
        self.destroy()


class _DateEntryProxy:
    """Обёртка DateEntry: даёт единый интерфейс get()/set() со StringVar."""

    def __init__(self, widget):
        self.widget = widget
        self._text = tk.StringVar()

    def get(self):
        return self.widget.get_date().isoformat()

    def set(self, value):
        parsed = FormDialog._parse_iso(str(value))
        if parsed is not None:
            self.widget.set_date(parsed)
        self._text.set(str(value))


def _parse_date_value(text: str):
    try:
        return date_cls.fromisoformat(str(text).strip())
    except (ValueError, TypeError):
        return None


def ask_form(master, title, fields):
    """Открывает FormDialog и возвращает словарь значений или None."""
    dlg = FormDialog(master, title, fields)
    dlg.wait_window()
    return dlg.result


def ask_item_dialog(master, title, fields):
    """Синоним ask_form для читаемости в представлениях."""
    return ask_form(master, title, fields)


def notify_error(master, error):
    """Показывает сообщение об ошибке доменной логики."""
    messagebox.showerror("Операция отклонена", str(error), parent=master)


def notify_info(master, text):
    messagebox.showinfo("Готово", text, parent=master)


def ask_yesno(master, text):
    """Вопрос да/нет; True — «да»."""
    return messagebox.askyesno("Подтверждение", text, parent=master)


def save_dialog(master, title, default, filetypes):
    return filedialog.asksaveasfilename(
        parent=master, title=title, initialfile=default, filetypes=filetypes
    )


# ── генерация этикеток ──────────────────────────────────────────────────
def qr_pil(text, box_size=6, border=2):
    """Возвращает PIL-изображение QR-кода."""
    qr = qrcode.QRCode(border=border, box_size=box_size)
    qr.add_data(text)
    qr.make(fit=True)
    return qr.make_image(fill_color="black", back_color="white").get_image()


def ean13_pil(code, thickness=2):
    """Возвращает PIL-изображение штрихкода EAN-13 с цифрами под полосами."""
    return Code128(code, writer=ImageWriter()).render(
        {"module_width": thickness, "write_text": True, "quiet_zone": 2}
    )
