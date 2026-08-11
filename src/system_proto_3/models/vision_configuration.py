"""
Vision configuration models.
"""

from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class VisionConfiguration:
    """
    Configuration used during a vision processing run.
    """
    json_directory: Path
    annotation_directory: Path
    save_raw_json: bool = True
    generate_annotation: bool = False
    overwrite_existing: bool = True