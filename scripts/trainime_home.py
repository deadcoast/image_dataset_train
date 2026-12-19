"""Train from a folder and inspect local LoRAs on Windows."""

import errno
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from collections import Counter
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

if __package__:
    from . import ruth_library as ruth
    from .compare_sdxl import grid_cases, run_label, saved_step, weight_run
else:
    import ruth_library as ruth
    from compare_sdxl import grid_cases, run_label, saved_step, weight_run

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


def trainer():
    python = PROJECT / ".venv" / "Scripts" / "python.exe"
    if python.is_file():
        return [str(python), "-m", "image_dataset_train", "train"]
    return [dataset(), "train"]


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


def lora_destination():
    roots = [Path(os.environ["COMFYUI_HOME"])] if os.environ.get("COMFYUI_HOME") else []
    roots += [
        Path.home() / "Documents/ComfyUI",
        Path.home() / "ComfyUI",
        Path("C:/AI/ComfyUI"),
        Path("C:/ComfyUI"),
        PROJECT.parent / "ComfyUI",
    ]
    for root in roots:
        for base in (root, root / "ComfyUI", root / "ComfyUI_windows_portable/ComfyUI"):
            if (base / "models/loras").is_dir():
                return str(base / "models/loras")
    return str(Path.home())


def sample_files(folder):
    samples = folder / "samples"
    if not samples.is_dir():
        return []
    return sorted(
        path for path in samples.iterdir() if path.suffix.lower() in {".jpg", ".png", ".jpeg"}
    )


def checkpoint_suggestion(folder):
    try:
        info = json.loads((folder / "suggestion.json").read_text(encoding="utf-8"))
        return int(info["step"]), str(info["reason"])
    except (KeyError, TypeError, ValueError, OSError):
        return None, ""


def checkpoint_choices(weights):
    choices = []
    for path in weights.parent.glob("*.safetensors"):
        try:
            choices.append((saved_step(path), path))
        except (KeyError, ValueError, IndexError, TypeError, OSError):
            continue
    return sorted(choices, reverse=True)


def saved_tests(runs, folder, model):
    """Find compatible 1.0 columns. The worker verifies file contents before reuse."""
    plan = json.loads((folder / "training.json").read_text(encoding="utf-8"))
    meta = plan.get("meta", {})
    previous = meta.get("compare_to")

    def name_of(run):
        if run.name == previous and meta.get("compare_to_label"):
            return meta["compare_to_label"]
        return run_label(run)

    for source in sorted(runs, key=lambda run: (run == folder, run.name != previous)):
        if source.parent != folder.parent:
            continue
        for path in sorted((source / "grids").glob("*/settings.json"), reverse=True):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
                if (
                    Path(record["model"]).resolve() != model.resolve()
                    or 1 not in record["strengths"]
                    or record["scheduler"] != record["settings"].get("sampler", "Euler")
                ):
                    continue
                options = []
                for item in record["rows"]:
                    weights = Path(item["weights"]).resolve()
                    if not item.get("lora_sha256") or not weights.is_file():
                        continue
                    owner = weight_run(folder, weights)
                    step = item["step"]
                    title = f"{item.get('label') or name_of(owner)}    ·    {step:,} steps"
                    if item["lora_sha256"] == record.get("review_pick"):
                        options.append((title + "    (review pick)", weights, 0))
                    elif step == checkpoint_suggestion(owner)[0]:
                        options.append((title + "    (suggested)", weights, 1))
                    else:
                        options.append((title, weights, 2))
                if options:
                    stamp = datetime.fromisoformat(record["created"]).astimezone()
                    name = record.get("title") or "Checkpoint grid"
                    test = f"{name}    ·    {name_of(source)}    ·    saved {stamp:%b %d, %H:%M}"
                    # A historical review may have preferred a different run. Compare
                    # a refinement to its own parent first, then rank that run's picks.
                    if previous:
                        options.sort(
                            key=lambda opt: (weight_run(folder, opt[1]).name != previous, opt[2])
                        )
                    else:
                        options.sort(key=lambda option: option[2])
                    yield test, path, options, len(grid_cases(record))
            except (AttributeError, KeyError, OSError, ValueError, TypeError):
                continue


def show_samples(owner, folder):
    from PIL import Image, ImageOps

    if __package__:
        from .trainime_compare import PairView
    else:
        from trainime_compare import PairView

    existing = getattr(owner, "preview_window", None)
    if existing and existing.winfo_exists():
        if existing.folder == folder:
            existing.deiconify()
            existing.lift()
            return
        existing.destroy()
    window = tk.Toplevel(owner, bg=WASH)
    window.folder = folder
    owner.preview_window = window
    window.title(f"Training previews   /   {folder.name}")
    window.bind("<Escape>", lambda _: window.destroy())
    head = tk.Frame(window, bg=PAPER, padx=14, pady=10)
    head.pack(fill="x")
    selected = ttk.Combobox(head, state="readonly", width=33)
    selected.pack(side="left")
    caption = label(window, "", 10, bold=True)
    caption.pack(side="bottom", pady=8)
    view = PairView(window)
    view.pack(fill="both", expand=True, padx=8, pady=8)
    paths = []
    frames, prompts, labels = {}, [], []
    try:
        plan = json.loads((folder.parents[1] / "training.json").read_text(encoding="utf-8"))
        labels = plan.get("meta", {}).get("prompt_labels", [])
        task = plan["config"]["process"][0]
        if task.get("trigger_word") in ("ruth-mk02", ruth.TRIGGER):
            frames = {(f["look"], f["pose"]): f for f in owner.frames}
            prompts = task.get("sample", {}).get("prompts", [])
    except (OSError, KeyError, ValueError, TypeError):
        pass
    width = min(1070, window.winfo_screenwidth() - 70) if frames else 650
    window.geometry(f"{width}x{min(800, window.winfo_screenheight() - 100)}")
    paired = tk.BooleanVar(window, bool(frames))

    def show(index):
        if not paths:
            caption.config(text="Waiting for the first training preview.")
            return
        selected.current(max(0, min(index, len(paths) - 1)))
        try:
            file = paths[selected.current()]
            with Image.open(file) as image:
                pictures = [image.convert("RGB")]
            text = selected.get()
            match = re.search(r"_(\d+)$", file.stem)
            which = int(match[1]) if match else 0
            if paired.get() and which < len(prompts):
                prompt = prompts[which].lower()
                key = (
                    ruth.STEP
                    if "walking" in prompt
                    else (ruth.BODY if "full body" in prompt else ruth.FACE)
                )
                frame = frames.get(key)
                if frame and ruth.photo(frame).is_file():
                    with Image.open(ruth.photo(frame)) as reference:
                        pictures.insert(
                            0,
                            ImageOps.pad(
                                reference.convert("RGB"),
                                pictures[0].size,
                                method=Image.Resampling.LANCZOS,
                                color="white",
                            ),
                        )
                    text = f"Left   {ruth.label_for(frame)} reference      /      Right   {text}"
            view.show(pictures)
            caption.config(text=text)
        except OSError:
            view.show(None)
            caption.config(text="Preview is still being written. Click Refresh to retry.")

    def refresh(follow=True):
        previous = selected.current()
        paths[:] = sample_files(folder)
        names = []
        for i, path in enumerate(paths):
            match = re.search(r"__(\d{9})_", path.stem)
            stage = f"Step {int(match[1]):,}" if match else "Final"
            scene = re.search(r"_(\d+)$", path.stem)
            which = int(scene[1]) if scene else i
            title = labels[which] if which < len(labels) else f"Preview {i + 1}"
            names.append(f"{stage}    ·    {title}")
        selected["values"] = names
        show(len(paths) - 1 if follow else previous)

    def monitor():
        if sample_files(folder) != paths:
            refresh(selected.current() == len(paths) - 1)
        if owner.training:
            window.after(3000, monitor)

    selected.bind("<<ComboboxSelected>>", lambda _: show(selected.current()))
    if frames:
        tk.Checkbutton(
            head,
            text="Show reference",
            variable=paired,
            bg=PAPER,
            command=lambda: show(selected.current()),
        ).pack(side="left", padx=8)
    button(head, "Refresh", refresh, True).pack(side="right")
    button(head, "Next →", lambda: show(selected.current() + 1)).pack(side="right", padx=6)
    button(head, "← Previous", lambda: show(selected.current() - 1)).pack(side="right")
    window.update_idletasks()
    refresh()
    if owner.training:
        window.after(3000, monitor)


