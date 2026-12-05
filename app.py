"""Desktop GUI for the Face Recognition Attendance System.

Designed with a quiet-luxury, warm-ivory editorial aesthetic using standard
Tkinter. Launches existing registration and attendance scripts without altering
their behavior and provides a searchable attendance records viewer.
"""

import csv
from datetime import datetime
from pathlib import Path
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from models_helper import ensure_project_directories


def get_project_root() -> Path:
    """Return the project root path for both source and PyInstaller runs."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


PROJECT_ROOT = get_project_root()
REGISTER_SCRIPT = PROJECT_ROOT / "register.py"
ATTENDANCE_SCRIPT = PROJECT_ROOT / "attendance.py"
STUDENTS_CSV = PROJECT_ROOT / "data" / "students.csv"
ATTENDANCE_CSV = PROJECT_ROOT / "records" / "attendance.csv"

WINDOW_TITLE = "Face Recognition Attendance"
WINDOW_SUBTITLE = "Student Management"
PROCESS_POLL_INTERVAL_MS = 250

# Quiet-luxury palette
PALETTE = {
    "bg": "#F5F1E9",            # Warm ivory canvas
    "surface": "#FAF7F1",       # Elevated parchment card
    "secondary": "#E8E1D5",     # Soft beige secondary surface
    "secondary_hover": "#DFD6C6",
    "border": "#D8CFC0",        # Subtle warm stone hairline
    "text": "#252522",          # Deep charcoal
    "text_muted": "#6E6A61",    # Warm taupe
    "accent": "#A18A60",        # Muted champagne bronze
    "accent_hover": "#8C764E",
    "charcoal_hover": "#3A3934",
    "selection": "#E5DDD0",
}

FONT_DISPLAY = "Georgia"
FONT_UI = "Segoe UI"


def load_attendance_records(
    csv_path: Path = ATTENDANCE_CSV,
) -> tuple[list[dict[str, str]], str | None]:
    """Read attendance rows from records/attendance.csv safely.

    Returns (rows, message), where message is a friendly notice if the file
    is missing, empty, or unreadable.
    """
    if not csv_path.is_file():
        return (
            [],
            "No attendance file found yet. Start an attendance session to log records.",
        )

    if csv_path.stat().st_size == 0:
        return [], "Attendance file is empty. No records to display yet."

    rows: list[dict[str, str]] = []
    try:
        with csv_path.open("r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for raw_row in reader:
                roll = (raw_row.get("roll_number") or "").strip()
                name = (raw_row.get("name") or "").strip()
                date = (raw_row.get("date") or "").strip()
                time_val = (raw_row.get("time") or "").strip()
                status = (raw_row.get("status") or "").strip()
                if any((roll, name, date, time_val, status)):
                    rows.append(
                        {
                            "roll_number": roll,
                            "name": name,
                            "date": date,
                            "time": time_val,
                            "status": status,
                        }
                    )
    except (OSError, csv.Error, UnicodeDecodeError) as exc:
        return [], f"Could not read attendance records: {exc}"

    if not rows:
        return [], "No attendance records found yet. Click Refresh after marking attendance."

    # Show newest records first while preserving original order for ties
    rows.reverse()
    return rows, None


def filter_attendance_records(
    rows: list[dict[str, str]],
    query: str,
) -> list[dict[str, str]]:
    """Filter attendance rows case-insensitively across all visible fields."""
    cleaned = query.strip().lower()
    if not cleaned:
        return list(rows)

    return [
        row
        for row in rows
        if cleaned in row["roll_number"].lower()
        or cleaned in row["name"].lower()
        or cleaned in row["date"].lower()
        or cleaned in row["time"].lower()
        or cleaned in row["status"].lower()
    ]


def load_dashboard_summary(
    students_csv: Path = STUDENTS_CSV,
    attendance_csv: Path = ATTENDANCE_CSV,
    today_str: str | None = None,
) -> dict[str, int | None]:
    """Read accurate student count and today's attendance count from CSV files.

    Returns None for a metric if its source CSV does not exist or cannot be read.
    """
    target_date = today_str or datetime.now().strftime("%Y-%m-%d")

    student_count: int | None = None
    if students_csv.is_file():
        try:
            unique_rolls: set[str] = set()
            with students_csv.open("r", newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    roll = (row.get("roll_number") or "").strip().lower()
                    if roll:
                        unique_rolls.add(roll)
            student_count = len(unique_rolls)
        except (OSError, csv.Error, UnicodeDecodeError):
            student_count = None

    today_attendance: int | None = None
    if attendance_csv.is_file():
        try:
            present_today: set[str] = set()
            with attendance_csv.open("r", newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    row_date = (row.get("date") or "").strip()
                    roll = (row.get("roll_number") or "").strip().lower()
                    status = (row.get("status") or "").strip().lower()
                    if row_date == target_date and roll and status == "present":
                        present_today.add(roll)
            today_attendance = len(present_today)
        except (OSError, csv.Error, UnicodeDecodeError):
            today_attendance = None

    return {
        "student_count": student_count,
        "today_attendance": today_attendance,
    }


def build_script_command(script_path: Path) -> list[str]:
    """Build the command to run a project script with the current Python."""
    if getattr(sys, "frozen", False):
        return [sys.executable, "--run-script", script_path.stem]
    return [sys.executable, str(script_path)]


def _draw_rounded_rect(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    radius: float,
    **kwargs,
) -> int:
    """Draw a smooth rounded rectangle on a Tkinter Canvas."""
    r = min(radius, (x2 - x1) / 2, (y2 - y1) / 2)
    points = [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=24, **kwargs)


def _draw_thin_icon(
    canvas: tk.Canvas,
    icon_name: str,
    cx: float,
    cy: float,
    color: str,
) -> None:
    """Draw minimal thin-line icons directly on a Canvas."""
    if icon_name == "scan":
        # Subtle viewfinder brackets + center dot
        s = 7
        b = 4
        for sx, sy, dx, dy in (
            (-1, -1, 1, 1),
            (1, -1, -1, 1),
            (-1, 1, 1, -1),
            (1, 1, -1, -1),
        ):
            px, py = cx + sx * s, cy + sy * s
            canvas.create_line(px, py, px + dx * b, py, fill=color, width=1.4)
            canvas.create_line(px, py, px, py + dy * b, fill=color, width=1.4)
        canvas.create_oval(cx - 2.5, cy - 2.5, cx + 2.5, cy + 2.5, outline=color, width=1.3)
    elif icon_name == "user_plus":
        # Minimal head + shoulder arc + small plus
        canvas.create_oval(cx - 4.5, cy - 6.5, cx + 1.5, cy - 0.5, outline=color, width=1.4)
        canvas.create_arc(
            cx - 7, cy + 0.5, cx + 4, cy + 10,
            start=0, extent=180, style=tk.ARC, outline=color, width=1.4,
        )
        canvas.create_line(cx + 5, cy - 2, cx + 9, cy - 2, fill=color, width=1.4)
        canvas.create_line(cx + 7, cy - 4, cx + 7, cy, fill=color, width=1.4)
    elif icon_name == "ledger":
        # Minimal document/ledger lines
        canvas.create_rectangle(cx - 6, cy - 7, cx + 6, cy + 7, outline=color, width=1.4)
        canvas.create_line(cx - 3.5, cy - 3, cx + 3.5, cy - 3, fill=color, width=1.2)
        canvas.create_line(cx - 3.5, cy, cx + 3.5, cy, fill=color, width=1.2)
        canvas.create_line(cx - 3.5, cy + 3, cx + 1.5, cy + 3, fill=color, width=1.2)
    elif icon_name == "refresh":
        # Minimal circular refresh arc + tiny arrowhead
        canvas.create_arc(
            cx - 5.5, cy - 5.5, cx + 5.5, cy + 5.5,
            start=35, extent=290, style=tk.ARC, outline=color, width=1.4,
        )
        canvas.create_line(cx + 4.5, cy - 5, cx + 4.5, cy - 1.5, fill=color, width=1.4)
        canvas.create_line(cx + 4.5, cy - 1.5, cx + 1.5, cy - 1.5, fill=color, width=1.4)


class RoundedButton(tk.Canvas):
    """Minimalist rounded-corner button with optional thin-line icon."""

    def __init__(
        self,
        parent: tk.Misc,
        text: str,
        command: Callable[[], None],
        bg_color: str,
        hover_color: str,
        fg_color: str,
        border_color: str = "",
        icon: str | None = None,
        icon_color: str | None = None,
        height: int = 46,
        radius: int = 10,
        font: tuple = (FONT_UI, 10, "bold"),
        parent_bg: str = PALETTE["surface"],
        align: str = "center",
    ) -> None:
        super().__init__(
            parent,
            height=height,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
            takefocus=True,
        )
        self.text = text
        self.command = command
        self.bg_color = bg_color
        self.hover_color = hover_color
        self.fg_color = fg_color
        self.border_color = border_color or bg_color
        self.icon = icon
        self.icon_color = icon_color or fg_color
        self.radius = radius
        self.font = font
        self.align = align
        self._hovered = False

        self.bind("<Configure>", lambda _e: self._redraw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonRelease-1>", self._on_click)
        self.bind("<Return>", lambda _e: self.command())
        self.bind("<space>", lambda _e: self.command())

    def _on_enter(self, _event: tk.Event) -> None:
        self._hovered = True
        self._redraw()

    def _on_leave(self, _event: tk.Event) -> None:
        self._hovered = False
        self._redraw()

    def _on_click(self, event: tk.Event) -> None:
        w = self.winfo_width()
        h = self.winfo_height()
        if 0 <= event.x <= w and 0 <= event.y <= h:
            self.command()

    def _redraw(self) -> None:
        self.delete("all")
        w = max(self.winfo_width(), 40)
        h = max(self.winfo_height(), 28)
        fill = self.hover_color if self._hovered else self.bg_color

        _draw_rounded_rect(
            self,
            1,
            1,
            w - 2,
            h - 2,
            radius=self.radius,
            fill=fill,
            outline=self.border_color,
            width=1,
        )

        cy = h / 2
        if self.align == "left":
            if self.icon:
                _draw_thin_icon(self, self.icon, 24, cy, self.icon_color)
                text_x = 44
            else:
                text_x = 18
            self.create_text(
                text_x,
                cy,
                text=self.text,
                fill=self.fg_color,
                font=self.font,
                anchor="w",
            )
        else:
            if self.icon:
                # Center icon + text together visually
                text_offset = max(len(self.text) * 3.4, 24)
                icon_x = max(24, w / 2 - text_offset - 12)
                _draw_thin_icon(self, self.icon, icon_x, cy, self.icon_color)
                self.create_text(
                    w / 2 + 10,
                    cy,
                    text=self.text,
                    fill=self.fg_color,
                    font=self.font,
                    anchor="center",
                )
            else:
                self.create_text(
                    w / 2,
                    cy,
                    text=self.text,
                    fill=self.fg_color,
                    font=self.font,
                    anchor="center",
                )


class AttendanceRecordsWindow:
    """Secondary window displaying records/attendance.csv with search & empty state."""

    def __init__(self, parent: tk.Tk, csv_path: Path = ATTENDANCE_CSV) -> None:
        self.parent = parent
        self.csv_path = csv_path
        self.all_rows: list[dict[str, str]] = []
        self.empty_notice: str | None = None

        self.window = tk.Toplevel(parent)
        self.window.title("Attendance Records")
        self.window.geometry("820x500")
        self.window.minsize(660, 380)
        self.window.configure(bg=PALETTE["bg"])

        self.info_var = tk.StringVar(value="")
        self.search_var = tk.StringVar(value="")
        self.empty_title_var = tk.StringVar(value="No attendance records")
        self.empty_body_var = tk.StringVar(value="")

        self._build_ui()
        self.search_var.trace_add("write", lambda *_args: self._apply_filter())
        self.refresh_records()

    def _build_ui(self) -> None:
        container = tk.Frame(self.window, bg=PALETTE["bg"], padx=28, pady=24)
        container.pack(fill=tk.BOTH, expand=True)

        # Header row
        header_frame = tk.Frame(container, bg=PALETTE["bg"])
        header_frame.pack(fill=tk.X, pady=(0, 14))

        title_frame = tk.Frame(header_frame, bg=PALETTE["bg"])
        title_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)

        tk.Label(
            title_frame,
            text="Attendance Records",
            font=(FONT_DISPLAY, 17),
            fg=PALETTE["text"],
            bg=PALETTE["bg"],
        ).pack(anchor="w")

        tk.Label(
            title_frame,
            textvariable=self.info_var,
            font=(FONT_UI, 9),
            fg=PALETTE["text_muted"],
            bg=PALETTE["bg"],
        ).pack(anchor="w", pady=(3, 0))

        btn_frame = tk.Frame(header_frame, bg=PALETTE["bg"])
        btn_frame.pack(side=tk.RIGHT, anchor="n")

        self.refresh_btn = RoundedButton(
            btn_frame,
            text="Refresh",
            command=self.refresh_records,
            bg_color=PALETTE["secondary"],
            hover_color=PALETTE["secondary_hover"],
            fg_color=PALETTE["text"],
            border_color=PALETTE["border"],
            icon="refresh",
            icon_color=PALETTE["accent"],
            height=36,
            radius=8,
            font=(FONT_UI, 9, "bold"),
            parent_bg=PALETTE["bg"],
        )
        self.refresh_btn.configure(width=108)
        self.refresh_btn.pack(side=tk.LEFT, padx=(0, 8))

        close_btn = RoundedButton(
            btn_frame,
            text="Close",
            command=self.window.destroy,
            bg_color=PALETTE["surface"],
            hover_color=PALETTE["secondary"],
            fg_color=PALETTE["text_muted"],
            border_color=PALETTE["border"],
            height=36,
            radius=8,
            font=(FONT_UI, 9),
            parent_bg=PALETTE["bg"],
        )
        close_btn.configure(width=78)
        close_btn.pack(side=tk.LEFT)

        # Search bar
        search_outer = tk.Frame(
            container,
            bg=PALETTE["surface"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            padx=12,
            pady=7,
        )
        search_outer.pack(fill=tk.X, pady=(0, 14))

        tk.Label(
            search_outer,
            text="Filter",
            font=(FONT_UI, 9, "bold"),
            fg=PALETTE["accent"],
            bg=PALETTE["surface"],
        ).pack(side=tk.LEFT, padx=(0, 10))

        self.search_entry = tk.Entry(
            search_outer,
            textvariable=self.search_var,
            font=(FONT_UI, 10),
            fg=PALETTE["text"],
            bg=PALETTE["surface"],
            insertbackground=PALETTE["text"],
            relief=tk.FLAT,
            bd=0,
        )
        self.search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.clear_btn = tk.Label(
            search_outer,
            text="Clear",
            font=(FONT_UI, 9),
            fg=PALETTE["text_muted"],
            bg=PALETTE["surface"],
            cursor="hand2",
            padx=6,
        )
        self.clear_btn.bind("<Button-1>", lambda _e: self.search_var.set(""))
        self.clear_btn.bind(
            "<Enter>", lambda _e: self.clear_btn.configure(fg=PALETTE["text"])
        )
        self.clear_btn.bind(
            "<Leave>", lambda _e: self.clear_btn.configure(fg=PALETTE["text_muted"])
        )
        self.clear_btn.pack(side=tk.RIGHT)

        # Main table surface
        self.table_card = tk.Frame(
            container,
            bg=PALETTE["surface"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
        )
        self.table_card.pack(fill=tk.BOTH, expand=True)

        style = ttk.Style(self.window)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure(
            "Luxury.Treeview",
            font=(FONT_UI, 10),
            rowheight=32,
            background=PALETTE["surface"],
            fieldbackground=PALETTE["surface"],
            foreground=PALETTE["text"],
            borderwidth=0,
            relief="flat",
        )
        style.map(
            "Luxury.Treeview",
            background=[("selected", PALETTE["selection"])],
            foreground=[("selected", PALETTE["text"])],
        )
        style.configure(
            "Luxury.Treeview.Heading",
            font=(FONT_UI, 9, "bold"),
            background=PALETTE["secondary"],
            foreground=PALETTE["text"],
            borderwidth=0,
            relief="flat",
            padding=(8, 8),
        )
        style.map(
            "Luxury.Treeview.Heading",
            background=[("active", PALETTE["secondary_hover"])],
        )

        self.tree_frame = tk.Frame(self.table_card, bg=PALETTE["surface"])
        self.tree_frame.pack(fill=tk.BOTH, expand=True)

        columns = ("roll_number", "name", "date", "time", "status")
        self.tree = ttk.Treeview(
            self.tree_frame,
            columns=columns,
            show="headings",
            style="Luxury.Treeview",
        )

        headings = {
            "roll_number": ("Roll Number", 115, tk.CENTER),
            "name": ("Name", 240, tk.W),
            "date": ("Date", 125, tk.CENTER),
            "time": ("Time", 110, tk.CENTER),
            "status": ("Status", 110, tk.CENTER),
        }
        for col, (label, width, anchor) in headings.items():
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, minwidth=80, anchor=anchor)

        self.tree.tag_configure("even", background=PALETTE["surface"])
        self.tree.tag_configure("odd", background=PALETTE["bg"])

        y_scroll = ttk.Scrollbar(
            self.tree_frame, orient=tk.VERTICAL, command=self.tree.yview
        )
        x_scroll = ttk.Scrollbar(
            self.tree_frame, orient=tk.HORIZONTAL, command=self.tree.xview
        )
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")

        self.tree_frame.grid_rowconfigure(0, weight=1)
        self.tree_frame.grid_columnconfigure(0, weight=1)

        # Empty-state panel (shown inside table_card when there are 0 visible rows)
        self.empty_frame = tk.Frame(self.table_card, bg=PALETTE["surface"], padx=32, pady=40)

        empty_icon = tk.Canvas(
            self.empty_frame,
            width=44,
            height=44,
            bg=PALETTE["surface"],
            highlightthickness=0,
        )
        _draw_thin_icon(empty_icon, "ledger", 22, 22, PALETTE["accent"])
        empty_icon.pack(pady=(0, 12))

        tk.Label(
            self.empty_frame,
            textvariable=self.empty_title_var,
            font=(FONT_DISPLAY, 13),
            fg=PALETTE["text"],
            bg=PALETTE["surface"],
        ).pack(pady=(0, 6))

        tk.Label(
            self.empty_frame,
            textvariable=self.empty_body_var,
            font=(FONT_UI, 9),
            fg=PALETTE["text_muted"],
            bg=PALETTE["surface"],
            wraplength=420,
            justify=tk.CENTER,
        ).pack()

    def _show_empty_state(self, title: str, body: str) -> None:
        self.empty_title_var.set(title)
        self.empty_body_var.set(body)
        self.tree_frame.pack_forget()
        self.empty_frame.pack(fill=tk.BOTH, expand=True)

    def _show_table_state(self) -> None:
        self.empty_frame.pack_forget()
        self.tree_frame.pack(fill=tk.BOTH, expand=True)

    def _apply_filter(self) -> None:
        for item_id in self.tree.get_children():
            self.tree.delete(item_id)

        query = self.search_var.get()
        if not self.all_rows:
            self.info_var.set(self.empty_notice or "No attendance records found.")
            self._show_empty_state(
                "No Attendance Records Yet",
                self.empty_notice
                or "Attendance records will appear here once sessions are recorded.",
            )
            return

        filtered = filter_attendance_records(self.all_rows, query)
        if not filtered:
            self.info_var.set(f"0 of {len(self.all_rows)} records match '{query.strip()}'")
            self._show_empty_state(
                "No Matching Records",
                "Try searching a different name, roll number, or date (YYYY-MM-DD).",
            )
            return

        self._show_table_state()
        for index, row in enumerate(filtered):
            tag = "even" if index % 2 == 0 else "odd"
            self.tree.insert(
                "",
                tk.END,
                values=(
                    row["roll_number"],
                    row["name"],
                    row["date"],
                    row["time"],
                    row["status"],
                ),
                tags=(tag,),
            )

        if query.strip():
            self.info_var.set(
                f"Showing {len(filtered)} of {len(self.all_rows)} records (newest first)"
            )
        else:
            self.info_var.set(
                f"Total records: {len(self.all_rows)} (showing newest first)"
            )

    def refresh_records(self) -> None:
        """Reload rows from records/attendance.csv into the Treeview table."""
        self.all_rows, self.empty_notice = load_attendance_records(self.csv_path)
        self._apply_filter()

    def focus(self) -> None:
        """Bring this window to the front and refresh its contents."""
        self.refresh_records()
        self.window.deiconify()
        self.window.lift()
        self.window.focus_force()

    def is_open(self) -> bool:
        """Return True if the records window still exists."""
        return bool(self.window.winfo_exists())


class AttendanceApp:
    """Main Tkinter desktop dashboard with a quiet-luxury editorial design."""

    def __init__(
        self,
        root: tk.Tk,
        students_csv: Path = STUDENTS_CSV,
        attendance_csv: Path = ATTENDANCE_CSV,
    ) -> None:
        self.root = root
        self.students_csv = students_csv
        self.attendance_csv = attendance_csv

        self.root.title(WINDOW_TITLE)
        self.root.geometry("560x620")
        self.root.minsize(500, 580)
        self.root.configure(bg=PALETTE["bg"])
        self.root.protocol("WM_DELETE_WINDOW", self.exit_app)

        self.active_process: subprocess.Popen | None = None
        self.active_task_label: str | None = None
        self.records_window: AttendanceRecordsWindow | None = None

        self.status_var = tk.StringVar(value="Ready")
        self.student_count_var = tk.StringVar(value="—")
        self.today_count_var = tk.StringVar(value="—")
        self.today_date_var = tk.StringVar(
            value=datetime.now().strftime("%b %d, %Y")
        )

        ensure_project_directories()
        self._build_ui()
        self.refresh_summary()
        self._center_window(560, 620)

    def _center_window(self, width: int, height: int) -> None:
        self.root.update_idletasks()
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _draw_brand_mark(self, canvas: tk.Canvas) -> None:
        """Draw a minimal, thin-line face-recognition viewfinder emblem."""
        bronze = PALETTE["accent"]
        charcoal = PALETTE["text"]

        # Subtle corner brackets
        for x1, y1, x2, y2, x3, y3 in (
            (6, 14, 6, 6, 14, 6),
            (30, 6, 38, 6, 38, 14),
            (6, 30, 6, 38, 14, 38),
            (30, 38, 38, 38, 38, 30),
        ):
            canvas.create_line(x1, y1, x2, y2, x3, y3, fill=bronze, width=1.6)

        # Minimal face contour inside the frame
        canvas.create_oval(14, 12, 30, 31, outline=charcoal, width=1.4)
        canvas.create_line(19, 20, 19, 21.5, fill=charcoal, width=1.5)
        canvas.create_line(25, 20, 25, 21.5, fill=charcoal, width=1.5)
        canvas.create_arc(
            18, 22, 26, 27, start=200, extent=140, style=tk.ARC, outline=bronze, width=1.3
        )

    def _build_ui(self) -> None:
        outer = tk.Frame(self.root, bg=PALETTE["bg"], padx=38, pady=32)
        outer.pack(fill=tk.BOTH, expand=True)

        # Header with minimal face-recognition mark
        header = tk.Frame(outer, bg=PALETTE["bg"])
        header.pack(fill=tk.X, pady=(0, 20))

        mark = tk.Canvas(
            header,
            width=44,
            height=44,
            bg=PALETTE["bg"],
            highlightthickness=0,
        )
        self._draw_brand_mark(mark)
        mark.pack(pady=(0, 10))

        tk.Label(
            header,
            text=WINDOW_TITLE,
            font=(FONT_DISPLAY, 20),
            fg=PALETTE["text"],
            bg=PALETTE["bg"],
        ).pack()

        tk.Label(
            header,
            text=WINDOW_SUBTITLE.upper(),
            font=(FONT_UI, 9, "bold"),
            fg=PALETTE["accent"],
            bg=PALETTE["bg"],
        ).pack(pady=(6, 0))

        # Subtle bronze hairline divider
        tk.Frame(outer, bg=PALETTE["border"], height=1).pack(fill=tk.X, pady=(0, 22))

        # Compact overview bar (real CSV metrics only)
        overview = tk.Frame(
            outer,
            bg=PALETTE["surface"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            pady=14,
        )
        overview.pack(fill=tk.X, pady=(0, 24))
        overview.grid_columnconfigure(0, weight=1)
        overview.grid_columnconfigure(1, weight=0)
        overview.grid_columnconfigure(2, weight=1)

        left_stat = tk.Frame(overview, bg=PALETTE["surface"], padx=18)
        left_stat.grid(row=0, column=0, sticky="nsew")

        tk.Label(
            left_stat,
            text="REGISTERED STUDENTS",
            font=(FONT_UI, 8, "bold"),
            fg=PALETTE["text_muted"],
            bg=PALETTE["surface"],
        ).pack(anchor="w")

        tk.Label(
            left_stat,
            textvariable=self.student_count_var,
            font=(FONT_DISPLAY, 18),
            fg=PALETTE["text"],
            bg=PALETTE["surface"],
        ).pack(anchor="w", pady=(3, 0))

        tk.Frame(overview, bg=PALETTE["border"], width=1).grid(
            row=0, column=1, sticky="ns", pady=4
        )

        right_stat = tk.Frame(overview, bg=PALETTE["surface"], padx=18)
        right_stat.grid(row=0, column=2, sticky="nsew")

        today_header = tk.Frame(right_stat, bg=PALETTE["surface"])
        today_header.pack(fill=tk.X)

        tk.Label(
            today_header,
            text="TODAY'S ATTENDANCE",
            font=(FONT_UI, 8, "bold"),
            fg=PALETTE["text_muted"],
            bg=PALETTE["surface"],
        ).pack(side=tk.LEFT)

        tk.Label(
            today_header,
            textvariable=self.today_date_var,
            font=(FONT_UI, 8),
            fg=PALETTE["accent"],
            bg=PALETTE["surface"],
        ).pack(side=tk.RIGHT)

        tk.Label(
            right_stat,
            textvariable=self.today_count_var,
            font=(FONT_DISPLAY, 18),
            fg=PALETTE["text"],
            bg=PALETTE["surface"],
        ).pack(anchor="w", pady=(3, 0))

        # Primary & secondary actions
        actions_frame = tk.Frame(outer, bg=PALETTE["bg"])
        actions_frame.pack(fill=tk.X)

        self.start_btn = RoundedButton(
            actions_frame,
            text="Start Attendance",
            command=self.launch_attendance,
            bg_color=PALETTE["text"],
            hover_color=PALETTE["charcoal_hover"],
            fg_color=PALETTE["bg"],
            border_color=PALETTE["text"],
            icon="scan",
            icon_color=PALETTE["accent"],
            height=50,
            radius=10,
            font=(FONT_UI, 11, "bold"),
            parent_bg=PALETTE["bg"],
        )
        self.start_btn.pack(fill=tk.X, pady=(0, 12))

        self.register_btn = RoundedButton(
            actions_frame,
            text="Register Student",
            command=self.launch_registration,
            bg_color=PALETTE["secondary"],
            hover_color=PALETTE["secondary_hover"],
            fg_color=PALETTE["text"],
            border_color=PALETTE["border"],
            icon="user_plus",
            icon_color=PALETTE["accent"],
            height=46,
            radius=10,
            font=(FONT_UI, 10, "bold"),
            parent_bg=PALETTE["bg"],
        )
        self.register_btn.pack(fill=tk.X, pady=(0, 22))

        # Attendance Records section
        records_section = tk.Frame(
            outer,
            bg=PALETTE["surface"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            padx=18,
            pady=16,
        )
        records_section.pack(fill=tk.X)

        records_top = tk.Frame(records_section, bg=PALETTE["surface"])
        records_top.pack(fill=tk.X, pady=(0, 10))

        tk.Label(
            records_top,
            text="ATTENDANCE RECORDS",
            font=(FONT_UI, 8, "bold"),
            fg=PALETTE["text_muted"],
            bg=PALETTE["surface"],
        ).pack(side=tk.LEFT)

        tk.Label(
            records_top,
            text="records/attendance.csv",
            font=(FONT_UI, 8),
            fg=PALETTE["text_muted"],
            bg=PALETTE["surface"],
        ).pack(side=tk.RIGHT)

        self.records_btn = RoundedButton(
            records_section,
            text="View Attendance Records",
            command=self.open_records_window,
            bg_color=PALETTE["bg"],
            hover_color=PALETTE["secondary"],
            fg_color=PALETTE["text"],
            border_color=PALETTE["border"],
            icon="ledger",
            icon_color=PALETTE["accent"],
            height=42,
            radius=9,
            font=(FONT_UI, 10),
            parent_bg=PALETTE["surface"],
            align="left",
        )
        self.records_btn.pack(fill=tk.X)

        # Footer: calm status + understated Exit button
        footer = tk.Frame(outer, bg=PALETTE["bg"])
        footer.pack(fill=tk.X, side=tk.BOTTOM, pady=(18, 0))

        status_dot = tk.Canvas(
            footer, width=10, height=10, bg=PALETTE["bg"], highlightthickness=0
        )
        status_dot.create_oval(2, 2, 8, 8, fill=PALETTE["accent"], outline="")
        status_dot.pack(side=tk.LEFT, padx=(0, 6))

        tk.Label(
            footer,
            textvariable=self.status_var,
            font=(FONT_UI, 9),
            fg=PALETTE["text_muted"],
            bg=PALETTE["bg"],
        ).pack(side=tk.LEFT)

        self.exit_btn = RoundedButton(
            footer,
            text="Exit",
            command=self.exit_app,
            bg_color=PALETTE["bg"],
            hover_color=PALETTE["secondary"],
            fg_color=PALETTE["text_muted"],
            border_color=PALETTE["border"],
            height=32,
            radius=8,
            font=(FONT_UI, 9),
            parent_bg=PALETTE["bg"],
        )
        self.exit_btn.configure(width=76)
        self.exit_btn.pack(side=tk.RIGHT)

    def refresh_summary(self) -> None:
        """Refresh student count and today's attendance from CSV files."""
        summary = load_dashboard_summary(self.students_csv, self.attendance_csv)
        students = summary["student_count"]
        today = summary["today_attendance"]

        self.student_count_var.set("—" if students is None else str(students))
        self.today_count_var.set("—" if today is None else str(today))
        self.today_date_var.set(datetime.now().strftime("%b %d, %Y"))

    def _launch_script(self, script_path: Path, task_label: str) -> None:
        """Launch register.py or attendance.py without blocking the GUI."""
        if self.active_process is not None and self.active_process.poll() is None:
            messagebox.showinfo(
                "Session Active",
                f"{self.active_task_label} is already running.\n"
                "Please close the active window before starting another session.",
                parent=self.root,
            )
            return

        if not getattr(sys, "frozen", False) and not script_path.is_file():
            messagebox.showerror(
                "File Not Found",
                f"Could not find {script_path.name} in:\n{PROJECT_ROOT}",
                parent=self.root,
            )
            return

        command = build_script_command(script_path)
        popen_kwargs: dict = {"cwd": str(PROJECT_ROOT)}

        # Open a dedicated console on Windows so register.py input() works reliably
        # even if the GUI was started without an attached terminal.
        if sys.platform == "win32" and hasattr(subprocess, "CREATE_NEW_CONSOLE"):
            popen_kwargs["creationflags"] = subprocess.CREATE_NEW_CONSOLE

        try:
            self.active_process = subprocess.Popen(command, **popen_kwargs)
            self.active_task_label = task_label
            self.status_var.set(f"Running {task_label}...")
            self.root.after(PROCESS_POLL_INTERVAL_MS, self._poll_active_process)
        except OSError as exc:
            self.active_process = None
            self.active_task_label = None
            self.status_var.set("Launch failed")
            messagebox.showerror(
                "Launch Error",
                f"Failed to start {task_label}:\n{exc}",
                parent=self.root,
            )

    def _poll_active_process(self) -> None:
        """Check whether the launched script has finished and update the UI."""
        if self.active_process is None:
            return

        return_code = self.active_process.poll()
        if return_code is None:
            self.root.after(PROCESS_POLL_INTERVAL_MS, self._poll_active_process)
            return

        task_label = self.active_task_label or "Task"
        self.active_process = None
        self.active_task_label = None

        if return_code == 0:
            self.status_var.set(f"{task_label} completed")
        else:
            self.status_var.set(f"{task_label} exited (code {return_code})")
            messagebox.showwarning(
                "Session Ended",
                f"{task_label} closed with exit code {return_code}.",
                parent=self.root,
            )

        self.refresh_summary()
        if self.records_window is not None and self.records_window.is_open():
            self.records_window.refresh_records()

    def launch_registration(self) -> None:
        """Launch register.py in a separate process."""
        self._launch_script(REGISTER_SCRIPT, "Register Student")

    def launch_attendance(self) -> None:
        """Launch attendance.py in a separate process."""
        self._launch_script(ATTENDANCE_SCRIPT, "Start Attendance")

    def open_records_window(self) -> None:
        """Open or focus the Attendance Records window."""
        if self.records_window is not None and self.records_window.is_open():
            self.records_window.focus()
            return

        self.records_window = AttendanceRecordsWindow(self.root, self.attendance_csv)

    def exit_app(self) -> None:
        """Close the desktop GUI cleanly."""
        if self.active_process is not None and self.active_process.poll() is None:
            should_close = messagebox.askyesno(
                "Exit Application",
                f"{self.active_task_label} is still running.\n"
                "Close the main window anyway?",
                parent=self.root,
            )
            if not should_close:
                return

        self.root.destroy()


def main() -> None:
    """Start the Tkinter desktop GUI."""
    if getattr(sys, "frozen", False) and len(sys.argv) >= 3 and sys.argv[1] == "--run-script":
        target = sys.argv[2]
        if target == "register":
            import register

            register.main()
            return
        if target == "attendance":
            import attendance

            attendance.main()
            return

    root = tk.Tk()
    AttendanceApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
