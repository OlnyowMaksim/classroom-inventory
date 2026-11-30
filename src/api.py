"""REST API модуля учёта инвентаря (Flask).

Контроллеры тонкие: валидация входа и вызов сервисов
бизнес-логики из пакета ``src.services``.
"""

from __future__ import annotations

from flask import Flask, jsonify, request

from .database import Base, make_engine, make_session
from .models import InventoryItem, Stocktake
from .services import acts as acts_service
from .services import items as items_service
from .services import movements as movements_service
from .services import repairs as repairs_service
from .services import stocktake as stocktake_service
from .services.errors import InventoryError


def create_app(db_url: str = "sqlite:///:memory:") -> Flask:
    """Создаёт приложение Flask и инициализирует схему БД."""
    app = Flask(__name__)
    engine = make_engine(db_url)
    Base.metadata.create_all(engine)

    def session():
        return make_session(engine)

    def err(message: str, status: int):
        return jsonify({"error": message}), status

    def get_stocktake_or_404(db, st_id: int):
        st = db.get(Stocktake, st_id)
        if st is None:
            return None, err("Инвентаризация не найдена", 404)
        return st, None

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "version": "0.1.0"})

    @app.get("/api/items")
    def list_items():
        cabinet_id = request.args.get("cabinet_id", type=int)
        if cabinet_id is None:
            return err("Не указан параметр cabinet_id", 400)
        with session() as db:
            items = items_service.items_in_cabinet(db, cabinet_id)
            return jsonify(
                [
                    {
                        "id": i.id,
                        "inventory_number": i.inventory_number,
                        "name": i.name,
                        "status": i.status,
                    }
                    for i in items
                ]
            )

    @app.post("/api/items")
    def create_item():
        payload = request.get_json(force=True)
        with session() as db:
            item = items_service.register_item(
                db,
                inventory_number=payload["inventory_number"],
                name=payload["name"],
                category=payload.get("category", "ПК"),
                serial_number=payload.get("serial_number", ""),
                price=payload.get("price", 0.0),
                cabinet_id=payload.get("cabinet_id"),
            )
            db.commit()
            return jsonify({"id": item.id}), 201

    @app.post("/api/items/<int:item_id>/barcode")
    def assign_barcode(item_id: int):
        payload = request.get_json(force=True)
        with session() as db:
            item = db.get(InventoryItem, item_id)
            if item is None:
                return err("Единица имущества не найдена", 404)
            barcode = items_service.assign_barcode(
                db, item, payload.get("code_type", "qr")
            )
            db.commit()
            return jsonify({"code": barcode.code, "type": barcode.code_type}), 201

    @app.post("/api/stocktakes")
    def start_stocktake():
        payload = request.get_json(force=True)
        with session() as db:
            st = stocktake_service.start_stocktake(
                db, payload["cabinet_id"], payload.get("performed_by", "")
            )
            db.commit()
            return jsonify({"id": st.id}), 201

    @app.post("/api/stocktakes/<int:st_id>/scan")
    def scan(st_id: int):
        payload = request.get_json(force=True)
        with session() as db:
            st, error = get_stocktake_or_404(db, st_id)
            if error:
                return error
            line = stocktake_service.scan_code(db, st, payload["code"])
            db.commit()
            return jsonify({"item_id": line.item_id, "found": True}), 201

    @app.post("/api/stocktakes/<int:st_id>/finish")
    def finish(st_id: int):
        with session() as db:
            st, error = get_stocktake_or_404(db, st_id)
            if error:
                return error
            stocktake_service.finish_stocktake(db, st)
            db.commit()
            return jsonify({"status": st.status})

    @app.get("/api/stocktakes/<int:st_id>/missing-report")
    def report(st_id: int):
        with session() as db:
            st, error = get_stocktake_or_404(db, st_id)
            if error:
                return error
            rep = stocktake_service.missing_report(db, st)
            return jsonify(
                {
                    "checked": rep.checked,
                    "found": rep.found,
                    "missing": [
                        {
                            "inventory_number": i.inventory_number,
                            "name": i.name,
                            "price": i.price,
                        }
                        for i in rep.missing
                    ],
                    "missing_total_price": rep.missing_total_price,
                }
            )

    @app.post("/api/movements")
    def move_item():
        payload = request.get_json(force=True)
        with session() as db:
            mv = movements_service.register_movement(
                db,
                item_id=payload["item_id"],
                from_cabinet_id=payload["from_cabinet_id"],
                to_cabinet_id=payload["to_cabinet_id"],
                reason=payload.get("reason", ""),
            )
            db.commit()
            return jsonify({"id": mv.id}), 201

    @app.post("/api/repairs")
    def new_repair():
        payload = request.get_json(force=True)
        with session() as db:
            rep = repairs_service.send_to_repair(
                db, payload["item_id"], payload["defect"]
            )
            db.commit()
            return jsonify({"id": rep.id}), 201

    @app.post("/api/acts")
    def new_act():
        payload = request.get_json(force=True)
        with session() as db:
            act = acts_service.create_act(db, payload["act_number"])
            db.commit()
            return jsonify({"id": act.id}), 201

    @app.errorhandler(InventoryError)
    def handle_domain_error(exc: InventoryError):
        return err(str(exc), 400)

    return app


if __name__ == "__main__":
    create_app("sqlite:///inventory.db").run(debug=True)
