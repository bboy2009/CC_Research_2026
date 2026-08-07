# CC_Research_2026
This repository stores prototype system for medicine dispensing device for the elderly and cognitively challenged individual.

Refactored OpenAI Pill Annotation

Files

main.py: user configuration and application entry point.

models.py: application configuration and shared data models.

flow_orchestrator.py: end-to-end pipeline control and error handling.

image_loader.py: image discovery and base64 encoding.

object_identification.py: OpenAI vision analysis and JSON validation.

output_generator.py: JSON, CSV, summary, and annotated-image output.

Install

python -m pip install pip-tools
pip-compile requirements.in
pip-sync requirements.txt

Copy .env.example to .env and add your API key:

OPENAI_API_KEY=your_api_key_here

Configure

Open main.py and update these values:

INPUT_PATH = Path("images/20260727_132717.jpg")
OUTPUT_DIRECTORY = Path("outputs/pill_annotations")

INPUT_PATH may be either one image or a directory of images.

Configure the models and output behavior through:

APP_CONFIG = AppConfig(...)
PROCESSING_OPTIONS = ProcessingOptions(...)

Set create_annotated_image=False to generate only JSON and CSV analysis.Set overwrite=True to replace existing output files.

Run

python main.py

Outputs

For every source image:

<name>_analysis.json

<name>_objects.csv

<name>_annotated.jpg, when image generation is enabled

For the complete execution:

batch_summary.csv



For SYSTEM_PROTO_2 =========================================================

# Pill Dispenser Vision Prototype

## Overview

This project is an AI-powered pill identification prototype using OpenAI Vision.

The prototype performs the following:

- Load calibration data
- Process one or more images
- Identify and count pills
- Save measurements to SQLite
- Export CSV reports
- Save the raw JSON response
- (Optional) Generate annotated images

The prototype does NOT include:

- Webcam support
- Arduino integration
- Scheduler
- Frontend

These will be added in the production system.

---

## Project Structure

```
vision_prototype/

config/
database/
models/
vision/
reporting/
utilities/

images/
calibration/
outputs/
logs/
tests/
```

---

## Create Virtual Environment

Windows

```bash
python -m venv .venv
```

Activate

```bash
.venv\Scripts\activate
```

Install

```bash
python -m pip install -r requirements.txt
```

Generate requirements.txt

```bash
pip-compile requirements.in
```

Run

```bash
python main.py
```
