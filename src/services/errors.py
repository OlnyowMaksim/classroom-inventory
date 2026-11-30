"""Доменные исключения бизнес-логики."""

from __future__ import annotations


class InventoryError(Exception):
    """Базовый класс ошибок предметной области."""


class DuplicateInventoryNumberError(InventoryError):
    """Инвентарный номер уже занят другой единицей имущества."""


class ItemNotFoundError(InventoryError):
    """Единица имущества по коду или идентификатору не найдена."""


class AlreadyScannedError(InventoryError):
    """Единица имущества уже отсканирована в текущей инвентаризации."""


class ItemNotInCabinetError(InventoryError):
    """Единица имущества не относится к инвентаризуемому кабинету."""


class StocktakeNotActiveError(InventoryError):
    """Инвентаризация завершена и не принимает сканирование."""


class SameCabinetError(InventoryError):
    """Перемещение в тот же самый кабинет недопустимо."""


class WrongItemLocationError(InventoryError):
    """Единица имущества находится не в том кабинете, откуда её передают."""


class EmptyActError(InventoryError):
    """Нельзя подписать акт без позиций."""


class ActAlreadySignedError(InventoryError):
    """Акт уже подписан и не может быть изменён."""


class ActiveRepairError(InventoryError):
    """По единице имущества уже есть незавершённый ремонт."""


class NegativePriceError(InventoryError):
    """Цена единицы имущества или стоимость ремонта не может быть отрицательной."""


class CabinetExistsError(InventoryError):
    """Кабинет с таким номером уже существует."""
