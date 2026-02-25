CREATE TABLE IF NOT EXISTS devices (
  device_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  location TEXT,
  moisture_raw_wet INTEGER NOT NULL DEFAULT 300,
  moisture_raw_dry INTEGER NOT NULL DEFAULT 900,
  sample_interval_ms INTEGER NOT NULL DEFAULT 5000,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  last_seen_at TEXT
);

CREATE TABLE IF NOT EXISTS thresholds (
  device_id TEXT PRIMARY KEY,
  temp_min REAL NOT NULL DEFAULT 10,
  temp_max REAL NOT NULL DEFAULT 35,
  moisture_min REAL NOT NULL DEFAULT 30,
  moisture_max REAL NOT NULL DEFAULT 70,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(device_id) REFERENCES devices(device_id)
);

CREATE TABLE IF NOT EXISTS readings (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  device_id TEXT NOT NULL,
  temp_c REAL NOT NULL,
  moisture_raw INTEGER NOT NULL,
  moisture_pct REAL NOT NULL,
  sampled_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(device_id) REFERENCES devices(device_id)
);

CREATE INDEX IF NOT EXISTS idx_readings_device_time
ON readings(device_id, sampled_at DESC);

CREATE INDEX IF NOT EXISTS idx_readings_created
ON readings(created_at DESC);