def training_pairs(folder):
    """The staged pairs for this exact run, independent of the selected export."""
    images = folder / "images"
    if not images.is_dir():
        return []
    manifest = folder / "pairs.jsonl"
    details = {}
    if manifest.is_file():
        try:
            for line in manifest.read_text(encoding="utf-8").splitlines():
                item = json.loads(line)
                details[item["file_name"]] = item
        except (KeyError, ValueError, OSError, TypeError):
            details.clear()
    return [
        (p, details.get(p.name, {}))
        for p in sorted(images.iterdir())
        if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
        and p.with_suffix(".txt").is_file()
    ]


def view_training_pairs(owner, folder, pairs, *, editing=False):
    from PIL import Image, ImageTk

    if not pairs:
        return messagebox.showinfo(
            "Training data", "No image and caption pairs found.", parent=owner
        )
    excluded = {path.name for path, meta in pairs if meta.get("excluded")}
    selection = folder / "exclude.json"
    if editing and selection.exists():
        excluded = set(json.loads(selection.read_text(encoding="utf-8")))
    edits = {}
    current = None
    window = tk.Toplevel(owner, bg=WASH)
    window.title(f"Trainime   /   Training data   /   {run_label(folder)}")
    window.geometry(f"950x{min(725, window.winfo_screenheight() - 110)}")
    window.minsize(785, 525)
    window.bind("<Escape>", lambda _: window.destroy())
    head = tk.Frame(window, bg=INK, padx=18, pady=12)
    head.pack(fill="x")
    label(head, run_label(folder), 15, PAPER, True).pack(side="left")
    button(head, "Cancel" if editing else "Close   Esc", window.destroy).pack(side="right")
    button(head, "Open folder", lambda: reveal(folder / "images")).pack(side="right", padx=8)
    panel = tk.Frame(window, bg=PAPER, padx=18, pady=18, width=343)
    panel.pack(side="right", fill="y")
    panel.pack_propagate(False)
    viewport = tk.Label(window, bg=WASH)
    viewport.pack(expand=True, fill="both", padx=14, pady=14)
    label(panel, "Training images", 14, bold=True).pack(anchor="w")
    groups = {"All images": pairs}
    crops_by_source = {}
    for p, meta in pairs:
        if meta.get("crop"):
            crops_by_source.setdefault(meta["source"], set()).add(p.name)
            groups.setdefault("Automatic crops", []).append((p, meta))
        if any(flag != "Automatic crop" for flag in meta.get("flags", [])):
            groups.setdefault("Flagged", []).append((p, meta))
        if p.name in excluded:
            groups.setdefault("Initially excluded", []).append((p, meta))
        if framing := meta.get("framing"):
            groups.setdefault(framing.title(), []).append((p, meta))
    picker = ttk.Combobox(
        panel, state="readonly", values=[f"{key} ({len(items)})" for key, items in groups.items()]
    )
    picker.current(list(groups).index("Flagged") if editing and "Flagged" in groups else 0)
    picker.pack(fill="x", pady=(6, 16))
    navigation = row(panel)
    position = label(navigation, "", 10, ACCENT, True)
    previous = button(navigation, "← Previous", lambda: show(index - 1))
    previous.pack(side="left")
    following = button(navigation, "Next →", lambda: show(index + 1))
    following.pack(side="right")
    position.pack(expand=True)
    source = label(panel, "", 10, MUTED)
    source.config(wraplength=308, justify="left")
    source.pack(anchor="w", pady=(14, 4))
    included = tk.BooleanVar(window)
    if editing:
        flags = label(panel, "", 10, "#8a4807")
        flags.config(wraplength=300, justify="left")
        flags.pack(anchor="w")
        include = tk.Checkbutton(panel, variable=included, text="Include in training", bg=PAPER)
        include.pack(anchor="w", pady=(8, 0))
        edit = row(panel, 6)
        button(edit, "Choose images", lambda: thumbnails()).pack(side="left")
        button(edit, "Edit tags in bulk", lambda: thumbnails(tags=True)).pack(side="right")
        button(panel, "Save changes and return", lambda: save(), True).pack(
            side="bottom", fill="x", pady=(12, 0)
        )
        window.transient(owner)
        window.grab_set()
    label(panel, "Caption used for training", 11, bold=True).pack(anchor="w", pady=(16, 6))
    info = label(panel, "", 9, ACCENT)
    info.pack(anchor="w", pady=(0, 6))
    caption = tk.Text(
        panel,
        wrap="word",
        relief="flat",
        bg=WASH,
        fg=INK,
        padx=10,
        pady=10,
        font=("Segoe UI", 11),
        width=25,
        height=8,
    )
    caption.pack(fill="both", expand=True)
    index = 0

    def remember():
        if editing and current:
            was_included = current.name not in excluded
            if included.get() != was_included:
                # Only propagate a deliberate toggle. Browsing must preserve crop-only edits.
                targets = {current.name} | linked_crops
                if included.get():
                    excluded.difference_update(targets)
                else:
                    excluded.update(targets)
            if caption.edit_modified():
                edits[current] = caption.get("1.0", "end-1c").strip()

    def thumbnails(tags=False):
        if __package__:
            from .trainime_pick import choose_images, edit_tags
        else:
            from trainime_pick import choose_images, edit_tags

        remember()
        staged = [
            (
                p,
                {
                    **m,
                    "text": edits[p]
                    if p in edits
                    else p.with_suffix(".txt").read_text(encoding="utf-8"),
                },
            )
            for p, m in pairs
        ]
        if tags:

            def apply_edits(changed):
                edits.update(changed)
                caption.edit_modified(False)
                show(index)
                info.config(text=f"Updated {len(changed)} captions. Save to keep edits.")

            edit_tags(window, staged, excluded, apply_edits)
            return

        def apply_selection(omitted):
            nonlocal excluded
            excluded = set(omitted)
            included.set(current.name not in excluded)
            info.config(text=f"{len(pairs) - len(excluded)} images selected for this run.")

        choose_images(window, staged, excluded, apply_selection)

    def save():
        remember()
        if all(p.name in excluded for p, _ in pairs):
            return messagebox.showerror(
                "Training data", "Include at least one image.", parent=window
            )
        for path, text in edits.items():
            if not text and path.name not in excluded:
                return messagebox.showerror(
                    "Caption missing",
                    f"Enter a caption for {path.name} or exclude it.",
                    parent=window,
                )
        for path, text in edits.items():
            if text:
                path.with_suffix(".txt").write_text(text, encoding="utf-8")
        selection.write_text(json.dumps(sorted(excluded)), encoding="utf-8")
        window.destroy()

    def redraw(event=None):
        if not current:
            return
        with Image.open(current) as image:
            image.thumbnail(
                (max(1, viewport.winfo_width()), max(1, viewport.winfo_height())),
                Image.Resampling.LANCZOS,
            )
            viewport.photo = ImageTk.PhotoImage(image, master=window)
        viewport.config(image=viewport.photo)

    linked_crops = set()

    def show(i=0):
        nonlocal index, current, linked_crops
        remember()
        items = list(groups.values())[picker.current()]
        index = max(0, min(len(items) - 1, i))
        path, meta = items[index]
        current = path
        previous.config(state="normal" if index else "disabled")
        following.config(state="normal" if index < len(items) - 1 else "disabled")
        position.config(text=f"{index + 1} / {len(items)}")
        origin = meta.get("source", path.name)
        source.config(text=f"{'Crop of' if meta.get('crop') else 'Source'}  {origin}")
        if editing:
            linked_crops = set() if meta.get("crop") else crops_by_source.get(origin, set())
            include.config(
                text="Include original and crop" if linked_crops else "Include in training"
            )
            flags.config(text=" · ".join(meta.get("flags", [])))
            included.set(path.name not in excluded)
        sizes = meta.get("tokens")
        info.config(
            text="Edits affect only this training run."
            if editing
            else f"{max(sizes)} of 77 tokens including start and end"
            if sizes
            else path.with_suffix(".txt").name
        )
        caption.config(state="normal")
        caption.delete("1.0", "end")
        caption.insert(
            "1.0",
            edits[path] if path in edits else path.with_suffix(".txt").read_text(encoding="utf-8"),
        )
        caption.edit_modified(False)
        if not editing:
            caption.config(state="disabled")
        redraw()

    picker.bind("<<ComboboxSelected>>", lambda _: show())
    window.bind("<Left>", lambda e: show(index - 1) if e.widget != caption else None)
    window.bind("<Right>", lambda e: show(index + 1) if e.widget != caption else None)
    viewport.bind("<Configure>", redraw)
    window.update_idletasks()
    show()
    window.focus_set()


