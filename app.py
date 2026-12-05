"""Desktop GUI for the Face Recognition Attendance System.

Provides a simple Tkinter dashboard to launch student registration,
start live face recognition attendance, and view saved attendance records.
"""

import csv
from pathlib import Path
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from models_helper import ensure_project_directories


def get_project_root() -> Path:
    """Return the project root path for both source and PyInstaller runs."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


PROJECT_ROOT = get_project_root()
REGISTER_SCRIPT = PROJECT_ROOT / "register.py"
ATTENDANCE_SCRIPT = PROJECT_ROOT / "attendance.py"
ATTENDANCE_CSV = PROJECT_ROOT / "records" / "attendance.csv"

WINDOW_TITLE = "Face Recognition Attendance System"
WINDOW_SUBTITLE = "Student Attendance Management"
PROCESS_POLL_INTERVAL_MS = 250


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
            "No attendance file found yet (records/attendance.csv). "
            "Use 'Start Attendance' to mark attendance.",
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
        return [], "No attendance records found yet. Click Refresh after taking attendance."

    # Show newest records first while preserving original order for ties
    rows.reverse()
    return rows, None


def build_script_command(script_path: Path) -> list[str]:
    """Build the command to run a project script with the current Python."""
    if getattr(sys, "frozen", False):
        # Supports future PyInstaller packaging if a worker dispatcher is added
        return [sys.executable, "--run-script", script_path.stem]
    return [sys.executable, str(script_path)]


class AttendanceRecordsWindow:
    """Secondary window displaying records/attendance.csv in a table."""

    def __init__(self, parent: tk.Tk, csv_path: Path = ATTENDANCE_CSV) -> None:
        self.parent = parent
        self.csv_path = csv_path

        self.window = tk.Toplevel(parent)
        self.window.title("Attendance Records")
        self.window.geometry("760x440")
        self.window.minsize(620, 340)
        self.window.configure(bg="#F4F6F9")

        self.info_var = tk.StringVar(value="")
        self._build_ui()
        self.refresh_records()

    def _build_ui(self) -> None:
        container = tk.Frame(self.window, bg="#F4F6F9", padx=20, pady=18)
        container.pack(fill=tk.BOTH, expand=True)

        # Top header bar with title and action buttons
        header_frame = tk.Frame(container, bg="#F4F6F9")
        header_frame.pack(fill=tk.X, pady=(0, 10))

        title_frame = tk.Frame(header_frame, bg="#F4F6F9")
        title_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)

        tk.Label(
            title_frame,
            text="Attendance Records",
            font=("Segoe UI", 15, "bold"),
            fg="#1E293B",
            bg="#F4F6F9",
        ).pack(anchor="w")

        tk.Label(
            title_frame,
            textvariable=self.info_var,
            font=("Segoe UI", 9),
            fg="#475569",
            bg="#F4F6F9",
        ).pack(anchor="w", pady=(2, 0))

        btn_frame = tk.Frame(header_frame, bg="#F4F6F9")
        btn_frame.pack(side=tk.RIGHT)

        self.refresh_btn = tk.Button(
            btn_frame,
            text="Refresh",
            command=self.refresh_records,
            font=("Segoe UI", 10, "bold"),
            bg="#2563EB",
            fg="#FFFFFF",
            activebackground="#1D4ED8",
            activeforeground="#FFFFFF",
            relief=tk.FLAT,
            cursor="hand2",
            padx=16,
            pady=6,
        )
        self.refresh_btn.pack(side=tk.LEFT, padx=(0, 8))

        close_btn = tk.Button(
            btn_frame,
            text="Close",
            command=self.window.destroy,
            font=("Segoe UI", 10),
            bg="#E2E8F0",
            fg="#1E293B",
            activebackground="#CBD5E1",
            activeforeground="#1E293B",
            relief=tk.FLAT,
            cursor="hand2",
            padx=14,
            pady=6,
        )
        close_btn.pack(side=tk.LEFT)

        # Table container
        table_card = tk.Frame(
            container,
            bg="#FFFFFF",
            highlightthickness=1,
            highlightbackground="#DCE2EC",
        )
        table_card.pack(fill=tk.BOTH, expand=True)

        style = ttk.Style(self.window)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure(
            "Attendance.Treeview",
            font=("Segoe UI", 10),
            rowheight=28,
            background="#FFFFFF",
            fieldbackground="#FFFFFF",
            foreground="#1E293B",
        )
        style.configure(
            "Attendance.Treeview.Heading",
            font=("Segoe UI", 10, "bold"),
            background="#E2E8F0",
            foreground="#1E293B",
            relief="flat",
        )

        columns = ("roll_number", "name", "date", "time", "status")
        self.tree = ttk.Treeview(
            table_card,
            columns=columns,
            show="headings",
            style="Attendance.Treeview",
        )

        headings = {
            "roll_number": ("Roll Number", 110, tk.CENTER),
            "name": ("Name", 220, tk.W),
            "date": ("Date", 120, tk.CENTER),
            "time": ("Time", 110, tk.CENTER),
            "status": ("Status", 100, tk.CENTER),
        }
        for col, (label, width, anchor) in headings.items():
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, minwidth=80, anchor=anchor)

        self.tree.tag_configure("even", background="#FFFFFF")
        self.tree.tag_configure("odd", background="#F8FAFC")

        y_scroll = ttk.Scrollbar(table_card, orient=tk.VERTICAL, command=self.tree.yview)
        x_scroll = ttk.Scrollbar(table_card, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")

        table_card.grid_rowconfigure(0, weight=1)
        table_card.grid_columnconfigure(0, weight=1)

    def refresh_records(self) -> None:
        """Reload rows from records/attendance.csv into the Treeview table."""
        for item_id in self.tree.get_children():
            self.tree.delete(item_id)

        rows, notice = load_attendance_records(self.csv_path)
        for index, row in enumerate(rows):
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

        if notice:
            self.info_var.set(notice)
        else:
            self.info_var.set(f"Total records: {len(rows)} (showing newest first)")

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
    """Main Tkinter desktop dashboard for the attendance system."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(WINDOW_TITLE)
        self.root.geometry("520x500")
        self.root.minsize(460, 460)
        self.root.configure(bg="#F4F6F9")
        self.root.protocol("WM_DELETE_WINDOW", self.exit_app)

        self.active_process: subprocess.Popen | None = None
        self.active_task_label: str | None = None
        self.records_window: AttendanceRecordsWindow | None = None
        self.status_var = tk.StringVar(value="Status: Ready")

        ensure_project_directories()
        self._build_ui()
        self._center_window(520, 500)

    def _center_window(self, width: int, height: int) -> None:
        self.root.update_idletasks()
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _add_hover_effect(
        self,
        button: tk.Button,
        normal_bg: str,
        hover_bg: str,
    ) -> None:
        button.bind("<Enter>", lambda _e: button.configure(bg=hover_bg))
        button.bind("<Leave>", lambda _e: button.configure(bg=normal_bg))

    def _build_ui(self) -> None:
        outer = tk.Frame(self.root, bg="#F4F6F9", padx=28, pady=24)
        outer.pack(fill=tk.BOTH, expand=True)

        # Card panel
        card = tk.Frame(
            outer,
            bg="#FFFFFF",
            padx=28,
            pady=26,
            highlightthickness=1,
            highlightbackground="#DCE2EC",
        )
        card.pack(fill=tk.BOTH, expand=True)

        # Title and subtitle
        tk.Label(
            card,
            text=WINDOW_TITLE,
            font=("Segoe UI", 17, "bold"),
            fg="#1E293B",
            bg="#FFFFFF",
            wraplength=420,
            justify=tk.CENTER,
        ).pack(pady=(0, 4))

        tk.Label(
            card,
            text=WINDOW_SUBTITLE,
            font=("Segoe UI", 10),
            fg="#64748B",
            bg="#FFFFFF",
        ).pack(pady=(0, 22))

        # Action buttons
        button_specs = [
            (
                "Register Student",
                self.launch_registration,
                "#2563EB",
                "#1D4ED8",
                "#FFFFFF",
            ),
            (
                "Start Attendance",
                self.launch_attendance,
                "#059669",
                "#047857",
                "#FFFFFF",
            ),
            (
                "View Attendance Records",
                self.open_records_window,
                "#334155",
                "#1E293B",
                "#FFFFFF",
            ),
            (
                "Exit",
                self.exit_app,
                "#E2E8F0",
                "#CBD5E1",
                "#1E293B",
            ),
        ]

        for text, command, bg_color, hover_color, fg_color in button_specs:
            btn = tk.Button(
                card,
                text=text,
                command=command,
                font=("Segoe UI", 11, "bold"),
                bg=bg_color,
                fg=fg_color,
                activebackground=hover_color,
                activeforeground=fg_color,
                relief=tk.FLAT,
                cursor="hand2",
                pady=12,
            )
            btn.pack(fill=tk.X, pady=7)
            self._add_hover_effect(btn, bg_color, hover_color)

        # Status bar
        status_frame = tk.Frame(outer, bg="#F4F6F9", pady=8)
        status_frame.pack(fill=tk.X)

        tk.Label(
            status_frame,
            textvariable=self.status_var,
            font=("Segoe UI", 9),
            fg="#475569",
            bg="#F4F6F9",
        ).pack(side=tk.LEFT)

        tk.Label(
            status_frame,
            text="Tip: Press Q in webcam windows to close",
            font=("Segoe UI", 9),
            fg="#64748B",
            bg="#F4F6F9",
        ).pack(side=tk.RIGHT)

    def _launch_script(self, script_path: Path, task_label: str) -> None:
        """Launch register.py or attendance.py without blocking the GUI."""
        if self.active_process is not None and self.active_process.poll() is None:
            messagebox.showinfo(
                "Task Already Running",
                f"{self.active_task_label} is already running.\n"
                "Please close it before starting another webcam task.",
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
            self.status_var.set(f"Status: Running {task_label}...")
            self.root.after(PROCESS_POLL_INTERVAL_MS, self._poll_active_process)
        except OSError as exc:
            self.active_process = None
            self.active_task_label = None
            self.status_var.set("Status: Launch failed")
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
            self.status_var.set(f"Status: {task_label} finished")
        else:
            self.status_var.set(f"Status: {task_label} exited with code {return_code}")
            messagebox.showwarning(
                "Task Ended",
                f"{task_label} closed with exit code {return_code}.",
                parent=self.root,
            )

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

        self.records_window = AttendanceRecordsWindow(self.root, ATTENDANCE_CSV)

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
