"""Face recognition and attendance marking module.

Loads registered students from data/students.csv and their face samples from
data/known_faces/<roll_number>/, recognizes faces live from the webcam using
OpenCV YuNet (cv2.FaceDetectorYN) and SFace (cv2.FaceRecognizerSF), and logs
daily attendance to records/attendance.csv.
"""

import csv
from datetime import datetime
from pathlib import Path
import time

import cv2
import numpy as np

from models_helper import (
    KNOWN_FACES_DIR,
    PROJECT_ROOT,
    RECORDS_DIR,
    STUDENTS_CSV,
    ensure_project_directories,
    load_face_detector,
    load_face_recognizer,
)
from register import load_registered_students

# Cosine similarity threshold for SFace face matching.
# A higher threshold reduces false matches, but may cause more missed
# recognitions under different lighting or head angles.
# (OpenCV SFace's baseline cosine threshold is around 0.363.)
SIMILARITY_THRESHOLD = 0.42

ATTENDANCE_CSV = RECORDS_DIR / "attendance.csv"
ATTENDANCE_COLUMNS = ["roll_number", "name", "date", "time", "status"]
SUPPORTED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp"}
WINDOW_NAME = "Face Recognition Attendance System"
RECENTLY_MARKED_BANNER_SECONDS = 2.5


def _normalize_embedding(embedding: np.ndarray) -> np.ndarray | None:
    """Return an L2-normalized float32 embedding, or None if invalid."""
    if embedding is None or embedding.size == 0:
        return None
    vec = embedding.astype(np.float32)
    norm = float(np.linalg.norm(vec))
    if not np.isfinite(norm) or norm == 0.0:
        return None
    return vec / norm


def _extract_face_embedding(
    image: np.ndarray,
    detector: cv2.FaceDetectorYN,
    recognizer: cv2.FaceRecognizerSF,
) -> np.ndarray | None:
    """Detect the primary face in an image and return its SFace embedding."""
    if image is None or image.size == 0:
        return None

    img_h, img_w = image.shape[:2]
    if img_h == 0 or img_w == 0:
        return None

    detector.setInputSize((img_w, img_h))
    _, faces = detector.detect(image)
    if faces is None or len(faces) == 0:
        return None

    # Use the largest detected face if more than one appears in a sample photo
    primary_face = max(faces, key=lambda f: float(f[2]) * float(f[3]))
    aligned_face = recognizer.alignCrop(image, primary_face)
    embedding = recognizer.feature(aligned_face)
    return _normalize_embedding(embedding)


def load_student_embeddings(
    detector: cv2.FaceDetectorYN,
    recognizer: cv2.FaceRecognizerSF,
    students_csv: Path = STUDENTS_CSV,
    known_faces_dir: Path = KNOWN_FACES_DIR,
) -> list[dict]:
    """Load registered students and compute a representative embedding per student."""
    students = load_registered_students(students_csv)
    if not students:
        return []

    profiles: list[dict] = []

    for student in students:
        roll_number = student["roll_number"]
        name = student["name"]
        student_dir = known_faces_dir / roll_number

        if not student_dir.is_dir():
            print(
                f"Warning: Face folder missing for {name} ({roll_number}): "
                f"{student_dir}"
            )
            continue

        image_paths = sorted(
            p
            for p in student_dir.iterdir()
            if p.is_file() and p.suffix.lower() in SUPPORTED_IMAGE_EXTENSIONS
        )
        if not image_paths:
            print(
                f"Warning: No image files found for {name} ({roll_number}) in "
                f"{student_dir}"
            )
            continue

        sample_embeddings: list[np.ndarray] = []
        for img_path in image_paths:
            image = cv2.imread(str(img_path))
            if image is None or image.size == 0:
                print(f"Warning: Could not read image {img_path.name} for {roll_number}.")
                continue

            embedding = _extract_face_embedding(image, detector, recognizer)
            if embedding is not None:
                sample_embeddings.append(embedding)

        if not sample_embeddings:
            print(
                f"Warning: No usable face samples found for {name} ({roll_number}). "
                "Try re-registering this student in better lighting."
            )
            continue

        # Average all normalized sample embeddings and normalize again
        stacked = np.vstack(sample_embeddings)
        mean_embedding = _normalize_embedding(np.mean(stacked, axis=0, keepdims=True))
        if mean_embedding is None:
            print(f"Warning: Could not build embedding for {name} ({roll_number}).")
            continue

        profiles.append(
            {
                "roll_number": roll_number,
                "name": name,
                "embedding": mean_embedding,
                "sample_count": len(sample_embeddings),
            }
        )
        print(
            f"Loaded {name} ({roll_number}) using {len(sample_embeddings)} "
            f"of {len(image_paths)} face sample(s)."
        )

    return profiles