def claim_window(home, dropped=None):
    """Hold one Windows desktop instance per Trainime home, including direct Home() calls."""
    import msvcrt

    home.mkdir(parents=True, exist_ok=True)
    lock = (home / "window.lock").open("a+b")
    lock.seek(0)
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError as error:
        lock.close()
        if error.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
            raise
        # Publish complete requests only. Repeated launches coalesce into one focus event.
        request = home / f"window-{os.getpid()}.tmp"
        request.write_text(str(dropped) if dropped else "", encoding="utf-8")
        request.replace(home / "window.request")
        return None
    return lock


class Home(tk.Tk):
    def __init__(self, dropped=None):
        self._window_lock = claim_window(HOME, dropped) if os.name == "nt" else None
        if os.name == "nt" and self._window_lock is None:
            raise SystemExit(0)
        super().__init__()
        self.title("Trainime  ·  Local training")
        self.configure(bg=WASH)
        self.option_add("*Font", "{Segoe UI} 10")
        self.training = None
        self.comparison = None
        self.creator = None
        self.references = None
        self.frames = []
        catalog = ruth.LIBRARY / "catalog.json"
        if catalog.is_file():
            try:
                self.frames = ruth.read(catalog)
            except (OSError, ValueError):
                pass
        self.protocol("WM_DELETE_WINDOW", self.close)
        header = tk.Frame(self, bg=INK, padx=22, pady=12)
        header.pack(fill="x")
        label(header, "Trainime", 20, PAPER, True).pack(side="left", padx=(0, 24))
        self.create_tab = button(header, "Create", self.show_create)
        self.create_tab.pack(side="left")
        self.reference_tab = button(header, "Ruth references", self.show_references)
        if self.frames:
            self.reference_tab.pack(side="left", padx=(5, 0))
        self.library_tab = button(header, "Training & history", self.show_library, True)
        self.library_tab.pack(side="left", padx=5)
        button(header, "Open project", lambda: reveal(PROJECT)).pack(side="right")
        self.library = tk.Frame(self, bg=WASH)
        self.library.pack(fill="x")
        actions = tk.Frame(self.library, bg=WASH)
        actions.pack(fill="x", padx=26, pady=(18, 0))
        button(actions, "Train from a folder", self.new_run, True).pack(side="left")
        self.datasets_button = button(actions, "Prepared datasets  ▾", self.toggle_datasets)
        self.datasets_button.pack(side="left", padx=8)
        self.retest = button(actions, "Compare with saved test", self.compare_saved)
        self.retest.pack(side="left")
        button(actions, "Refresh", self.refresh).pack(side="right")
        self.run_choice, self.run_panel = self.section("Training runs", self.show_run)
        self.collection_choice, self.dataset_panel = self.section(
            "Source exports", self.show_dataset
        )
        self.dataset_panel.master.pack_forget()
        self.status = label(
            self,
            "Choose Training data to see the images and captions used in this run.",
            10,
            MUTED,
        )
        self.status.pack(fill="x", padx=26, pady=16)
        self.status.config(wraplength=705, justify="left")
        self.refresh()
        if dropped:
            self.after_idle(lambda: self.new_run(dropped=dropped))
        else:
            preferred = self.ruth_run() if self.frames else None
            for i, folder in enumerate(self.runs):
                if (folder / "create.json").is_file() or (
                    folder == preferred and run_details(folder)[2] == ruth.TRIGGER
                ):
                    self.run_choice.current(i)
                    self.show_run()
                    self.show_create()
                    break
        if self._window_lock:
            self.after(400, self._check_launch)

    def creating(self):
        return self.creator is not None and self.creator.process is not None

    def ruth_run(self):
        # Respect the chosen Ruth checkpoint. Prefer a new character run over a legacy one.
        fallback = None
        if not self.runs:
            return None
        selected = self.runs[self.run_choice.current()]
        for folder in dict.fromkeys([selected, *self.runs]):
            try:
                _, model, trigger, weights = run_details(folder)
            except (OSError, KeyError, ValueError, IndexError, TypeError):
                continue
            if not weights or not model.is_file():
                continue
            if trigger == ruth.TRIGGER:
                return folder
            if trigger == "ruth-mk02" and (
                fallback is None or (folder / "create.json").is_file() and fallback != selected
            ):
                fallback = folder
        return fallback

    def show_references(self):
        if self.training is not None or self.creating():
            return
        if self.references is None:
            if __package__:
                from .trainime_references import References
            else:
                from trainime_references import References
            self.references = References(self, self.frames)
        self.references.update_actions()
        self.display(self.references, self.reference_tab)

    def display(self, panel, tab):
        for view in (self.creator, self.references, self.library, self.status):
            if view and view != panel:
                view.pack_forget()
        for button_widget in (self.create_tab, self.reference_tab, self.library_tab):
            active = button_widget == tab
            button_widget.config(bg=ACCENT if active else "#e3edee", fg=PAPER if active else INK)
        if panel == self.library:
            self.library.pack(fill="x")
            self.status.pack(fill="x", padx=26, pady=16)
            self.fit_home()
            return
        panel.pack(fill="both", expand=True)
        self.minsize(880, 650)
        width = min(1120, self.winfo_screenwidth() - 70)
        height = min(820, self.winfo_screenheight() - 100)
        self.geometry(f"{width}x{height}")

    def show_create(self):
        if self.training is not None or self.creating() or not self.runs:
            return
        folder = self.runs[self.run_choice.current()]
        try:
            if self.creator is None:
                if __package__:
                    from .trainime_create import Create
                else:
                    from trainime_create import Create
                self.creator = Create(self)
            if self.creator.folder != folder:
                self.creator.select_run(folder)
        except (ImportError, OSError, ValueError, KeyError, TypeError, IndexError) as error:
            self.status.config(text=f"Cannot open this run for generation. {error}")
            return
        self.display(self.creator, self.create_tab)

    def show_library(self):
        if self.training is not None or self.library.winfo_manager():
            return
        if self.creating():
            self.creator.message.config(text="Finish or cancel generation first.")
            return
        self.display(self.library, self.library_tab)

    def destroy(self):
        if self.creating():
            self.creator.cancel()
        try:
            super().destroy()
        finally:
            if self._window_lock:
                self._window_lock.close()

    def _check_launch(self):
        self.after(400, self._check_launch)
        request = HOME / "window.request"
        if not request.exists():
            return
        pending = HOME / f"window-{os.getpid()}.pending"
        try:
            request.replace(pending)
        except (FileNotFoundError, PermissionError):
            return
        path = pending.read_text(encoding="utf-8")
        pending.unlink()
        modal = self.grab_current()
        target = modal.winfo_toplevel() if modal else self
        if not modal and self.comparison and self.comparison.winfo_exists():
            target = self.comparison
        if self.state() == "iconic":
            self.deiconify()
        target.deiconify()
        target.lift()
        target.focus_force()
        busy = self.training is not None or (target is self.comparison and target.process)
        if path and not modal and not busy and Path(path).is_dir():
            self.new_run(dropped=Path(path))

    def fit_home(self):
        if any(p and p.winfo_manager() for p in (self.creator, self.references)):
            return
        self.update_idletasks()
        self.minsize(max(760, self.winfo_reqwidth()), self.winfo_reqheight())
        self.geometry("")

    def toggle_datasets(self):
        panel = self.dataset_panel.master
        if panel.winfo_manager():
            panel.pack_forget()
            self.datasets_button.config(text="Prepared datasets  ▾")
        else:
            self.refresh_datasets()
            panel.pack(fill="x", padx=24, pady=(16, 0))
            self.datasets_button.config(text="Prepared datasets  ▴")
        self.fit_home()

    def report_callback_exception(self, exc, error, traceback):
        messagebox.showerror("Trainime", str(error), parent=self)

    def section(self, title, callback):
        box = tk.Frame(self.library, bg=PAPER, padx=20, pady=16)
        box.pack(fill="x", padx=24, pady=(16, 0))
        heading = row(box)
        label(heading, title, 13, bold=True).pack(side="left")
        choice = ttk.Combobox(heading, state="readonly", width=38, font=("Segoe UI", 10))
        choice.pack(side="right")

        def selected(event):
            callback()
            self.fit_home()

        choice.bind("<<ComboboxSelected>>", selected)
        return choice, row(box, 12)

    def refresh(self):
        paths = {
            p.parent for root in (TRAINING, HOME / "training") for p in root.glob("*/training.json")
        }
        self.runs = sorted(paths, key=lambda p: (p / "training.json").stat().st_mtime, reverse=True)
        self.run_choice["values"] = [run_label(p) for p in self.runs]
        if self.runs:
            self.run_choice.current(0)
        else:
            self.run_choice.set("")
        self.show_run()
        if self.dataset_panel.master.winfo_manager():
            self.refresh_datasets()
        self.fit_home()

    def refresh_datasets(self):
        try:
            self.collections = read_cli("collections")["collections"]
        except (OSError, ValueError, RuntimeError) as error:
            self.collections = []
            self.status.config(text=str(error)[:100])
        self.collection_choice["values"] = [
            entry["name"] or Path(entry.get("source") or entry["workspace"]).name
            for entry in self.collections
        ]
        if self.collections:
            self.collection_choice.current(0)
        else:
            self.collection_choice.set("")
        self.show_dataset()

    def show_run(self):
        panel = self.run_panel
        self.create_tab.config(state="disabled")
        self.retest.config(state="disabled")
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
        line = row(panel)
        label(line, summary, 12, ACCENT, True).pack(side="left")
        pairs = training_pairs(folder)
        if pairs:
            crops = sum(bool(item.get("crop")) for _, item in pairs)
            detail = (
                f"{len(pairs) - crops} originals + {crops} crops"
                if crops
                else f"{len(pairs)} training images"
            )
            label(line, detail, 10, MUTED).pack(side="right")
            counts = Counter(item.get("framing") or "unlabeled" for _, item in pairs)
            if "cowboy shot" in counts:
                counts["thigh-up"] = counts.pop("cowboy shot")
            if counts["unlabeled"] < len(pairs):
                label(
                    panel,
                    "Framing    "
                    + "   ·   ".join(f"{n} {kind}" for kind, n in counts.most_common()),
                    10,
                    MUTED,
                ).pack(anchor="w", pady=(5, 0))
            if model:
                meta = json.loads((folder / "training.json").read_text(encoding="utf-8")).get(
                    "meta", {}
                )
                if meta.get("warning"):
                    label(panel, meta["warning"], 10, "#8a4807").pack(anchor="w", pady=(5, 0))
        if model:
            label(
                panel,
                f"Base model   {model.stem}        Trigger   {trigger or 'none'}",
                color=MUTED,
            ).pack(anchor="w", pady=(5, 0))
            if weights:
                self.create_tab.config(state="normal")
                self.retest.config(state="normal")
                suggested, reason = checkpoint_suggestion(folder)
                if suggested:
                    note = label(
                        panel,
                        f"Suggested for this run    {suggested:,} steps   ·   {reason}",
                        10,
                        ACCENT,
                        True,
                    )
                    note.config(wraplength=660, justify="left")
                    note.pack(anchor="w", pady=(6, 0))
                saved = []
                names = []
                for path in sorted((folder / "grids").glob("*/settings.json"), reverse=True):
                    try:
                        record = json.loads(path.read_text(encoding="utf-8"))
                        stamp = datetime.fromisoformat(record["created"]).astimezone()
                        title = record.get("title") or f"Grid · {len(record['rows'])} checkpoints"
                        names.append(f"{title}    ·    {stamp:%b %d, %H:%M}")
                        saved.append(path)
                    except (KeyError, OSError, ValueError, TypeError):
                        continue
                if saved:
                    library = row(panel, 12)
                    label(library, "Saved comparisons", 10, bold=True).pack(side="left")
                    choice = ttk.Combobox(library, state="readonly", values=names, width=38)
                    try:
                        preferred = json.loads(
                            (folder / "suggestion.json").read_text(encoding="utf-8")
                        ).get("grid")
                    except (OSError, ValueError, AttributeError):
                        preferred = None
                    choice.current(
                        next((i for i, p in enumerate(saved) if p.parent.name == preferred), 0)
                    )
                    button(
                        library,
                        "View results",
                        lambda: self.compare(
                            folder,
                            model,
                            weights,
                            trigger,
                            grid=True,
                            history=saved[choice.current()],
                        ),
                        True,
                    ).pack(side="right")
                    choice.pack(side="left", expand=True, fill="x", padx=12)
                summary_line = row(panel, 10)
                button(
                    summary_line,
                    "Test one LoRA",
                    lambda: self.compare(folder, model, weights, trigger),
                    not saved,
                ).pack(side="left")
                button(
                    summary_line,
                    "Compare versions",
                    lambda: self.compare(folder, model, weights, trigger, grid=True),
                ).pack(side="left", padx=6)
                if pairs:
                    button(
                        summary_line,
                        "Training data",
                        lambda: view_training_pairs(self, folder, pairs),
                    ).pack(side="left")
                button(
                    summary_line,
                    "Export LoRA",
                    lambda: self.export_lora(weights, trigger, suggested),
                ).pack(side="left", padx=6)

                def toggle_files():
                    if actions.winfo_manager():
                        actions.pack_forget()
                        files.config(text="Files & tools  ▾")
                    else:
                        actions.pack(fill="x", pady=(10, 0))
                        self.update_idletasks()
                        height = max(self.winfo_height(), self.winfo_reqheight())
                        self.geometry(f"{self.winfo_width()}x{height}")
                        files.config(text="Files & tools  ▴")

                files = button(summary_line, "Files & tools  ▾", toggle_files)
                files.pack(side="right")
                if (folder / "pairs.jsonl").is_file() or sample_files(weights.parent):
                    refine_line = row(panel, 8)
                    if (folder / "pairs.jsonl").is_file():
                        button(
                            refine_line, "Refine dataset", lambda: self.new_run(refine=folder)
                        ).pack(side="left", padx=(0, 8))
                    if sample_files(weights.parent):
                        button(
                            refine_line,
                            "Training previews",
                            lambda: show_samples(self, weights.parent),
                        ).pack(side="left")
        actions = row(panel, 12)
        if weights:
            actions.pack_forget()
            button(actions, "Show weights", lambda: reveal(weights)).pack(side="left", padx=(0, 8))
        if trigger:
            button(actions, "Copy trigger", lambda: self.copy_trigger(trigger)).pack(
                side="left", padx=(0, 8)
            )
        button(actions, "Run folder", lambda: reveal(folder)).pack(side="left")
        if model and model.is_file():
            button(actions, "Base model", lambda: reveal(model)).pack(side="left", padx=(8, 0))

    def compare_saved(self):
        if __package__:
            from .trainime_compare import read_events, worker_python
        else:
            from trainime_compare import read_events, worker_python

        if self.training or (
            self.comparison and self.comparison.winfo_exists() and self.comparison.process
        ):
            return messagebox.showinfo(
                "GPU in use", "Wait for the current job to finish.", parent=self
            )
        folder = self.runs[self.run_choice.current()]
        _, model, trigger, weights = run_details(folder)
        choices = checkpoint_choices(weights) if weights else []
        tests = list(saved_tests(self.runs, folder, model))
        if not tests or not choices:
            return messagebox.showinfo(
                "Compare with saved test",
                "Save a checkpoint grid at strength 1.0 using this base model first.",
                parent=self,
            )
        dialog = tk.Toplevel(self, bg=PAPER, padx=22, pady=18)
        dialog.title("Compare with saved test")
        dialog.transient(self)
        label(dialog, run_label(folder), 14, bold=True).pack(anchor="w")

        def picker(title, values=(), index=0):
            label(dialog, title, bold=True).pack(anchor="w", pady=(12, 4))
            field = ttk.Combobox(dialog, state="readonly", values=values, width=72)
            field.pack(fill="x")
            if values:
                field.current(index)
            return field

        suggested = checkpoint_suggestion(folder)[0]
        candidate = picker(
            "Checkpoint to test",
            [
                f"{step:,} steps" + ("    (suggested)" if step == suggested else "")
                for step, _ in choices
            ],
            next((i for i, (step, _) in enumerate(choices) if step == suggested), 0),
        )
        test = picker("Saved test", [t[0] for t in tests])
        baseline = picker("Compare against • strength 1.0")
        filters = row(dialog, 14)
        label(filters, "Prompt", bold=True).pack(side="left", padx=(0, 8))
        prompt = ttk.Combobox(filters, state="readonly", width=36)
        prompt.pack(side="left", fill="x", expand=True)
        label(filters, "Seed", bold=True).pack(side="left", padx=(14, 8))
        seed = ttk.Combobox(filters, state="readonly", width=13)
        seed.pack(side="left")
        status = label(dialog, "", color=MUTED)
        status.config(wraplength=520, justify="left")
        status.pack(anchor="w", pady=(14, 4))
        progress = ttk.Progressbar(dialog)
        actions = row(dialog, 10)

        def update(event=None):
            _, path, options, _ = tests[test.current()]
            selected = choices[candidate.current()][1]
            if not event or event.widget == test:
                baseline.config(values=[opt[0] for opt in options])
                baseline.current(
                    next((i for i, opt in enumerate(options) if opt[1] != selected), 0)
                )
                try:
                    saved = json.loads(path.read_text(encoding="utf-8"))
                    prompts = saved.get("prompts", [saved["settings"]["prompt"]])
                    seeds = saved.get("seeds", [saved["settings"]["seed"]])
                    labels = saved.get("prompt_labels", [])
                    names = [
                        f"{i + 1}  ·  {labels[i] if i < len(labels) else text[:48]}"
                        for i, text in enumerate(prompts)
                    ]
                except (OSError, ValueError, KeyError, TypeError):
                    start.config(state="disabled")
                    status.config(text="Cannot read the saved test. Select another one.")
                    return
                prompt.config(values=["All prompts", *names])
                seed.config(values=["All seeds", *seeds])
                prompt.current(0)
                seed.current(0)
            count = (1 if prompt.current() else len(prompt["values"]) - 1) * (
                1 if seed.current() else len(seed["values"]) - 1
            )
            same = selected == options[baseline.current()][1]
            start.config(state="disabled" if same else "normal")
            new = "1 new image" if count == 1 else f"{count} new images"
            if same:
                status.config(text="Choose two different checkpoints.")
            elif any(opt[1] == selected for opt in options):
                status.config(text="Reuse all saved images. No rendering needed.")
            else:
                status.config(
                    text=f"Up to {new}. Reuse {2 * count} saved images and any completed match."
                )

        def run():
            _, path, options, _ = tests[test.current()]
            selection = []
            if prompt.current() > 0:
                selection.extend(["--prompt-number", str(prompt.current())])
            if seed.current() > 0:
                selection.extend(["--seed", seed.get()])
            ticket = tempfile.NamedTemporaryFile(prefix="trainime-")
            try:
                process = subprocess.Popen(
                    [
                        str(worker_python()),
                        "-B",
                        "-u",
                        str(PROJECT / "scripts/matched_comparison.py"),
                        str(folder),
                        "--baseline",
                        str(options[baseline.current()][1]),
                        "--candidate",
                        str(choices[candidate.current()][1]),
                        "--grid",
                        str(path),
                        *selection,
                        "--ticket",
                        ticket.name,
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                    env=dict(os.environ, PYTHONUTF8="1"),
                )
            except OSError as error:
                ticket.close()
                return messagebox.showerror("Cannot start comparison", str(error), parent=dialog)
            events = queue.Queue()
            threading.Thread(target=read_events, args=(process, events), daemon=True).start()
            for field in (candidate, test, baseline, prompt, seed, start):
                field.config(state="disabled")
            progress.pack(before=actions, fill="x")
            status.config(text="Checking saved images and weights…")
            outcome = {}

            def stop():
                ticket.close()
                cancel.config(state="disabled")
                status.config(text="Stopping comparison…")

            def poll():
                while not events.empty():
                    event = events.get()
                    outcome.update(event)
                    if "exit" in event:
                        ticket.close()
                        dialog.destroy()
                        if outcome.get("cancelled"):
                            return
                        if event["exit"] or not outcome.get("result"):
                            return messagebox.showerror(
                                "Comparison failed",
                                outcome.get("error")
                                or "The worker stopped before saving the grid.",
                                parent=self,
                            )
                        self.show_run()
                        self.fit_home()
                        return self.compare(
                            folder,
                            model,
                            weights,
                            trigger,
                            grid=True,
                            history=Path(outcome["result"]) / "settings.json",
                        )
                    if "percent" in event:
                        progress["value"] = event["percent"]
                    if "message" in event and not ticket.closed:
                        status.config(text=event["message"])
                dialog.after(150, poll)

            dialog.protocol("WM_DELETE_WINDOW", stop)
            cancel.config(text="Stop", command=stop)
            dialog.after(150, poll)

        cancel = button(actions, "Cancel", dialog.destroy)
        cancel.pack(side="left")
        start = button(actions, "Compare", run, True)
        start.pack(side="right")
        for field in (candidate, test, baseline, prompt, seed):
            field.bind("<<ComboboxSelected>>", update)
        update()
        dialog.grab_set()

    def compare(self, folder, model, weights, trigger, grid=False, history=None):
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
                    if history and not self.comparison.process:
                        self.comparison.open_saved(history)
                return
            self.comparison.destroy()
        self.comparison = Comparison(self, folder, model, weights, trigger)
        self.comparison.set_mode(grid)
        if history:
            self.comparison.open_saved(history)

    def close(self):
        if self.training is not None:
            if messagebox.askyesno(
                "Training in progress",
                "Minimize Trainime and keep training? To stop this run, choose No "
                "and use Stop training.",
                parent=self,
            ):
                self.iconify()
            return
        if self.comparison and self.comparison.winfo_exists():
            self.comparison.close()
            if self.comparison.winfo_exists():
                return
        self.destroy()

    def copy_trigger(self, trigger):
        self.clipboard_clear()
        self.clipboard_append(trigger)
        self.status.config(text=f"Copied activation word: {trigger}")

    def export_lora(self, weights, trigger, suggested=None, *, owner=None, selected=None):
        choices = checkpoint_choices(weights)
        if not choices:
            return messagebox.showerror("Export LoRA", "No complete weights found.", parent=self)
        owner = owner or self
        dialog = tk.Toplevel(owner, bg=PAPER, padx=22, pady=20)
        dialog.title("Export LoRA")
        dialog.transient(owner)
        label(dialog, "Choose a training checkpoint", 14, bold=True).pack(anchor="w")
        select = ttk.Combobox(
            dialog,
            state="readonly",
            width=60,
            values=[
                f"{step:,} steps    ·    {path.name}"
                + ("  (suggested)" if step == suggested else "")
                for step, path in choices
            ],
        )
        select.pack(fill="x", pady=(10, 8))
        default = selected if selected is not None else suggested
        select.current(next((i for i, (step, _) in enumerate(choices) if step == default), 0))
        if trigger:
            label(dialog, f"Prompt word    {trigger}", 10, MUTED).pack(anchor="w")

        def save():
            source = choices[select.current()][1]
            dest = filedialog.asksaveasfilename(
                parent=dialog,
                title="Save LoRA to a new file",
                initialfile=source.name,
                initialdir=lora_destination(),
                defaultextension=".safetensors",
                filetypes=[("LoRA", "*.safetensors")],
            )
            if not dest:
                return
            try:
                with source.open("rb") as data, open(dest, "xb") as copy:
                    shutil.copyfileobj(data, copy)
            except FileExistsError:
                return messagebox.showerror(
                    "File already exists", "Choose another name to keep both files.", parent=dialog
                )
            except OSError as error:
                return messagebox.showerror("Cannot export LoRA", str(error), parent=dialog)
            dialog.destroy()
            self.status.config(text=f"LoRA saved to {dest}")
            reveal(Path(dest))

        actions = row(dialog, 18)
        button(actions, "Choose destination…", save, True).pack(side="right")
        button(actions, "Cancel", dialog.destroy).pack(side="left")
        dialog.grab_set()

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

    def new_run(self, export=None, *, dropped=None, refine=None, curated=None):
        self.show_library()
        if self.creating():
            return
        if self.comparison and self.comparison.winfo_exists() and self.comparison.process:
            return messagebox.showinfo(
                "GPU in use", "Wait for image generation to finish first.", parent=self
            )
        if self.training is not None:
            return messagebox.showinfo(
                "Trainime", "Training is already running. Follow progress here.", parent=self
            )
        selected = (
            refine
            or curated
            or dropped
            or export
            or filedialog.askdirectory(
                parent=self, title="Choose your image folder", mustexist=True
            )
        )
        if not selected:
            return
        dialog = tk.Toplevel(self, bg=PAPER, padx=24, pady=22)
        dialog.title("New LoRA")
        dialog.transient(self)
        title = (
            "Refine dataset" if refine else "Train from export" if export else "Train from folder"
        )
        if curated:
            title = "Train Ruth   /   Morph B"
        label(dialog, title, 15, bold=True).pack(anchor="w")
        location = label(dialog, run_label(refine) if refine else str(selected), color=MUTED)
        if curated:
            frames = ruth.read(curated / "selection.json")["frames"]
            location.config(
                text=f"{len(frames)} images   ·   {len({f['look'] for f in frames})} looks"
                "   ·   New LoRA from the base model"
            )
        location.configure(wraplength=540, justify="left")
        location.pack(anchor="w")

        def field(parent, caption, default):
            line = row(parent, 12)
            label(line, caption).pack(side="left", padx=(0, 16))
            value = tk.StringVar(dialog, value=default)
            ttk.Entry(line, textvariable=value, width=50).pack(side="right")
            return value

        default = re.sub(r"[^A-Za-z0-9_-]+", "-", Path(selected).name).strip("-_")
        if curated:
            default = "ruth-morph-b"
        base = BASE
        if refine:
            _, base, previous_word, previous_weights = run_details(refine)
            default = re.sub(r"-\d{8}-\d{4,6}$", "", default)
        name = field(dialog, "LoRA name", default or "dataset-lora")
        trigger = None if refine or curated else field(dialog, "Prompt word", "")
        mode = row(dialog, 14)
        label(mode, "Training preset", 10, bold=True).pack(side="left")
        presets = {
            "Character": "Learn one character. Clean up captions and add closer views "
            "to balance full-body shots.",
            "Style": "Learn a visual style across subjects. Keep the full composition and "
            "describe what changes between images.",
            "Concept": "Learn an object or idea. Use short captions and keep the original framing.",
            "Keep captions": "Use the prepared captions and original framing. "
            "The prompt word is optional.",
        }
        preset = ttk.Combobox(mode, state="readonly", values=list(presets))
        preset.set("Keep captions" if export else "Character")
        preset.pack(side="right")
        help_text = label(dialog, "", 10, MUTED)
        help_text.config(wraplength=510, justify="left")
        help_text.pack(anchor="w", pady=(7, 0))

        def explain(event=None):
            text = presets[preset.get()]
            if preset.get() != "Keep captions":
                text += " A blank prompt word uses a shared caption ID or the LoRA name."
            help_text.config(text=text)

        preset.bind("<<ComboboxSelected>>", explain)
        explain()
        review = tk.BooleanVar(dialog, value=bool(refine))
        references = []
        reduce_head = tk.BooleanVar(dialog)
        if curated:
            mode.pack_forget()
            help_text.config(
                text=f"Prompt word    {ruth.TRIGGER}\n"
                "Uses the selected captions and original framing. White backgrounds "
                "get less weight. Previous runs stay intact."
            )
        if refine:
            mode.pack_forget()
            help_text.config(
                text=(
                    f"Prompt word    {previous_word or 'none'}\n"
                    "Choose images and edit captions on a copy of this training set. "
                    "Your previous run stays intact. Training waits for you to continue."
                )
            )
            extra = row(dialog, 10)

            def choose_references():
                paths = filedialog.askopenfilenames(
                    parent=dialog,
                    title="Choose full-body originals",
                    filetypes=[("Images", "*.png *.jpg *.jpeg *.webp")],
                )
                if paths:
                    references[:] = paths
                    count.config(text=f"{len(paths)} selected")

            button(extra, "Add full-body references…", choose_references).pack(side="left")
            count = label(extra, "Optional", color=MUTED)
            count.pack(side="left", padx=10)

            def clear_references():
                references.clear()
                count.config(text="Optional")

            button(extra, "Clear", clear_references).pack(side="right")
            tk.Checkbutton(
                dialog,
                text="Reduce head weight on added images with different hairstyles",
                variable=reduce_head,
                bg=PAPER,
            ).pack(anchor="w")
        else:
            tk.Checkbutton(
                dialog, text="Review images and captions before training", variable=review, bg=PAPER
            ).pack(anchor="w", pady=(10, 0))
        quick = tk.BooleanVar(dialog, value=True)
        start_from = None
        if refine and previous_weights:
            checkpoints = checkpoint_choices(previous_weights)
            start_row = row(dialog, 8)
            label(start_row, "Start from", bold=True).pack(side="left")
            options = ["Base model"] + [f"Continue from {step:,} steps" for step, _ in checkpoints]
            start_from = ttk.Combobox(start_row, state="readonly", width=36, values=options)
            start_from.current(0)
            start_from.pack(side="right")

        def change_speed():
            if curated and quick.get():
                count = min(750, 30 * len(frames))
                steps.set(str(count))
                speed_note.config(
                    text=f"{count} steps at 768 px. Preview the portrait and the walking pose "
                    f"every {count // 3} steps."
                )
                return
            if start_from and start_from.current() > 0:
                steps.set("180")
                kind = "Training previews only." if quick.get() else "Render a grid afterward."
                speed_note.config(text=f"180 additional steps in a separate run. {kind}")
                return
            steps.set("750" if quick.get() else "2000")
            speed_note.config(
                text=(
                    "Up to 750 steps at 768 px. Reuse live previews to choose a checkpoint."
                    if quick.get()
                    else "2,000 steps by default. Render a matched grid after training."
                )
            )

        tk.Checkbutton(
            dialog, text="Quick run", variable=quick, command=change_speed, bg=PAPER
        ).pack(anchor="w", pady=(10, 0))
        speed_note = label(dialog, "", 10, MUTED)
        speed_note.config(wraplength=510, justify="left")
        speed_note.pack(anchor="w")
        advanced = tk.Frame(dialog, bg=PAPER)
        existing = tk.BooleanVar(dialog)
        if not export and not refine and not curated:
            tk.Checkbutton(
                advanced, text="Use existing captions only", variable=existing, bg=PAPER
            ).pack(anchor="w", pady=(10, 0))
        steps = field(advanced, "Training steps", "2000")
        model = field(advanced, "SDXL epsilon model", str(base))
        if start_from:
            start_from.bind("<<ComboboxSelected>>", lambda _: change_speed())
        change_speed()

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
            if quick.get() and int(steps.get()) > 750:
                return messagebox.showerror(
                    "Quick run", "Uncheck Quick run to train beyond 750 steps.", parent=dialog
                )
            source = ["--run", selected] if export else [selected]
            if refine:
                source = ["--refine-run", str(refine)]
                if start_from and start_from.current() > 0:
                    source.extend(
                        ["--from-checkpoint", str(checkpoints[start_from.current() - 1][1])]
                    )
                if references:
                    source.extend(["--body-references", *references])
                    if reduce_head.get():
                        source.append("--reduce-head-weight")
            elif curated:
                source.extend(["--preset", "curated", "--trigger", ruth.TRIGGER])
            elif preset.get() == "Character":
                source.append("--character")
            elif preset.get() in ("Style", "Concept"):
                source.extend(["--preset", preset.get().lower()])
            else:
                source.extend(["--preset", "keep"])
            if existing.get():
                source.extend(["--captions", "existing"])
            if review.get():
                source.append("--review-before-training")
            if quick.get():
                source.append("--quick")
            output = TRAINING / f"{name.get()}-{datetime.now():%Y%m%d-%H%M%S}"
            cmd = [
                *trainer(),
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
            if trigger and trigger.get().strip():
                cmd.extend(["--trigger", trigger.get().strip()])
            self.start_training(cmd, output)
            dialog.destroy()

        def toggle():
            if advanced.winfo_manager():
                advanced.pack_forget()
                more.config(text="Advanced settings  ▾")
            else:
                advanced.pack(before=actions, fill="x")
                more.config(text="Advanced settings  ▴")

        button(advanced, "Choose model", browse).pack(anchor="e", pady=(8, 0))
        actions = row(dialog, 18)
        more = button(actions, "Advanced settings  ▾", toggle)
        more.pack(side="left")
        button(actions, "Review a copy" if refine else "Start training", start, True).pack(
            side="right"
        )
        if dropped:
            start()
            return
        dialog.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - dialog.winfo_reqwidth()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - dialog.winfo_reqheight()) // 2
        dialog.geometry(f"+{max(0, x)}+{max(0, y)}")
        dialog.grab_set()

    def start_training(self, command, output):
        log = HOME / "logs" / f"{output.name}.log"
        log.parent.mkdir(exist_ok=True, parents=True)
        env = dict(
            os.environ, PYTHONPATH=str(PROJECT / "src"), PYTHONUTF8="1", PYTHONUNBUFFERED="1"
        )
        with log.open("xb") as stream:
            self.training = subprocess.Popen(
                command,
                cwd=PROJECT,
                env=env,
                stdout=stream,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        self.library.pack_forget()
        name = command[command.index("--name") + 1]
        model_dir = output / "weights" / name
        panel = tk.Frame(self, bg=PAPER, padx=20, pady=18)
        panel.pack(before=self.status, fill="x", padx=24, pady=(18, 0))
        head = row(panel)
        stage = label(head, "Preparing", 13, ACCENT, True)
        stage.pack(side="left")
        count = label(head, "", 11, INK, True)
        count.pack(side="right")
        label(panel, name, 11, MUTED).pack(anchor="w", pady=(4, 0))
        bar = ttk.Progressbar(panel, mode="determinate")
        bar.pack(fill="x", pady=14)
        message = label(panel, "Preparing images and captions…")
        message.config(justify="left", wraplength=650)
        message.pack(anchor="w")
        actions = row(panel, 16)
        stopping = output / "stop.request"
        proceed = output / "continue.request"
        self.status.config(text="Training stays on this computer. You can minimize this window.")

        def cancel():
            if (
                messagebox.askyesno(
                    "Stop training?",
                    "End this run? Finished checkpoints and your source images will be kept.",
                    parent=self,
                )
                and self.training is not None
            ):
                stopping.touch()
                stop.config(state="disabled")

        def review():
            view_training_pairs(self, output, training_pairs(output), editing=True)

        def accept():
            proceed.touch()
            inspect.config(state="disabled")
            resume.config(state="disabled")
            stop.config(state="disabled")

        stop = button(actions, "Stop training", cancel)
        stop.config(state="disabled")
        stop.pack(side="right")
        button(actions, "Show log", lambda: reveal(log)).pack(side="right", padx=8)
        inspect = button(actions, "Review training data", review, True)
        resume = button(actions, "Continue training", accept)
        previews = button(actions, "View previews", lambda: show_samples(self, model_dir), True)
        self.fit_home()

        def progress():
            try:
                return json.loads((output / "progress.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return {}

        def poll():
            data = progress()
            phase = data.get("stage", "")
            if self.training.poll() is None:
                if stopping.exists():
                    stage.config(text="Stopping…")
                    message.config(text="Waiting for the trainer to close.")
                    inspect.pack_forget()
                    resume.pack_forget()
                else:
                    if output.is_dir():
                        stop.config(state="normal")
                    if phase:
                        stage.config(text=phase)
                        message.config(text=data.get("message", ""))
                        step, total = data.get("step") or 0, data.get("total") or 0
                        if total:
                            bar.config(value=step, maximum=total)
                            count.config(
                                text=f"{step}%"
                                if phase == "Preview"
                                else f"{step:,} of {total:,} steps"
                            )
                        else:
                            count.config(text="")
                    if phase == "Review" and not proceed.exists():
                        inspect.pack(side="left")
                        resume.pack(side="left", padx=8)
                        self.status.config(
                            text="Paused for review. Continue when the training set is ready."
                        )
                    elif inspect.winfo_manager():
                        inspect.pack_forget()
                        resume.pack_forget()
                        self.status.config(
                            text="Training stays on this computer. You can minimize this window."
                        )
                    if sample_files(model_dir) and not previews.winfo_manager():
                        previews.pack(side="left")
                self.after(1000, poll)
                return
            result = self.training.returncode
            self.training = None
            panel.destroy()
            self.library.pack(before=self.status, fill="x")
            self.refresh()
            if output in self.runs:
                self.run_choice.current(self.runs.index(output))
                self.show_run()
            if phase == "Stopped" or (result and stopping.exists()):
                self.status.config(text="Training stopped. Any completed checkpoints were kept.")
            elif result:
                detail = data.get("message") if phase == "Failed" else None
                if not detail:
                    lines = log.read_text(encoding="utf-8", errors="replace").strip().splitlines()
                    detail = lines[-1][-350:] if lines else "No error details available."
                self.status.config(text=f"Training failed. {detail}")
                if messagebox.askyesno(
                    "Training failed", f"{detail}\n\nShow the log in Explorer?", parent=self
                ):
                    reveal(log)
            else:
                self.status.config(
                    text=data.get("message")
                    or "Training finished. Choose Export LoRA to save a copy."
                )
            self.fit_home()

        self.after(500, poll)

    def launch(self, command):
        process = subprocess.Popen(
            command, cwd=PROJECT, creationflags=subprocess.CREATE_NEW_CONSOLE
        )
        self.status.config(
            text="Keep the review console open while editing. Press Ctrl+C there to stop."
        )

        def poll():
            if process.poll() is None:
                self.after(1500, poll)
                return
            self.refresh()
            if process.returncode:
                self.status.config(
                    text=f"{command[1]} stopped. Check the run folder and Trainime logs."
                )
                if (HOME / "logs").is_dir():
                    reveal(HOME / "logs")
            else:
                self.status.config(text="Reviewer closed. Reopen it with Review captions.")

        self.after(1500, poll)


if __name__ == "__main__":
    folder = Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else None
    Home(dropped=folder if folder and folder.is_dir() else None).mainloop()
