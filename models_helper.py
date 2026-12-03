"""Helper module for project paths, model downloads, and OpenCV DNN model loading.

This module uses the official OpenCV Zoo ONNX models:
- YuNet (face detection): face_detection_yunet_2023mar.onnx
- SFace (face recognition, prepared for attendance): face_recognition_sface_2021dec.onnx
"""

from pathlib import Path
import urllib.error
import urllib.request

import cv2

# Project paths (relative to this file so the project works on any computer)
PROJECT_ROOT = Path(__file__).resolve().parent
MODELS_DIR = PROJECT_ROOT / "models"
DATA_DIR = PROJECT_ROOT / "data"
KNOWN_FACES_DIR = DATA_DIR / "known_faces"
STUDENTS_CSV = DATA_DIR / "students.csv"
RECORDS_DIR = PROJECT_ROOT / "records"

# Official OpenCV Zoo model filenames and download URLs
YUNET_MODEL_NAME = "face_detection_yunet_2023mar.onnx"
YUNET_MODEL_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/"
    "face_detection_yunet/face_detection_yunet_2023mar.onnx"
)
YUNET_MODEL_PATH = MODELS_DIR / YUNET_MODEL_NAME

SFACE_MODEL_NAME = "face_recognition_sface_2021dec.onnx"
SFACE_MODEL_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/"
    "face_recognition_sface/face_recognition_sface_2021dec.onnx"
)
SFACE_MODEL_PATH = MODELS_DIR / SFACE_MODEL_NAME

# Minimum expected file sizes to detect empty files or Git LFS pointer files
_MIN_MODEL_SIZE_BYTES = 50_000


def ensure_project_directories() -> None:
    """Create required project directories if they do not already exist."""
    for folder in (MODELS_DIR, DATA_DIR, KNOWN_FACES_DIR, RECORDS_DIR):
        folder.mkdir(parents=True, exist_ok=True)


def _is_valid_onnx_file(file_path: Path, min_size_bytes: int = _MIN_MODEL_SIZE_BYTES) -> bool:
    """Return True if file_path exists, is large enough, and is not a Git LFS pointer."""
    if not file_path.is_file():
        return False

    if file_path.stat().st_size < min_size_bytes:
        return False

    # Check the first few bytes to ensure it is not a text Git LFS pointer
    with file_path.open("rb") as f:
        header = f.read(64)
    if header.startswith(b"version https://git-lfs.github.com"):
        return False

    return True


def download_model(url: str, destination: Path, min_size_bytes: int = _MIN_MODEL_SIZE_BYTES) -> Path:
    """Download an ONNX model from the official OpenCV Zoo repository if needed."""
    ensure_project_directories()

    if _is_valid_onnx_file(destination, min_size_bytes=min_size_bytes):
        return destination

    temp_path = destination.with_suffix(".onnx.tmp")
    print(f"Downloading {destination.name} from OpenCV Zoo...")

    try:
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "AttendanceSystem/1.0"},
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            total_bytes = int(response.headers.get("Content-Length", 0))
            downloaded = 0
            chunk_size = 64 * 1024

            with temp_path.open("wb") as out_file:
                while True:
                    chunk = response.read(chunk_size)
                    if not chunk:
                        break
                    out_file.write(chunk)
                    downloaded += len(chunk)

                    if total_bytes > 0:
                        percent = (downloaded / total_bytes) * 100
                        print(f"\r  Progress: {percent:5.1f}% ({downloaded // 1024} KB)", end="", flush=True)

        if total_bytes > 0:
            print()

        if not _is_valid_onnx_file(temp_path, min_size_bytes=min_size_bytes):
            raise RuntimeError(
                f"Downloaded file for {destination.name} appears invalid or incomplete."
            )

        temp_path.replace(destination)
        print(f"Saved model to: {destination.relative_to(PROJECT_ROOT)}")
        return destination

    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)
        raise RuntimeError(
            f"Could not download {destination.name}.\n"
            f"Please check your internet connection or download it manually from:\n"
            f"  {url}\n"
            f"and save it to:\n"
            f"  {destination}\n"
            f"Original error: {exc}"
        ) from exc


def ensure_models(include_sface: bool = True) -> tuple[Path, Path | None]:
    """Ensure the YuNet detector (and optionally SFace recognizer) models exist locally."""
    yunet_path = download_model(YUNET_MODEL_URL, YUNET_MODEL_PATH)
    sface_path = download_model(SFACE_MODEL_URL, SFACE_MODEL_PATH) if include_sface else None
    return yunet_path, sface_path


def load_face_detector(
    input_size: tuple[int, int] = (320, 320),
    score_threshold: float = 0.85,
    nms_threshold: float = 0.3,
    top_k: int = 5000,
) -> cv2.FaceDetectorYN:
    """Load OpenCV's YuNet face detector (cv2.FaceDetectorYN)."""
    yunet_path, _ = ensure_models(include_sface=False)

    try:
        detector = cv2.FaceDetectorYN.create(
            model=str(yunet_path),
            config="",
            input_size=input_size,
            score_threshold=score_threshold,
            nms_threshold=nms_threshold,
            top_k=top_k,
        )
    except cv2.error as exc:
        raise RuntimeError(
            f"Failed to load YuNet face detector from {yunet_path}: {exc}"
        ) from exc

    if detector is None:
        raise RuntimeError(f"OpenCV returned None when loading YuNet from {yunet_path}.")

    return detector


def load_face_recognizer() -> cv2.FaceRecognizerSF:
    """Load OpenCV's SFace face recognizer (cv2.FaceRecognizerSF) for attendance matching."""
    _, sface_path = ensure_models(include_sface=True)
    assert sface_path is not None

    try:
        recognizer = cv2.FaceRecognizerSF.create(
            model=str(sface_path),
            config="",
        )
    except cv2.error as exc:
        raise RuntimeError(
            f"Failed to load SFace face recognizer from {sface_path}: {exc}"
        ) from exc

    if recognizer is None:
        raise RuntimeError(f"OpenCV returned None when loading SFace from {sface_path}.")

    return recognizer


if __name__ == "__main__":
    print("Preparing OpenCV Zoo models...")
    yunet, sface = ensure_models(include_sface=True)
    print(f"YuNet ready: {yunet.relative_to(PROJECT_ROOT)}")
    print(f"SFace ready: {sface.relative_to(PROJECT_ROOT)}")

    # Quick smoke test to verify OpenCV loads both models without errors
    load_face_detector()
    load_face_recognizer()
    print("Both YuNet and SFace models loaded successfully.")
