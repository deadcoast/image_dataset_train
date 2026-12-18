"""Windows project home. Uses the installed dataset CLI for all dataset operations."""

import json
import os
import re
import shutil
import subprocess
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

if __package__:
    from .compare_sdxl import saved_step
else:
    from compare_sdxl import saved_step

PROJECT = Path(__file__).resolve().parents[1]
HOME = Path(
    os.environ.get("TRAINIME_HOME") or Path(os.getenv("LOCALAPPDATA", Path.home())) / "trainime"
)
TRAINING = PROJECT / "data" / "training"
BASE = PROJECT / "models" / "NoobAI-XL-v1.1.safetensors"
INK, MUTED, ACCENT = "#192b38", "#496173", "#076b63"
PAPER, WASH = "#ffffff", "#eff4f5"


def dataset():
    command = shutil.which("dataset.exe") or Path.home() / ".local/bin/dataset.exe"
    if not Path(command).is_file():
        raise FileNotFoundError(f"Run {PROJECT / 'install.cmd'} to install Trainime.")
    return str(command)


def read_cli(*args):
    result = subprocess.run(
        [dataset(), *args, "--json"],
        cwd=PROJECT,
        capture_output=True,
        encoding="utf-8",
        env=dict(os.environ, PYTHONUTF8="1"),
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout)[-550:])
    return json.loads(result.stdout)


def run_details(folder):
    plan = json.loads((folder / "training.json").read_text(encoding="utf-8"))["config"]
    name, task = plan["name"], plan["process"][0]
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise ValueError("Invalid training name")
    models = folder / "weights" / name
    final = models / f"{name}.safetensors"
    current = (
        final if final.is_file() else max(models.glob(f"{name}_[0-9]*.safetensors"), default=None)
    )
    goal = task["train"]["steps"]
    summary = f"No weights saved yet   /   {goal:,} steps planned"
    if current:
        try:
            step = saved_step(current)
            kind = "Final LoRA" if current == final and step == goal else "Checkpoint"
            summary = f"{kind}   /   {step:,} of {goal:,} steps"
        except (KeyError, ValueError, TypeError, OSError, IndexError):
            summary = "Weights present   /   completion unverified"
    return summary, Path(task["model"]["name_or_path"]), task.get("trigger_word", ""), current


def label(parent, text, size=10, color=INK, bold=False):
    return tk.Label(
        parent,
        text=text,
        font=("Segoe UI", size, "bold" if bold else "normal"),
        fg=color,
        bg=parent["bg"],
        anchor="w",
        padx=0,
        pady=0,
    )


def button(parent, text, command, primary=False):
    return tk.Button(
        parent,
        text=text,
        command=command,
        font=("Segoe UI", 10, "bold"),
        bg=ACCENT if primary else "#e3edee",
        fg=PAPER if primary else INK,
        activebackground="#18524f",
        activeforeground=PAPER,
        relief="flat",
        borderwidth=0,
        padx=15,
        pady=8,
        cursor="hand2",
    )


def row(parent, top=0):
    frame = tk.Frame(parent, bg=parent["bg"])
    frame.pack(fill="x", pady=(top, 0))
    return frame


def reveal(path):
    if path.is_dir():
        os.startfile(path)
    elif path.is_file():
        subprocess.Popen(["explorer.exe", f"/select,{path}"])
    else:
        raise FileNotFoundError(f"Missing path: {path}")


