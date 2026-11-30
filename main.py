#!/usr/bin/env python3
"""Точка входа desktop-приложения «Учёт инвентаря кабинета информатики».

Запуск:  python main.py [путь_к_базе.db]
Если файл базы не существует, создаётся новая база с демо-данными.
"""

import sys


def main() -> int:
    try:
        from gui.app import run
    except ImportError as exc:
        print("Не удалось импортировать GUI:", exc)
        print("Установите зависимости: pip install -r requirements-gui.txt")
        return 1
    db_file = sys.argv[1] if len(sys.argv) > 1 else None
    run(db_file=db_file)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
