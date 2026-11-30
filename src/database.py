"""Настройка подключения к базе данных (SQLAlchemy 2.0)."""

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    """Базовый класс всех ORM-моделей проекта."""


def make_engine(url: str = "sqlite:///inventory.db"):
    """Создаёт движок SQLAlchemy по строке подключения."""
    return create_engine(url, echo=False, future=True)


def make_session(engine) -> Session:
    """Создаёт фабрику сессий и возвращает готовую сессию."""
    factory = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    return factory()
