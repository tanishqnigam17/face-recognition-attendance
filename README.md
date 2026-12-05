# Face Recognition Attendance System

A beginner-friendly Python desktop project using OpenCV (`cv2.FaceDetectorYN` + `cv2.FaceRecognizerSF`), NumPy, and Tkinter.

## Features

- **Desktop GUI Dashboard (`app.py`)** — simple Tkinter interface to register students, take attendance, and view attendance logs.
- **Automatic Student Registration (`register.py`)** — detects faces using YuNet and automatically saves 20 cropped face samples per student.
- **Live Face Recognition & Attendance (`attendance.py`)** — recognizes registered students using SFace cosine similarity and logs attendance once per student per day.
- **Automatic Model & Folder Setup (`models_helper.py`)** — automatically creates local folders (`data/`, `data/known_faces/`, `records/`, `models/`) and downloads the official OpenCV Zoo ONNX models if missing.
- **Webcam Test (`main.py`)** — quick standalone camera check.

## Project Structure

```text
attendance/
├── app.py                  # Tkinter desktop GUI dashboard
├── register.py             # Student registration script
├── attendance.py           # Live face recognition & attendance marking
├── models_helper.py        # Paths and OpenCV Zoo model downloader/loader
├── main.py                 # Standalone webcam test
├── pyproject.toml          # Project metadata & dependencies (uv)
├── uv.lock                 # Locked dependency versions (uv)
├── requirements.txt        # Dependency list for pip users
├── setup.bat               # One-click Windows setup script (uv + models)
├── .python-version         # Target Python version (3.13)
├── models/                 # Downloaded ONNX models (ignored by Git)
│   ├── face_detection_yunet_2023mar.onnx
│   └── face_recognition_sface_2021dec.onnx
├── data/                   # Student CSV and face crops (ignored by Git)
│   ├── students.csv
│   └── known_faces/
│       └── <roll_number>/
│           ├── face_001.jpg
│           └── ...
└── records/                # Daily attendance logs (ignored by Git)
    └── attendance.csv
```

> **Privacy note:** `.gitignore` excludes `data/`, `records/`, `models/`, and `.venv/` so personal face images, student lists, and attendance logs are never uploaded to GitHub.

---

## Setup Guide for New Developers

### 1. Install Python (3.13 or newer)

- Download Python 3.13+ from [python.org](https://www.python.org/downloads/) (on Windows, check **"Add python.exe to PATH"** during installation).
- Verify installation in a terminal:
  ```powershell
  python --version
  ```

### 2. Install `uv` (Recommended)

`uv` manages Python versions and virtual environments cleanly using `pyproject.toml` and `uv.lock`.

- **Windows (PowerShell):**
  ```powershell
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```
- **macOS / Linux:**
  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```
- Restart your terminal and verify:
  ```powershell
  uv --version
  ```

### 3. Clone the Repository

```powershell
git clone <your-repository-url>
cd attendance
```

### 4. Install Dependencies & Download Models

#### Option A: Windows one-step setup (`setup.bat`)

Run the included setup script in Command Prompt or PowerShell:

```powershell
.\setup.bat
```

This runs `uv sync` and `uv run python models_helper.py` to create `.venv`, install dependencies, create local folders (`data/`, `data/known_faces/`, `records/`, `models/`), and download the official OpenCV Zoo YuNet and SFace models.

#### Option B: Manual `uv` setup (Windows / macOS / Linux)

```powershell
uv sync
uv run python models_helper.py
```

*(Note: Even if you skip `models_helper.py`, running `register.py` or `attendance.py` will automatically create the required folders and download any missing ONNX models.)*

### 5. Launch the App

```powershell
uv run python app.py
```

---

## Optional: Setup with `pip` (`requirements.txt`)

If you prefer standard `pip` instead of `uv`:

1. Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
   *(On macOS/Linux: `source .venv/bin/activate`)*
2. Install required packages:
   ```powershell
   pip install -r requirements.txt
   ```
3. Download models and verify folders:
   ```powershell
   python models_helper.py
   ```
4. Launch the desktop GUI:
   ```powershell
   python app.py
   ```

---

## Using the Application

### Desktop GUI (`app.py`)

- **Register Student** — launches `register.py` to add a new student and capture 20 face samples.
- **Start Attendance** — launches `attendance.py` for live face recognition and daily attendance marking.
- **View Attendance Records** — displays `records/attendance.csv` in a table with a **Refresh** button.
- **Exit** — closes the application cleanly.

### Command-Line Scripts (Optional)

- **Webcam check:** `uv run python main.py`
- **Register a student:** `uv run python register.py`
- **Take attendance:** `uv run python attendance.py`
- **Verify/download models:** `uv run python models_helper.py`

Press `Q` or click the window close (`X`) button to exit any webcam window.
