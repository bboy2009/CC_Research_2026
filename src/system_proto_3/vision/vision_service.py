"""Application service for the complete vision workflow; independent of SQLite."""

from pathlib import Path
from src.system_proto_3.models.calibration_set import CalibrationSet
from src.system_proto_3.models.image_data import ImageData
from src.system_proto_3.models.vision_configuration import VisionConfiguration
from src.system_proto_3.models.vision_result import VisionResult
from src.system_proto_3.vision.annotation_generator import AnnotationGenerator
from src.system_proto_3.vision.image_loader import ImageLoader
from src.system_proto_3.vision.json_exporter import JsonExporter
from src.system_proto_3.vision.prompt_builder import PromptBuilder
from src.system_proto_3.vision.vision_engine import VisionEngine


class VisionService:
    def __init__(
        self,
        *,
        image_loader: ImageLoader | None = None,
        prompt_builder: PromptBuilder | None = None,
        vision_engine: VisionEngine | None = None,
        json_exporter: JsonExporter | None = None,
        annotation_generator: AnnotationGenerator | None = None,
    ) -> None:
        self._image_loader = image_loader or ImageLoader()
        self._prompt_builder = prompt_builder or PromptBuilder()
        self._vision_engine = vision_engine or VisionEngine()
        self._json_exporter = json_exporter or JsonExporter()
        self._annotation_generator = annotation_generator or AnnotationGenerator()

    def process_directory(
        self,
        image_directory: Path,
        calibration_set: CalibrationSet,
        configuration: VisionConfiguration,
    ) -> list[VisionResult]:
        return [
            self.process_image(
                image=image,
                calibration_set=calibration_set,
                configuration=configuration,
            )
            for image in self._image_loader.load_directory(image_directory)
        ]

    def process_image(
        self,
        *,
        image: ImageData,
        calibration_set: CalibrationSet,
        configuration: VisionConfiguration,
    ) -> VisionResult:
        request = self._prompt_builder.build(
            calibration_set=calibration_set,
            target_image=image,
        )
        result = self._vision_engine.identify(request=request)

        if configuration.save_raw_json:
            self._json_exporter.save(
                output_file=configuration.json_directory / f"{image.path.stem}.json",
                json_text=result.raw_json,
                overwrite=configuration.overwrite_existing,
            )
        if configuration.generate_annotation:
            self._annotation_generator.generate(
                image=image,
                measurement_session=result.measurement_session,
                output_file=(
                    configuration.annotation_directory
                    / f"{image.path.stem}.annotated{image.path.suffix}"
                ),
                overwrite=configuration.overwrite_existing,
            )
        return result
