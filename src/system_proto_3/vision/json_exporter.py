from pathlib import Path


class JsonExporter:
    def save(self, *, output_file: Path, json_text: str, overwrite: bool = True) -> None:
        if output_file.exists() and not overwrite:
            return
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_text(json_text, encoding="utf-8")
