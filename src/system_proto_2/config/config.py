"""
Application configuration.
This module contains all configurable values used by the Vision Prototype.
"""


from pathlib import Path
import cv2


###############################################################################
# Project Directories
###############################################################################
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DATA_DIRECTORY = PROJECT_ROOT / "data/system_proto_2"
CALIBRATION_DIRECTORY = (DATA_DIRECTORY / "calibration")
IMAGE_DIRECTORY = (DATA_DIRECTORY / "images")
OUTPUT_DIRECTORY = (DATA_DIRECTORY / "output")
JSON_OUTPUT_DIRECTORY = (OUTPUT_DIRECTORY / "json")
ANNOTATION_OUTPUT_DIRECTORY = (OUTPUT_DIRECTORY / "annotations")
DATABASE_DIRECTORY = (DATA_DIRECTORY / "database")
DATABASE_FILE = (DATABASE_DIRECTORY / "vision.db")


###############################################################################
# OpenAI
###############################################################################
VISION_MODEL = "gpt-5.6"


###############################################################################
# Vision Runtime
###############################################################################
SAVE_RAW_JSON = True
GENERATE_ANNOTATIONS = True
OVERWRITE_EXISTING = True


###############################################################################
# Annotation Rendering
###############################################################################
ANNOTATION_POLYGON_COLOR = (255, 0, 255)
ANNOTATION_TEXT_COLOR = (0, 0, 0)
ANNOTATION_BACKGROUND_COLOR = (255, 255, 255)
ANNOTATION_FONT = (cv2.FONT_HERSHEY_SIMPLEX)
ANNOTATION_FONT_SCALE = 0.6
ANNOTATION_LINE_THICKNESS = 2


###############################################################################
# Supported Files
###############################################################################
SUPPORTED_IMAGE_EXTENSIONS = (
    ".jpg",
    ".jpeg",
    ".png",
    ".bmp",
    ".tif",
    ".tiff",
)


###############################################################################
# JSON
###############################################################################
JSON_INDENT = 4
JSON_ENCODING = "utf-8"