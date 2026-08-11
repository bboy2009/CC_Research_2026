"""SQLite schema for a new Vision-prototype database."""

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS PillType
(
    pill_type_id INTEGER PRIMARY KEY AUTOINCREMENT,
    pill_type TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS CalibrationImage
(
    calibration_image_id INTEGER PRIMARY KEY AUTOINCREMENT,
    pill_type_id INTEGER NOT NULL,
    filename TEXT NOT NULL,
    FOREIGN KEY(pill_type_id) REFERENCES PillType(pill_type_id) ON DELETE CASCADE,
    UNIQUE(pill_type_id, filename)
);

CREATE TABLE IF NOT EXISTS MeasurementSession
(
    measurement_session_id INTEGER PRIMARY KEY AUTOINCREMENT,
    image_filename TEXT NOT NULL,
    created_datetime TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS MeasurementObject
(
    measurement_object_id INTEGER PRIMARY KEY AUTOINCREMENT,
    measurement_session_id INTEGER NOT NULL,
    object_number INTEGER NOT NULL,
    pill_type TEXT NOT NULL,
    confidence REAL NOT NULL CHECK(confidence >= 0.0 AND confidence <= 1.0),
    polygon TEXT,
    FOREIGN KEY(measurement_session_id)
        REFERENCES MeasurementSession(measurement_session_id) ON DELETE CASCADE,
    UNIQUE(measurement_session_id, object_number)
);

CREATE INDEX IF NOT EXISTS ix_measurement_session_image
    ON MeasurementSession(image_filename);
"""
