SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS PillType
(
    pill_type_id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL
);


CREATE TABLE IF NOT EXISTS CalibrationImage
(
    calibration_image_id INTEGER PRIMARY KEY AUTOINCREMENT,
    pill_type_id INTEGER NOT NULL,
    filename TEXT NOT NULL,
    FOREIGN KEY(pill_type_id)
        REFERENCES PillType(pill_type_id)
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
    pill_code TEXT NOT NULL,
    confidence REAL NOT NULL,
    polygon TEXT,
    FOREIGN KEY(measurement_session_id)
        REFERENCES MeasurementSession(measurement_session_id)
);

"""