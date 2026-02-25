from __future__ import annotations

from time import time
from typing import Any

from flask import Flask, jsonify, render_template, request

import db


def build_alert(temp_c: float, moisture_pct: float, thresholds: dict[str, Any]) -> dict[str, Any]:
    reasons: list[str] = []
    if temp_c < thresholds["temp_min"]:
        reasons.append(f"温度过低：{temp_c} < {thresholds['temp_min']}")
    if temp_c > thresholds["temp_max"]:
        reasons.append(f"温度过高：{temp_c} > {thresholds['temp_max']}")
    if moisture_pct < thresholds["moisture_min"]:
        reasons.append(f"土壤湿度过低：{moisture_pct}% < {thresholds['moisture_min']}%")
    if moisture_pct > thresholds["moisture_max"]:
        reasons.append(f"土壤湿度过高：{moisture_pct}% > {thresholds['moisture_max']}%")
    return {"is_alert": len(reasons) > 0, "reasons": reasons}


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        DATABASE=str(db.DEFAULT_DB_PATH),
        DEFAULT_DEVICE_ID="soil-001",
        RETENTION_DAYS=30,
        CLEANUP_INTERVAL_SECONDS=3600,
    )
    if test_config:
        app.config.update(test_config)

    db.init_db(app.config["DATABASE"])
    db.seed_default_data(app.config["DATABASE"], app.config["DEFAULT_DEVICE_ID"])
    app.last_cleanup_ts = 0.0

    def json_error(message: str, status_code: int = 400):
        return jsonify(ok=False, error=message), status_code

    def get_device_id() -> str:
        device_id = request.args.get("device_id", app.config["DEFAULT_DEVICE_ID"]).strip()
        return device_id or app.config["DEFAULT_DEVICE_ID"]

    def maybe_cleanup() -> None:
        now = time()
        if now - app.last_cleanup_ts < app.config["CLEANUP_INTERVAL_SECONDS"]:
            return
        db.cleanup_old_readings(app.config["DATABASE"], app.config["RETENTION_DAYS"])
        app.last_cleanup_ts = now

    @app.route("/")
    def index():
        return render_template("index.html", default_device_id=app.config["DEFAULT_DEVICE_ID"])

    @app.route("/healthz")
    def healthz():
        return jsonify(ok=True)

    @app.route("/api/upload")
    def api_upload():
        device_id = request.args.get("device_id", "").strip()
        temp_value = request.args.get("temp_c")
        moisture_value = request.args.get("moisture_raw")
        sample_ms_value = request.args.get("sample_ms", "5000")

        if not device_id:
            return json_error("missing required query param: device_id", 400)
        if temp_value is None:
            return json_error("missing required query param: temp_c", 400)
        if moisture_value is None:
            return json_error("missing required query param: moisture_raw", 400)

        try:
            temp_c = float(temp_value)
            moisture_raw = int(moisture_value)
            sample_ms = int(sample_ms_value)
        except ValueError:
            return json_error("invalid numeric query params", 400)

        if temp_c < -10 or temp_c > 60:
            return json_error("temp_c out of range (-10~60)", 422)
        if moisture_raw < 0 or moisture_raw > 1023:
            return json_error("moisture_raw out of range (0~1023)", 422)
        if sample_ms < 1000 or sample_ms > 60000:
            return json_error("sample_ms out of range (1000~60000)", 422)

        db.ensure_device(app.config["DATABASE"], device_id, sample_ms)
        stored = db.insert_reading(app.config["DATABASE"], device_id, temp_c, moisture_raw)
        thresholds = db.get_thresholds(app.config["DATABASE"], device_id)
        alert = build_alert(stored["temp_c"], stored["moisture_pct"], thresholds)
        maybe_cleanup()
        return jsonify(ok=True, stored=stored, alert=alert)

    @app.route("/api/latest")
    def api_latest():
        device_id = get_device_id()
        thresholds = db.get_thresholds(app.config["DATABASE"], device_id)
        if thresholds is None:
            return json_error("device thresholds not found", 404)

        latest = db.fetch_latest(app.config["DATABASE"], device_id)
        if latest is None:
            return jsonify(
                ok=True,
                device_id=device_id,
                latest=None,
                thresholds=thresholds,
                alert={"is_alert": False, "reasons": []},
            )

        alert = build_alert(latest["temp_c"], latest["moisture_pct"], thresholds)
        return jsonify(ok=True, device_id=device_id, latest=latest, thresholds=thresholds, alert=alert)

    @app.route("/api/history")
    def api_history():
        device_id = get_device_id()
        limit_value = request.args.get("limit", "100")
        try:
            limit = int(limit_value)
        except ValueError:
            return json_error("limit must be int", 400)

        if limit < 1:
            limit = 1
        if limit > 500:
            limit = 500

        thresholds = db.get_thresholds(app.config["DATABASE"], device_id)
        if thresholds is None:
            return json_error("device thresholds not found", 404)

        items = db.fetch_history(app.config["DATABASE"], device_id, limit=limit)
        for item in items:
            item["alert"] = build_alert(item["temp_c"], item["moisture_pct"], thresholds)
        return jsonify(ok=True, device_id=device_id, limit=limit, items=items)

    @app.route("/api/thresholds", methods=["GET"])
    def api_thresholds_get():
        device_id = get_device_id()
        thresholds = db.get_thresholds(app.config["DATABASE"], device_id)
        if thresholds is None:
            return json_error("device thresholds not found", 404)
        return jsonify(ok=True, device_id=device_id, thresholds=thresholds)

    @app.route("/api/thresholds", methods=["POST"])
    def api_thresholds_post():
        payload = request.get_json(silent=True) or {}
        required = ["device_id", "temp_min", "temp_max", "moisture_min", "moisture_max"]
        for key in required:
            if key not in payload:
                return json_error(f"missing field in json body: {key}", 400)

        device_id = str(payload["device_id"]).strip()
        if not device_id:
            return json_error("device_id must not be empty", 400)

        try:
            temp_min = float(payload["temp_min"])
            temp_max = float(payload["temp_max"])
            moisture_min = float(payload["moisture_min"])
            moisture_max = float(payload["moisture_max"])
        except ValueError:
            return json_error("threshold fields must be numeric", 400)

        if temp_min >= temp_max:
            return json_error("temp_min must be less than temp_max", 422)
        if moisture_min >= moisture_max:
            return json_error("moisture_min must be less than moisture_max", 422)
        if moisture_min < 0 or moisture_max > 100:
            return json_error("moisture range must be within 0~100", 422)

        db.ensure_device(app.config["DATABASE"], device_id, 5000)
        thresholds = db.upsert_thresholds(
            app.config["DATABASE"],
            device_id,
            temp_min=temp_min,
            temp_max=temp_max,
            moisture_min=moisture_min,
            moisture_max=moisture_max,
        )
        return jsonify(ok=True, device_id=device_id, thresholds=thresholds)

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8088, debug=True)
