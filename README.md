# Face Recognition Attendance System

A beginner-friendly Python project using OpenCV (`cv2.FaceDetectorYN` + `cv2.FaceRecognizerSF`) and NumPy.

Currently implemented:
- Webcam check (`main.py`)
- Automatic student registration (`register.py`)
- Official OpenCV Zoo model management (`models_helper.py`)

## Project Structure

```text
attendance/
├── main.py                 # Existing webcam test
├── register.py             # Student registration script
├── models_helper.py        # Paths and OpenCV Zoo model downloader/loader
├── models/
│   ├── face_detection_yunet_2023mar.onnx      # YuNet face detector
│   └── face_recognition_sface_2021dec.onnx    # SFace recognizer (prepared for attendance)
├── data/
│   ├── students.csv        # Registered students (roll_number,name)
│   └── known_faces/        # Saved face crops organized by roll number
│       └── <roll_number>/
│           ├── face_001.jpg
│           └── ...
└── records/                # Reserved for attendance logs
```

## Prerequisites

- Python 3.13 configured via `uv` (`.venv` already set up)
- OpenCV and NumPy installed in `.venv`

## How to Run

### 1. Test your webcam (optional)

```powershell
uv run python main.py
```

Press `Q` or click the window close (`X`) button to exit.

### 2. Register a student

```powershell
uv run python register.py
```

1. Enter the student's **name** and **roll number** in the terminal when prompted.
   - Empty values and duplicate roll numbers are rejected.
2. Your webcam window will open automatically.
3. Look directly at the camera:
   - A green box is drawn around your detected face.
   - Up to **20 face samples** are captured automatically at short intervals (no need to press Space).
   - The window shows `Samples: X/20` and helpful on-screen prompts (such as `Move closer to the camera`).
4. Once 20 samples are captured, the window closes automatically and the student is saved to `data/students.csv` with face images in `data/known_faces/<roll_number>/`.
5. To cancel early, press `Q`/`q` or click the window's `X` button. Any incomplete samples from a cancelled registration are removed automatically.

### 3. Verify or re-download models (if ever needed)

Both official OpenCV Zoo models are already placed in `models/`. If either file is deleted, running `register.py` (or the command below) downloads them automatically from `opencv/opencv_zoo`:

```powershell
uv run python models_helper.py
```
