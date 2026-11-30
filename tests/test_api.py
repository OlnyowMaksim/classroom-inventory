"""Интеграционные тесты REST API (Flask test client)."""

from __future__ import annotations

import pytest

from src.api import create_app


@pytest.fixture()
def client():
    app = create_app("sqlite:///:memory:")
    return app.test_client()


class TestApi:
    def test_health(self, client):
        """Эндпоинт доступности отвечает ok."""
        resp = client.get("/api/health")
        assert resp.status_code == 200
        assert resp.get_json()["status"] == "ok"

    def test_create_item_returns_201(self, client):
        """Создание единицы имущества через API."""
        resp = client.post(
            "/api/items",
            json={"inventory_number": "305-0001", "name": "Системный блок"},
        )
        assert resp.status_code == 201
        assert "id" in resp.get_json()

    def test_duplicate_item_returns_400(self, client):
        """Повторное создание того же инвентарного номера — ошибка 400."""
        payload = {"inventory_number": "305-0002", "name": "Монитор"}
        client.post("/api/items", json=payload)
        resp = client.post("/api/items", json=payload)
        assert resp.status_code == 400
        assert "error" in resp.get_json()

    def test_scan_unknown_stocktake_returns_404(self, client):
        """Сканирование в несуществующей инвентаризации — 404."""
        resp = client.post("/api/stocktakes/999/scan", json={"code": "INV:X:1"})
        assert resp.status_code == 404

    def test_missing_report_unknown_stocktake_returns_404(self, client):
        """Отчёт по несуществующей инвентаризации — 404."""
        resp = client.get("/api/stocktakes/999/missing-report")
        assert resp.status_code == 404
