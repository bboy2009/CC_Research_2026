"""
JSON exporter.
Responsible for writing the raw Vision model JSON response to disk.
"""

from pathlib import Path


class JsonExporter:
    """
    Exports raw Vision JSON responses.
    """

    def save(self, *, output_file: Path, json_text: str) -> None:
        """
        Writes the raw JSON response to disk.
        Input: 
            output_file (Destination JSON file).
            json_text (Raw JSON returned by the Vision model).
        """

        output_file.parent.mkdir(parents=True, exist_ok=True)

        output_file.write_text(json_text, encoding="utf-8")