from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "soil_monitor.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"


def now_ts() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_connection(db_path: str | Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: str | Path = DEFAULT_DB_PATH) -> None:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    with get_connection(db_path) as conn:
        conn.executescript(schema)
        conn.commit()


def seed_default_data(
    db_path: str | Path = DEFAULT_DB_PATH,
    device_id: str = "soil-001",
) -> None:
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO devices (
                device_id, name, location, moisture_raw_wet, moisture_raw_dry, sample_interval_ms, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(device_id) DO NOTHING
            """,
            (device_id, "默认土壤监测点", "教室示例点", 300, 900, 5000, now_ts()),
        )
        conn.execute(
            """
            INSERT INTO thresholds (
                device_id, temp_min, temp_max, moisture_min, moisture_max, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(device_id) DO NOTHING
            """,
            (device_id, 10, 35, 30, 70, now_ts()),
        )
        conn.commit()


def ensure_device(
    db_path: str | Path,
    device_id: str,
    sample_interval_ms: int = 5000,
) -> None:
    ts = now_ts()
    with get_connection(db_path) as conn:
        device = conn.execute(
            "SELECT device_id FROM devices WHERE device_id = ?",
            (device_id,),
        ).fetchone()
        if device is None:
            conn.execute(
                """
                INSERT INTO devices (
                    device_id, name, location, moisture_raw_wet, moisture_raw_dry, sample_interval_ms, created_at, last_seen_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (device_id, f"设备-{device_id}", "未命名位置", 300, 900, sample_interval_ms, ts, ts),
            )
        else:
            conn.execute(
                """
                UPDATE devices
                SET sample_interval_ms = ?, last_seen_at = ?
                WHERE device_id = ?
                """,
                (sample_interval_ms, ts, device_id),
            )
        conn.execute(
            """
            INSERT INTO thresholds (
                device_id, temp_min, temp_max, moisture_min, moisture_max, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(device_id) DO NOTHING
            """,
            (device_id, 10, 35, 30, 70, ts),
        )
        conn.commit()


def get_device(db_path: str | Path, device_id: str) -> dict[str, Any] | None:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM devices WHERE device_id = ?",
            (device_id,),
        ).fetchone()
    return dict(row) if row else None


def get_thresholds(db_path: str | Path, device_id: str) -> dict[str, Any] | None:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM thresholds WHERE device_id = ?",
            (device_id,),
        ).fetchone()
    return dict(row) if row else None


def upsert_thresholds(
    db_path: str | Path,
    device_id: str,
    temp_min: float,
    temp_max: float,
    moisture_min: float,
    moisture_max: float,
) -> dict[str, Any]:
    ts = now_ts()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO thresholds (
                device_id, temp_min, temp_max, moisture_min, moisture_max, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(device_id) DO UPDATE SET
                temp_min = excluded.temp_min,
                temp_max = excluded.temp_max,
                moisture_min = excluded.moisture_min,
                moisture_max = excluded.moisture_max,
                updated_at = excluded.updated_at
            """,
            (device_id, temp_min, temp_max, moisture_min, moisture_max, ts),
        )
        row = conn.execute(
            "SELECT * FROM thresholds WHERE device_id = ?",
            (device_id,),
        ).fetchone()
        conn.commit()
    return dict(row)


def calc_moisture_pct(moisture_raw: int, wet: int, dry: int) -> float:
    if dry == wet:
        return 0.0
    pct = (dry - moisture_raw) / float(dry - wet) * 100.0
    pct = max(0.0, min(100.0, pct))
    return round(pct, 1)


def insert_reading(
    db_path: str | Path,
    device_id: str,
    temp_c: float,
    moisture_raw: int,
    sampled_at: str | None = None,
) -> dict[str, Any]:
    sampled_time = sampled_at or now_ts()
    created_time = now_ts()
    with get_connection(db_path) as conn:
        device = conn.execute(
            """
            SELECT moisture_raw_wet, moisture_raw_dry
            FROM devices
            WHERE device_id = ?
            """,
            (device_id,),
        ).fetchone()
        if device is None:
            raise ValueError(f"device not found: {device_id}")

        moisture_pct = calc_moisture_pct(
            moisture_raw=moisture_raw,
            wet=device["moisture_raw_wet"],
            dry=device["moisture_raw_dry"],
        )
        conn.execute(
            """
            INSERT INTO readings (
                device_id, temp_c, moisture_raw, moisture_pct, sampled_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (device_id, temp_c, moisture_raw, moisture_pct, sampled_time, created_time),
        )
        conn.execute(
            """
            UPDATE devices
            SET last_seen_at = ?
            WHERE device_id = ?
            """,
            (created_time, device_id),
        )
        reading_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        row = conn.execute(
            """
            SELECT id, device_id, temp_c, moisture_raw, moisture_pct, sampled_at
            FROM readings
            WHERE id = ?
            """,
            (reading_id,),
        ).fetchone()
        conn.commit()
    return dict(row)


def fetch_latest(db_path: str | Path, device_id: str) -> dict[str, Any] | None:
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, device_id, temp_c, moisture_raw, moisture_pct, sampled_at
            FROM readings
            WHERE device_id = ?
            ORDER BY sampled_at DESC, id DESC
            LIMIT 1
            """,
            (device_id,),
        ).fetchone()
    return dict(row) if row else None


def fetch_history(db_path: str | Path, device_id: str, limit: int = 100) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, device_id, temp_c, moisture_raw, moisture_pct, sampled_at
            FROM readings
            WHERE device_id = ?
            ORDER BY sampled_at DESC, id DESC
            LIMIT ?
            """,
            (device_id, limit),
        ).fetchall()
    return [dict(row) for row in rows]


def cleanup_old_readings(db_path: str | Path, retention_days: int = 30) -> int:
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            DELETE FROM readings
            WHERE datetime(created_at) < datetime('now', ?)
            """,
            (f"-{retention_days} days",),
        )
        conn.commit()
        deleted = cursor.rowcount if cursor.rowcount is not None else 0
    return max(deleted, 0)