class Home(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Trainime  ·  Local training")
        self.configure(bg=WASH)
        self.option_add("*Font", "{Segoe UI} 10")
        self.training = None
        self.comparison = None
        self.protocol("WM_DELETE_WINDOW", self.close)
        header = tk.Frame(self, bg=INK, padx=26, pady=18)
        header.pack(fill="x")
        button(header, "Open project", lambda: reveal(PROJECT)).pack(side="right")
        label(header, "Trainime", 20, PAPER, True).pack(anchor="w")
        label(header, str(PROJECT), 10, "#c2d8df").pack(anchor="w")
        actions = tk.Frame(self, bg=WASH)
        actions.pack(fill="x", padx=26, pady=(18, 0))
        button(actions, "Train from a folder", self.new_run, True).pack(side="left")
        button(actions, "Refresh", self.refresh).pack(side="right")
        self.run_choice, self.run_panel = self.section("Training runs", self.show_run)
        self.collection_choice, self.dataset_panel = self.section(
            "Prepared datasets", self.show_dataset
        )
        self.status = label(
            self,
            "Use the LoRA with its base model and trigger. Review captions to check the dataset.",
            10,
            MUTED,
        )
        self.status.pack(fill="x", padx=26, pady=16)
        self.refresh()
        self.update_idletasks()
        self.minsize(max(760, self.winfo_reqwidth()), self.winfo_reqheight())

    def report_callback_exception(self, exc, error, traceback):
        messagebox.showerror("Trainime", str(error), parent=self)

    def section(self, title, callback):
        box = tk.Frame(self, bg=PAPER, padx=20, pady=16)
        box.pack(fill="x", padx=24, pady=(16, 0))
        heading = row(box)
        label(heading, title, 13, bold=True).pack(side="left")
        choice = ttk.Combobox(heading, state="readonly", width=38, font=("Segoe UI", 10))
        choice.pack(side="right")
        choice.bind("<<ComboboxSelected>>", lambda _: callback())
        return choice, row(box, 12)

    def refresh(self):
        paths = {
            p.parent for root in (TRAINING, HOME / "training") for p in root.glob("*/training.json")
        }
        self.runs = sorted(paths, key=lambda p: (p / "training.json").stat().st_mtime, reverse=True)
        self.run_choice["values"] = [str(p.name) for p in self.runs]
        if self.runs:
            self.run_choice.current(0)
        else:
            self.run_choice.set("")
        self.show_run()
        try:
            self.collections = read_cli("collections")["collections"]
        except (OSError, ValueError, RuntimeError) as error:
            self.collections = []
            self.status.config(text=str(error)[:100])
        self.collection_choice["values"] = [
            entry["name"] or entry["workspace"] for entry in self.collections
        ]
        if self.collections:
            self.collection_choice.current(0)
        else:
            self.collection_choice.set("")
        self.show_dataset()

    def show_run(self):
        panel = self.run_panel
        for child in panel.winfo_children():
            child.destroy()
        if not self.runs:
            label(
                panel, "No training runs found. Choose a folder above to begin.", color=MUTED
            ).pack(anchor="w")
            return
        folder = self.runs[self.run_choice.current()]
        try:
            summary, model, trigger, weights = run_details(folder)
        except (OSError, KeyError, ValueError, IndexError, TypeError) as error:
            summary, model, trigger, weights = f"Could not read this run: {error}", None, "", None
        label(panel, summary, 12, ACCENT, True).pack(anchor="w")
        if model:
            summary_line = row(panel, 4)
            if weights:
                button(
                    summary_line,
                    "Generate & compare",
                    lambda: self.compare(folder, model, weights, trigger),
                    True,
                ).pack(side="right")
                button(
                    summary_line,
                    "Checkpoint grid",
                    lambda: self.compare(folder, model, weights, trigger, grid=True),
                ).pack(side="right", padx=(0, 6))
            label(
                summary_line, f"{model.name}     •     Trigger: {trigger or 'none'}", color=MUTED
            ).pack(anchor="w", pady=(4, 0))
        actions = row(panel, 12)
        if weights:
            button(actions, "Show weights", lambda: reveal(weights)).pack(side="left", padx=(0, 8))
            button(actions, "Save a copy", lambda: self.save_copy(weights)).pack(
                side="left", padx=(0, 8)
            )
        if trigger:
            button(actions, "Copy trigger", lambda: self.copy_trigger(trigger)).pack(
                side="left", padx=(0, 8)
            )
        button(actions, "Run folder", lambda: reveal(folder)).pack(side="left")
        if model and model.is_file():
            button(actions, "Base model", lambda: reveal(model)).pack(side="left", padx=(8, 0))

    def compare(self, folder, model, weights, trigger, grid=False):
        try:
            if __package__:
                from .trainime_compare import Comparison
            else:
                from trainime_compare import Comparison
        except ImportError as error:
            return messagebox.showerror(
                "Cannot start comparison",
                f"Install Pillow in the launcher Python environment.\n{error}",
                parent=self,
            )
        if self.comparison and self.comparison.winfo_exists():
            if self.comparison.folder == folder or self.comparison.process:
                self.comparison.deiconify()
                self.comparison.lift()
                if self.comparison.folder == folder:
                    self.comparison.set_mode(grid)
                return
            self.comparison.destroy()
        self.comparison = Comparison(self, folder, model, weights, trigger)
        self.comparison.set_mode(grid)

    def close(self):
        if self.comparison and self.comparison.winfo_exists():
            self.comparison.close()
            if self.comparison.winfo_exists():
                return
        self.destroy()

    def copy_trigger(self, trigger):
        self.clipboard_clear()
        self.clipboard_append(trigger)
        self.status.config(text=f"Copied activation word: {trigger}")

    def save_copy(self, weights):
        target = filedialog.asksaveasfilename(
            parent=self,
            title="Save LoRA to a new file",
            initialfile=weights.name,
            defaultextension=".safetensors",
        )
        if target:
            with weights.open("rb") as source, open(target, "xb") as dest:
                shutil.copyfileobj(source, dest)
            reveal(Path(target))

    def show_dataset(self):
        panel = self.dataset_panel
        for child in panel.winfo_children():
            child.destroy()
        if not self.collections:
            label(panel, "Your prepared collections will appear here.", color=MUTED).pack(
                anchor="w"
            )
            return
        entry = self.collections[self.collection_choice.current()]
        try:
            state = read_cli("status", "--collection", entry["id"])
        except (OSError, ValueError, RuntimeError) as error:
            label(panel, str(error)[:90], color=MUTED).pack(anchor="w")
            button(panel, "Workspace", lambda: reveal(Path(entry["workspace"]))).pack(anchor="w")
            return
        outputs = state["outputs"]
        export = outputs.get("export")
        report = outputs.get("qa") or outputs.get("review_qa")
        counts = export["summary"]["split_images"] if export else {}
        summary = (
            f"{counts.get('train', 0)} training pairs   /   {counts.get('validation', 0)} held out"
            if export
            else state["status"]
        )
        label(panel, summary, 12, bold=True).pack(anchor="w")
        label(panel, state["source"], color=MUTED).pack(anchor="w", pady=(4, 0))
        actions = row(panel, 12)
        if report:
            command = [dataset(), "review-ui", "--run", report["path"], "--config", state["config"]]
            button(actions, "Review captions", lambda: self.launch(command), True).pack(
                side="left", padx=(0, 8)
            )
        if export:
            path = Path(export["path"])
            button(actions, "Export folder", lambda: reveal(path)).pack(side="left", padx=(0, 8))
            button(actions, "Train from export", lambda: self.new_run(path)).pack(
                side="left", padx=(0, 8)
            )
        button(actions, "Workspace", lambda: reveal(Path(state["workspace"]))).pack(side="left")

    def new_run(self, export=None):
        if self.comparison and self.comparison.winfo_exists() and self.comparison.process:
            return messagebox.showinfo(
                "GPU in use", "Wait for image generation to finish first.", parent=self
            )
        if self.training is not None:
            return messagebox.showinfo(
                "Trainime", "Training is already running in its console.", parent=self
            )
        selected = export or filedialog.askdirectory(
            parent=self, title="Choose your image folder", mustexist=True
        )
        if not selected:
            return
        dialog = tk.Toplevel(self, bg=PAPER, padx=24, pady=22)
        dialog.title("New LoRA")
        dialog.transient(self)
        label(dialog, "Train from export" if export else "Train from folder", 15, bold=True).pack(
            anchor="w"
        )
        location = label(dialog, str(selected), color=MUTED)
        location.configure(wraplength=540, justify="left")
        location.pack(anchor="w")

        def field(caption, default):
            line = row(dialog, 12)
            label(line, caption).pack(side="left", padx=(0, 16))
            value = tk.StringVar(dialog, value=default)
            ttk.Entry(line, textvariable=value, width=50).pack(side="right")
            return value

        name = field("LoRA name", "dataset-lora")
        trigger = field("Trigger (optional)", "")
        steps = field("Steps", "2000")
        model = field("SDXL epsilon model", str(BASE))
        existing = tk.BooleanVar(dialog)
        if not export:
            tk.Checkbutton(
                dialog, text="Use existing captions only", variable=existing, bg=PAPER
            ).pack(anchor="w", pady=(12, 0))

        def browse():
            chosen = filedialog.askopenfilename(
                parent=dialog, filetypes=[("SDXL weights", "*.safetensors")]
            )
            if chosen:
                model.set(chosen)

        def start():
            if (
                not re.fullmatch(r"[A-Za-z0-9_-]+", name.get())
                or not steps.get().isdigit()
                or int(steps.get()) < 1
            ):
                return messagebox.showerror(
                    "New LoRA",
                    "Use letters, digits, _ or - in the name and a positive step count.",
                    parent=dialog,
                )
            if not Path(model.get()).is_file():
                return messagebox.showerror(
                    "New LoRA", "Choose a local SDXL checkpoint.", parent=dialog
                )
            source = ["--run", selected] if export else [selected]
            if existing.get():
                source.extend(["--captions", "existing"])
            output = TRAINING / f"{name.get()}-{datetime.now():%Y%m%d-%H%M%S}"
            cmd = [
                dataset(),
                "train",
                *source,
                "--base-model",
                model.get(),
                "--steps",
                steps.get(),
                "--name",
                name.get(),
                "--output",
                output,
            ]
            if trigger.get().strip():
                cmd.extend(["--trigger", trigger.get().strip()])
            self.launch(cmd)
            dialog.destroy()

        actions = row(dialog, 18)
        button(actions, "Choose model", browse).pack(side="left")
        button(actions, "Start GPU training", start, True).pack(side="right")
        dialog.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - dialog.winfo_reqwidth()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - dialog.winfo_reqheight()) // 2
        dialog.geometry(f"+{max(0, x)}+{max(0, y)}")
        dialog.grab_set()

    def launch(self, command):
        process = subprocess.Popen(
            command, cwd=PROJECT, creationflags=subprocess.CREATE_NEW_CONSOLE
        )
        training = command[1] == "train"
        if training:
            self.training = process
        self.status.config(
            text="Training in a separate console. Press Ctrl+C there to stop."
            if training
            else "Keep the review console open while editing. Press Ctrl+C there to stop."
        )

        def poll():
            if process.poll() is None:
                self.after(1500, poll)
                return
            if training:
                self.training = None
            self.refresh()
            if process.returncode:
                self.status.config(
                    text=f"{command[1]} stopped. Check the run folder and Trainime logs."
                )
                if (HOME / "logs").is_dir():
                    reveal(HOME / "logs")
            elif training:
                self.status.config(
                    text="Training finished. Show weights selects the new LoRA in Explorer."
                )
            else:
                self.status.config(text="Reviewer closed. Reopen it with Review captions.")

        self.after(1500, poll)


if __name__ == "__main__":
    Home().mainloop()
