"""Student registration module for the Face Recognition Attendance System.

Captures face samples automatically using OpenCV's YuNet face detector
(cv2.FaceDetectorYN) and stores student metadata in data/students.csv.
"""

import csv
from pathlib import Path
import shutil
import time

import cv2
import numpy as np

from models_helper import (
    KNOWN_FACES_DIR,
    PROJECT_ROOT,
    STUDENTS_CSV,
    ensure_project_directories,
    load_face_detector,
)

# Registration settings
TARGET_SAMPLES = 20
CAPTURE_INTERVAL_SECONDS = 0.35
MIN_FACE_SIZE = 80  # Minimum width and height (pixels) in the webcam frame
FACE_OUTPUT_SIZE = (224, 224)  # Consistent saved face image size (width, height)
FACE_PADDING_RATIO = 0.15  # Extra margin around the detected face box
MIN_FRAME_DIFF = 1.0  # Minimum average pixel difference to avoid identical frames
WINDOW_NAME = "Student Registration - Attendance System"
INVALID_FOLDER_CHARS = set('<>:"/\\|?*')


def validate_name(raw_name: str) -> str:
    """Validate and clean a student's name."""
    name = " ".join(raw_name.strip().split())
    if not name:
        raise ValueError("Student name cannot be empty.")
    return name


def validate_roll_number(raw_roll: str) -> str:
    """Validate and clean a roll number so it is safe to use as a folder name."""
    roll_number = raw_roll.strip()
    if not roll_number:
        raise ValueError("Roll number cannot be empty.")
    if roll_number in {".", ".."} or roll_number.endswith((".", " ")):
        raise ValueError("Roll number cannot be '.' or '..' or end with a dot.")
    if any(ch in INVALID_FOLDER_CHARS or ord(ch) < 32 for ch in roll_number):
        raise ValueError(
            "Roll number contains invalid characters. Avoid <>:\"/\\|?*"
        )
    return roll_number


def load_registered_students(csv_path: Path = STUDENTS_CSV) -> list[dict[str, str]]:
    """Load existing student records from data/students.csv."""
    if not csv_path.is_file() or csv_path.stat().st_size == 0:
        return []

    students: list[dict[str, str]] = []
    with csv_path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            roll = (row.get("roll_number") or "").strip()
            name = (row.get("name") or "").strip()
            if roll:
                students.append({"roll_number": roll, "name": name})
    return students


def is_roll_number_registered(
    roll_number: str,
    students: list[dict[str, str]],
) -> bool:
    """Return True if the roll number already exists in students (case-insensitive)."""
    target = roll_number.strip().lower()
    return any(s["roll_number"].strip().lower() == target for s in students)


def has_existing_face_folder(
    roll_number: str,
    known_faces_dir: Path = KNOWN_FACES_DIR,
) -> bool:
    """Return True if a non-empty face folder already exists for this roll number."""
    if not known_faces_dir.is_dir():
        return False

    target = roll_number.strip().lower()
    for entry in known_faces_dir.iterdir():
        if entry.is_dir() and entry.name.lower() == target:
            # Treat any existing files inside the folder as existing student data
            if any(entry.iterdir()):
                return True
    return False


