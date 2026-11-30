# Модуль учёта инвентаря в кабинете информатики

[![CI](https://github.com/OlnyowMaksim/classroom-inventory/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/OlnyowMaksim/classroom-inventory/actions/workflows/ci.yml)

Учебный проект по специальности 09.02.07 «Информационные системы и программирование» (ОГБПОУ «Костромской политехнический колледж»): модуль учёта имущества кабинета информатики с поддержкой QR- и штрихкодов, историей перемещений и ремонтов, актами приёма-передачи и отчётом о недостающем имуществе.

Текущий исходный снимок соответствует версии **0.2.1** из `CHANGELOG.md`. Репозиторий создан отдельно для выполнения учебного задания; CI в новом репозитории формирует собственную историю проверок. Скриншоты в `docs/screenshots/` перенесены из исходного архива и относятся к прежнему демонстрационному репозиторию.

## Архитектура

```text
src/
├── database.py        # подключение SQLAlchemy (SQLite)
├── models.py          # ORM-модели имущества, кодов, перемещений и актов
├── services/          # бизнес-правила карточек, инвентаризации, ремонтов
└── api.py             # REST API на Flask
gui/                   # настольный интерфейс Tkinter
tests/                 # unit-, интеграционные и GUI smoke-тесты
docs/                  # документация и снимки интерфейса
```

## Быстрый запуск

Для REST API:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python -m src.api
```

API будет доступен по адресу `http://127.0.0.1:5000`.

Для настольного приложения установите GUI-зависимости и запустите `main.py`:

```bash
pip install -r requirements-gui.txt
python main.py
```

Описание экранов — в [docs/README-GUI.md](docs/README-GUI.md).

## Тесты и проверки качества

```bash
pip install -r requirements-dev.txt
pytest --cov=src --cov-report=term-missing
```

Workflow GitHub Actions запускает flake8, black, isort и pytest при изменении `main` или создании pull request в `main`. Для CI задан порог покрытия 80%. Показатели CI со скриншотов в архиве (28 тестов и 86%) относятся к прежнему запуску и не обозначают результат нового workflow.

## Примеры API

```bash
# зарегистрировать единицу имущества
curl -X POST http://127.0.0.1:5000/api/items \
  -H "Content-Type: application/json" \
  -d '{"inventory_number": "305-0001", "name": "Системный блок"}'

# присвоить QR-код
curl -X POST http://127.0.0.1:5000/api/items/1/barcode \
  -H "Content-Type: application/json" -d '{"code_type": "qr"}'

# получить отчёт по инвентаризации №1
curl http://127.0.0.1:5000/api/stocktakes/1/missing-report
```

## Исторические снимки из исходного архива

Эти изображения иллюстрируют прежний учебный репозиторий `KPK-4-1P9/classroom-inventory`; они сохранены как исходные материалы и не являются скриншотами текущего репозитория.

| Успешный запуск CI в исходном репозитории | Kanban-доска в исходном репозитории | Code Review в исходном PR |
| --- | --- | --- |
| ![CI, источник: исходный архив](docs/screenshots/ci_pipeline.png) | ![Kanban, источник: исходный архив](docs/screenshots/kanban_board.png) | ![Review, источник: исходный архив](docs/screenshots/pr_review.png) |

## Стек

- Python 3.11+, Flask 3, SQLAlchemy 2 и SQLite;
- pytest + pytest-cov;
- flake8, black, isort и pre-commit;
- GitHub Actions для CI.

## Версия

Снимок исходников — **v0.2.1**. История изменений находится в [CHANGELOG.md](CHANGELOG.md). Учебный отчёт по заданию сохранён в [docs/Отчет_по_практике_учет_инвентаря.docx](docs/Отчет_по_практике_учет_инвентаря.docx).
