import cv2
from pathlib import Path

aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
marker_image = cv2.aruco.generateImageMarker(aruco_dict, 0, 600)

output_directory = Path("data/output")
output_directory.mkdir(parents=True, exist_ok=True)
output_path = output_directory / "ArucoMarker.png"

success = cv2.imwrite(str(output_path), marker_image)

if not success:
    raise IOError(f"Could not save image to {output_path}")

print(f"Marker saved to: {output_path.resolve()}")