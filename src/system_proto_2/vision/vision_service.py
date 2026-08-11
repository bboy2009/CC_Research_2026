"""
Primary Vision Service.
Coordinates the complete AI-based pill identification workflow.

Responsibilities:
1. Load images
2. Build the Vision request (or AI prompt)
3. Call the Vision engine
4. Save raw JSON (optional)
5. Generate annotated image (optional)

It is intentionally independent of:
- SQLite
- OpenAI SDK and prompt generation details
- CSV and Reporting
- JSON parsing
"""


from pathlib import Path
#from urllib import request
from src.system_proto_2.models.calibration_set import CalibrationSet
from src.system_proto_2.models.image_data import ImageData
from src.system_proto_2.models.vision_configuration import VisionConfiguration
from src.system_proto_2.models.vision_result import VisionResult
from src.system_proto_2.vision.annotation_generator import AnnotationGenerator
from src.system_proto_2.vision.image_loader import ImageLoader
from src.system_proto_2.vision.json_exporter import JsonExporter
from src.system_proto_2.vision.prompt_builder import PromptBuilder
from src.system_proto_2.vision.vision_engine import VisionEngine


class VisionService:
    """
    Coordinates the complete AI-based pill identification workflow.
    """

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
        """
        Process every image inside a directory.
        """
        
        results: list[VisionResult] = []
        images = self._image_loader.load_directory(image_directory)

        for image in images:

            result = self.process_image(
                image=image,
                calibration_set=calibration_set,
                configuration=configuration,
            )
            results.append(result)

        return results


    def process_image(
        self,
        *,
        image: ImageData,
        calibration_set: CalibrationSet,
        configuration: VisionConfiguration,
    ) -> VisionResult:
        """
        Process a single image.
        """

        # Build the complete Vision request (or prompt for AI)
        request = self._prompt_builder.build(calibration_set=calibration_set, target_image=image)

        # Identify pills in the image using the Vision engine
        result = self._vision_engine.identify(request=request)

        # Optional saving raw JSON of AI response
        if configuration.save_raw_json:
            output_file=configuration.json_directory / f"{image.path.stem}.json"
            self._json_exporter.save(output_file=output_file, json_text=result.raw_json)

        # Optional saving annotated image with pill identification results
        if configuration.generate_annotation:
            output_file = (
                configuration.annotation_directory
                / f"{image.path.stem}.annotated{image.path.suffix}"
            )

            self._annotation_generator.generate(
                image=image,
                measurement_session=result.measurement_session,
                output_file=output_file,
            )

        return result