def match_face(
    face_embedding: np.ndarray,
    profiles: list[dict],
    recognizer: cv2.FaceRecognizerSF,
    similarity_threshold: float = SIMILARITY_THRESHOLD,
) -> tuple[dict | None, float]:
    """Find the best matching student using SFace cosine similarity."""
    if not profiles or face_embedding is None:
        return None, 0.0

    best_profile: dict | None = None
    best_score = -1.0

    for profile in profiles:
        score = float(
            recognizer.match(
                face_embedding,
                profile["embedding"],
                cv2.FaceRecognizerSF_FR_COSINE,
            )
        )
        if score > best_score:
            best_score = score
            best_profile = profile

    if best_profile is not None and best_score >= similarity_threshold:
        return best_profile, best_score

    return None, max(best_score, 0.0)


def ensure_attendance_csv(csv_path: Path = ATTENDANCE_CSV) -> None:
    """Create records/ and records/attendance.csv with headers if missing."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    if not csv_path.is_file() or csv_path.stat().st_size == 0:
        with csv_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(ATTENDANCE_COLUMNS)


def load_marked_rolls_for_date(
    date_str: str,
    csv_path: Path = ATTENDANCE_CSV,
) -> set[str]:
    """Return lowercase roll numbers already marked present on date_str."""
    if not csv_path.is_file() or csv_path.stat().st_size == 0:
        return set()

    marked: set[str] = set()
    with csv_path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            row_date = (row.get("date") or "").strip()
            row_roll = (row.get("roll_number") or "").strip().lower()
            if row_date == date_str and row_roll:
                marked.add(row_roll)
    return marked


def mark_attendance(
    roll_number: str,
    name: str,
    csv_path: Path = ATTENDANCE_CSV,
    marked_today: set[str] | None = None,
    now: datetime | None = None,
) -> tuple[bool, str]:
    """Mark a recognized student present once per day in attendance.csv.

    Returns (newly_marked, status_message).
    """
    current_dt = now or datetime.now()
    date_str = current_dt.strftime("%Y-%m-%d")
    time_str = current_dt.strftime("%H:%M:%S")

    ensure_attendance_csv(csv_path)

    if marked_today is None:
        marked_today = load_marked_rolls_for_date(date_str, csv_path)

    roll_key = roll_number.strip().lower()
    if roll_key in marked_today:
        return False, "Already marked today"

    with csv_path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([roll_number, name, date_str, time_str, "Present"])

    marked_today.add(roll_key)
    return True, "Marked Present"


def _draw_banner(
    frame: np.ndarray,
    today_str: str,
    registered_count: int,
    marked_count: int,
) -> None:
    """Draw a readable top bar with session info and quit instructions."""
    frame_w = frame.shape[1]
    banner_height = 68

    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (frame_w, banner_height), (20, 20, 20), -1)
    cv2.addWeighted(overlay, 0.75, frame, 0.25, 0, frame)

    cv2.putText(
        frame,
        f"Date: {today_str} | Registered: {registered_count} | Marked today: {marked_count}",
        (15, 26),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.58,
        (255, 255, 255),
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        "Press Q to quit (or click X to close)",
        (15, 53),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (200, 200, 200),
        1,
        cv2.LINE_AA,
    )


def _draw_face_box(
    frame: np.ndarray,
    face_row: np.ndarray,
    label: str,
    status_text: str,
    color: tuple[int, int, int],
) -> None:
    """Draw a face bounding box and two-line label safely inside the frame."""
    frame_h, frame_w = frame.shape[:2]
    x = max(0, int(round(float(face_row[0]))))
    y = max(0, int(round(float(face_row[1]))))
    w = max(1, int(round(float(face_row[2]))))
    h = max(1, int(round(float(face_row[3]))))
    x2 = min(frame_w - 1, x + w)
    y2 = min(frame_h - 1, y + h)

    cv2.rectangle(frame, (x, y), (x2, y2), color, 2)

    label_y = y - 28 if y - 28 > 75 else min(frame_h - 30, y2 + 22)
    status_y = label_y + 22

    cv2.putText(
        frame,
        label,
        (x, label_y),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        color,
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        status_text,
        (x, status_y),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        color,
        2,
        cv2.LINE_AA,
    )


def run_attendance(
    camera_index: int = 0,
    similarity_threshold: float = SIMILARITY_THRESHOLD,
) -> None:
    """Run live webcam face recognition and attendance marking."""
    ensure_project_directories()
    ensure_attendance_csv(ATTENDANCE_CSV)

    detector = load_face_detector()
    recognizer = load_face_recognizer()

    print("\nLoading registered students...")
    profiles = load_student_embeddings(detector, recognizer)
    if not profiles:
        print(
            "\nNo usable registered students found.\n"
            "Please run 'uv run python register.py' first to register a student."
        )
        return

    camera = cv2.VideoCapture(camera_index)
    if not camera.isOpened():
        raise RuntimeError(
            "Could not open webcam. Please check that your camera is connected "
            "and not being used by another application."
        )

    current_date = datetime.now().strftime("%Y-%m-%d")
    marked_today = load_marked_rolls_for_date(current_date, ATTENDANCE_CSV)
    recently_marked_until: dict[str, float] = {}
    current_input_size: tuple[int, int] | None = None

    print("\nWebcam started for attendance marking.")
    print(f"Similarity threshold: {similarity_threshold:.2f}")
    print("Press Q or click the window's X button to quit.\n")

    try:
        while True:
            success, frame = camera.read()
            if not success or frame is None:
                print("Could not read frame from webcam.")
                break

            now_dt = datetime.now()
            today_str = now_dt.strftime("%Y-%m-%d")
            if today_str != current_date:
                current_date = today_str
                marked_today = load_marked_rolls_for_date(current_date, ATTENDANCE_CSV)

            frame_h, frame_w = frame.shape[:2]
            if current_input_size != (frame_w, frame_h):
                detector.setInputSize((frame_w, frame_h))
                current_input_size = (frame_w, frame_h)

            _, faces = detector.detect(frame)
            display_frame = frame.copy()

            if faces is not None and len(faces) > 0:
                now_mono = time.monotonic()

                for face in faces:
                    fw, fh = float(face[2]), float(face[3])
                    if fw <= 0 or fh <= 0:
                        continue

                    aligned = recognizer.alignCrop(frame, face)
                    raw_feat = recognizer.feature(aligned)
                    face_embedding = _normalize_embedding(raw_feat)
                    if face_embedding is None:
                        continue

                    matched, score = match_face(
                        face_embedding,
                        profiles,
                        recognizer,
                        similarity_threshold=similarity_threshold,
                    )

                    if matched is not None:
                        roll_number = matched["roll_number"]
                        name = matched["name"]
                        roll_key = roll_number.strip().lower()

                        newly_marked, status_msg = mark_attendance(
                            roll_number=roll_number,
                            name=name,
                            csv_path=ATTENDANCE_CSV,
                            marked_today=marked_today,
                            now=now_dt,
                        )
                        if newly_marked:
                            recently_marked_until[roll_key] = (
                                now_mono + RECENTLY_MARKED_BANNER_SECONDS
                            )
                            print(
                                f"[{now_dt.strftime('%H:%M:%S')}] Marked Present: "
                                f"{name} ({roll_number}) | Similarity: {score:.2f}"
                            )
                        elif now_mono < recently_marked_until.get(roll_key, 0.0):
                            status_msg = "Marked Present"

                        label = f"{name} ({roll_number}) | Sim: {score:.2f}"
                        _draw_face_box(
                            display_frame,
                            face,
                            label=label,
                            status_text=status_msg,
                            color=(0, 255, 0),
                        )
                    else:
                        label = f"Unknown | Sim: {score:.2f}"
                        _draw_face_box(
                            display_frame,
                            face,
                            label=label,
                            status_text="Not registered / Low confidence",
                            color=(0, 0, 255),
                        )

            _draw_banner(
                display_frame,
                today_str=current_date,
                registered_count=len(profiles),
                marked_count=len(marked_today),
            )
            cv2.imshow(WINDOW_NAME, display_frame)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), ord("Q")):
                break

            if cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
                break

    finally:
        camera.release()
        cv2.destroyAllWindows()

    csv_rel = ATTENDANCE_CSV.relative_to(PROJECT_ROOT)
    print(f"\nAttendance session ended. Records saved in {csv_rel}.")


def main() -> None:
    """Entry point for live face recognition attendance marking."""
    try:
        run_attendance()
    except RuntimeError as exc:
        print(f"\nError: {exc}")
    except KeyboardInterrupt:
        print("\nAttendance stopped by user.")


if __name__ == "__main__":
    main()
