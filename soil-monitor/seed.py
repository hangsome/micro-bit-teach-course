from __future__ import annotations

import argparse

import db


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize soil-monitor SQLite database.")
    parser.add_argument("--device-id", default="soil-001", help="default device id")
    args = parser.parse_args()

    db.init_db()
    db.seed_default_data(device_id=args.device_id)
    print(f"database initialized: {db.DEFAULT_DB_PATH}")
    print(f"default device: {args.device_id}")


if __name__ == "__main__":
    main()