def save_student_record(
    roll_number: str,
    name: str,
    csv_path: Path = STUDENTS_CSV,
) -> None:
    """Append a newly registered student to data/students.csv."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not csv_path.is_file() or csv_path.stat().st_size == 0

    with csv_path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if write_header:
            writer.writerow(["roll_number", "name"])
        writer.writerow([roll_number, name])


def crop_face(
    frame: np.ndarray,
    face_row: np.ndarray,
    output_size: tuple[int, int] = FACE_OUTPUT_SIZE,
    min_face_size: int = MIN_FACE_SIZE,
    padding_ratio: float = FACE_PADDING_RATIO,
) -> np.ndarray | None:
    """Extract, validate, and resize a detected face crop from a webcam frame.

    Returns None if the detection is invalid, too small, or produces an empty crop.
    """
    if frame is None or frame.size == 0 or face_row is None or len(face_row) < 4:
        return None

    frame_h, frame_w = frame.shape[:2]
    x, y, w, h = float(face_row[0]), float(face_row[1]), float(face_row[2]), float(face_row[3])

    if w < min_face_size or h < min_face_size:
        return None

    pad_w = w * padding_ratio
    pad_h = h * padding_ratio

    x1 = max(0, int(round(x - pad_w)))
    y1 = max(0, int(round(y - pad_h)))
    x2 = min(frame_w, int(round(x + w + pad_w)))
    y2 = min(frame_h, int(round(y + h + pad_h)))

    if x2 <= x1 or y2 <= y1:
        return None

    face_crop = frame[y1:y2, x1:x2]
    if face_crop.size == 0:
        return None

    crop_h, crop_w = face_crop.shape[:2]
    if crop_w < min_face_size or crop_h < min_face_size:
        return None

    interpolation = (
        cv2.INTER_AREA
        if crop_w > output_size[0] or crop_h > output_size[1]
        else cv2.INTER_LINEAR
    )
    return cv2.resize(face_crop, output_size, interpolation=interpolation)


def is_frame_different(
    curr_face: np.ndarray,
    prev_gray: np.ndarray | None,
    min_mean_diff: float = MIN_FRAME_DIFF,
) -> tuple[bool, np.ndarray]:
    """Check whether curr_face differs enough from the previous saved sample."""
    curr_gray = cv2.cvtColor(curr_face, cv2.COLOR_BGR2GRAY)
    if prev_gray is None:
        return True, curr_gray

    diff = cv2.absdiff(curr_gray, prev_gray)
    mean_diff = float(np.mean(diff))
    if mean_diff < min_mean_diff:
        return False, prev_gray

    return True, curr_gray


def _draw_overlay(
    frame: np.ndarray,
    roll_number: str,
    name: str,
    saved_count: int,
    target_samples: int,
    status_text: str,
    status_color: tuple[int, int, int],
) -> None:
    """Draw a dark header banner with sample count and clear user instructions."""
    frame_w = frame.shape[1]
    banner_height = 95

    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (frame_w, banner_height), (20, 20, 20), -1)
    cv2.addWeighted(overlay, 0.75, frame, 0.25, 0, frame)

    cv2.putText(
        frame,
        f"Student: {name} | Roll: {roll_number}",
        (15, 28),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (255, 255, 255),
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        f"Samples: {saved_count}/{target_samples}",
        (15, 56),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (0, 255, 180),
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        status_text,
        (15, 84),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        status_color,
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        "Press Q to cancel",
        (max(15, frame_w - 190), 56),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (200, 200, 200),
        1,
        cv2.LINE_AA,
    )


def prompt_student_details(
    students: list[dict[str, str]],
) -> tuple[str, str] | None:
    """Ask the user for valid, non-duplicate student name and roll number."""
    print("\n=== Student Registration ===")
    print("Enter student details (or type 'q' at any prompt to cancel).\n")

    while True:
        raw_name = input("Enter student name: ")
        if raw_name.strip().lower() == "q":
            return None
        try:
            name = validate_name(raw_name)
            break
        except ValueError as exc:
            print(f"  Error: {exc}")

    while True:
        raw_roll = input("Enter roll number: ")
        if raw_roll.strip().lower() == "q":
            return None
        try:
            roll_number = validate_roll_number(raw_roll)
        except ValueError as exc:
            print(f"  Error: {exc}")
            continue

        if is_roll_number_registered(roll_number, students):
            print(
                f"  Error: Roll number '{roll_number}' is already registered in data/students.csv."
            )
            continue

        if has_existing_face_folder(roll_number):
            print(
                f"  Error: A face folder for '{roll_number}' already exists in data/known_faces/."
            )
            continue

        break

    return roll_number, name


def capture_face_samples(
    roll_number: str,
    name: str,
    detector: cv2.FaceDetectorYN,
    target_samples: int = TARGET_SAMPLES,
    camera_index: int = 0,
    known_faces_dir: Path = KNOWN_FACES_DIR,
) -> tuple[bool, int]:
    """Open the webcam, detect faces with YuNet, and save face crops automatically."""
    student_dir = known_faces_dir / roll_number
    student_dir.mkdir(parents=True, exist_ok=True)

    camera = cv2.VideoCapture(camera_index)
    if not camera.isOpened():
        shutil.rmtree(student_dir, ignore_errors=True)
        raise RuntimeError(
            "Could not open webcam. Please check that your camera is connected "
            "and not being used by another application."
        )

    saved_count = 0
    cancelled = False
    current_input_size: tuple[int, int] | None = None
    last_capture_time = 0.0
    prev_gray: np.ndarray | None = None

    print("\nWebcam started. Look directly at the camera.")
    print(f"Capturing {target_samples} face samples automatically...")
    print("Press Q or click the window's X button to cancel.\n")

    try:
        while saved_count < target_samples:
            success, frame = camera.read()
            if not success or frame is None:
                print("Could not read frame from webcam.")
                cancelled = True
                break

            frame_h, frame_w = frame.shape[:2]
            if current_input_size != (frame_w, frame_h):
                detector.setInputSize((frame_w, frame_h))
                current_input_size = (frame_w, frame_h)

            _, faces = detector.detect(frame)
            display_frame = frame.copy()

            num_faces = 0 if faces is None else len(faces)
            status_text = "Look at the camera"
            status_color = (255, 255, 255)

            if num_faces == 0:
                status_text = "Look at the camera (No face detected)"
                status_color = (0, 200, 255)
            elif num_faces > 1:
                status_text = "Multiple faces detected - Keep only 1 face in view"
                status_color = (0, 200, 255)
                for face in faces:
                    fx, fy, fw, fh = (
                        int(face[0]),
                        int(face[1]),
                        int(face[2]),
                        int(face[3]),
                    )
                    cv2.rectangle(display_frame, (fx, fy), (fx + fw, fy + fh), (0, 200, 255), 2)
            else:
                face = faces[0]
                fx, fy, fw, fh = int(face[0]), int(face[1]), int(face[2]), int(face[3])

                if fw < MIN_FACE_SIZE or fh < MIN_FACE_SIZE:
                    status_text = "Move closer to the camera"
                    status_color = (0, 180, 255)
                    cv2.rectangle(display_frame, (fx, fy), (fx + fw, fy + fh), (0, 180, 255), 2)
                else:
                    cv2.rectangle(display_frame, (fx, fy), (fx + fw, fy + fh), (0, 255, 0), 2)
                    status_text = "Look at the camera - Capturing automatically..."
                    status_color = (0, 255, 0)

                    now = time.monotonic()
                    if now - last_capture_time >= CAPTURE_INTERVAL_SECONDS:
                        face_crop = crop_face(frame, face)
                        if face_crop is not None:
                            different, next_gray = is_frame_different(face_crop, prev_gray)
                            if different:
                                sample_number = saved_count + 1
                                save_path = student_dir / f"face_{sample_number:03d}.jpg"
                                if cv2.imwrite(str(save_path), face_crop):
                                    saved_count = sample_number
                                    prev_gray = next_gray
                                    last_capture_time = now
                                    print(f"  Captured sample {saved_count}/{target_samples}")

            _draw_overlay(
                display_frame,
                roll_number=roll_number,
                name=name,
                saved_count=saved_count,
                target_samples=target_samples,
                status_text=status_text,
                status_color=status_color,
            )

            cv2.imshow(WINDOW_NAME, display_frame)

            if saved_count >= target_samples:
                # Brief pause so the user sees 20/20 on screen before closing
                cv2.waitKey(300)
                break

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), ord("Q")):
                cancelled = True
                break

            if cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
                cancelled = True
                break

    finally:
        camera.release()
        cv2.destroyAllWindows()

    if cancelled or saved_count < target_samples:
        shutil.rmtree(student_dir, ignore_errors=True)
        return False, saved_count

    return True, saved_count


def main() -> None:
    """Run the interactive student registration workflow."""
    ensure_project_directories()
    students = load_registered_students(STUDENTS_CSV)

    try:
        details = prompt_student_details(students)
    except (KeyboardInterrupt, EOFError):
        print("\nRegistration cancelled.")
        return

    if details is None:
        print("Registration cancelled.")
        return

    roll_number, name = details

    try:
        detector = load_face_detector()
        completed, saved_count = capture_face_samples(
            roll_number=roll_number,
            name=name,
            detector=detector,
        )
    except RuntimeError as exc:
        print(f"\nError: {exc}")
        return
    except KeyboardInterrupt:
        shutil.rmtree(KNOWN_FACES_DIR / roll_number, ignore_errors=True)
        print("\nRegistration interrupted. Incomplete samples were cleaned up.")
        return

    if not completed:
        print(
            f"\nRegistration cancelled ({saved_count}/{TARGET_SAMPLES} samples captured). "
            "Incomplete files were removed and no student record was added."
        )
        return

    save_student_record(roll_number=roll_number, name=name, csv_path=STUDENTS_CSV)
    saved_folder = (KNOWN_FACES_DIR / roll_number).relative_to(PROJECT_ROOT)
    csv_rel = STUDENTS_CSV.relative_to(PROJECT_ROOT)

    print("\nRegistration complete!")
    print(f"  Student : {name} ({roll_number})")
    print(f"  Samples : {saved_count} saved in {saved_folder}")
    print(f"  Record  : added to {csv_rel}")


if __name__ == "__main__":
    main()
