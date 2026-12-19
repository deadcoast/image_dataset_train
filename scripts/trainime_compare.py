"""Compare a training run against its own SDXL base inside Trainime."""

import base64
import io
import json
import os
import queue
import secrets
import subprocess
import tempfile
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

if __package__:
    from . import compare_sdxl as engine
    from .trainime_grid import GridBrowser, edit_cases, edit_grid, place_dialog
    from .trainime_home import (
        ACCENT,
        INK,
        MUTED,
        PAPER,
        WASH,
        button,
        checkpoint_suggestion,
        label,
        reveal,
        row,
        run_details,
    )
else:
    import compare_sdxl as engine
    from trainime_grid import GridBrowser, edit_cases, edit_grid, place_dialog
    from trainime_home import (
        ACCENT,
        INK,
        MUTED,
        PAPER,
        WASH,
        button,
        checkpoint_suggestion,
        label,
        reveal,
        row,
        run_details,
    )


BODY_PRESETS = {
    "Small · slim": "short stature, thin arms, thin legs, narrow hips, small breasts",
    "Small · soft": "small frame, short stature, small breasts, soft waist, rounded hips",
    "Medium · natural": (
        "average height, small breasts, straight waist, straight hips, slender legs"
    ),
    "Medium · soft": "average height, small breasts, soft belly, rounded hips, plump thighs",
    "Medium · long limbs": (
        "medium build, lean, tall stature, slender neck, small breasts, long legs"
    ),
}

# The standing thigh cue exaggerated the side silhouette and lifted the back
# foot in the walking tests. Keep the waist and hip cues across both views.
WALKING_SOFT = BODY_PRESETS["Medium · soft"].replace("plump thighs", "soft thighs")

BUILD_SETS = {
    "All five builds • one prompt per row": tuple(BODY_PRESETS),
    "Medium pair • natural and soft": ("Medium · natural", "Medium · soft"),
}


def build_name(prompt):
    """Recognize saved Medium rows from before the small-bust presets."""
    for name, cues in BODY_PRESETS.items():
        if cues in prompt:
            return name
    if "average height, average build, medium breasts, smooth midriff" in prompt:
        return "Medium · natural"
    if WALKING_SOFT in prompt or "medium build, soft waist, medium breasts" in prompt:
        return "Medium · soft"
    return None


SOFT_CONTOURS = (
    "muscular female, abs, thick thighs, muscular legs, broad shoulders, wide hips, large breasts"
)


def softer_contours(negative):
    """Append missing exclusions only when the user applies a body preset."""
    have = {x.strip().lower().replace("_", " ") for x in negative.split(",")}
    missing = [x for x in SOFT_CONTOURS.split(", ") if x not in have]
    return ", ".join(filter(None, [negative.strip().rstrip(","), *missing]))


BODY_DETAILS = {
    "Height": ("short stature", "average height", "tall stature"),
    "Neck": ("short neck", "slender neck", "average neck length"),
    "Upper chest": ("narrow ribcage", "shallow chest", "moderate chest depth"),
    "Bust": ("small breasts", "medium breasts"),
    "Hips": ("narrow hips", "straight hips", "rounded hips"),
    "Glutes": ("slim glutes", "firm glutes", "rounded glutes"),
    "Thighs": ("thin legs", "slender legs", "toned thighs", "soft thighs", "plump thighs"),
    "Limbs": ("compact limbs", "balanced limbs", "long legs"),
}


BODY_VIEWS = {
    "Front": "standing, front view, arms at sides",
    "Side view": "from side, profile, facing left, standing sideways, looking straight ahead",
    "Rear three-quarter": "from behind, standing, looking back",
    "Walking": (
        "from side, walking, facing right, looking ahead, "
        "heel down, trailing toes on ground, contact shadow"
    ),
}


def full_body_prompt(prompt, preset, overrides=None, view=None):
    """Change exact framing and build tags only, keeping the scene and trigger intact."""
    framing = {
        "head and shoulders portrait",
        "upper body portrait",
        "portrait",
        "upper body",
        "cowboy shot",
        "close-up",
        "close up",
        "full body",
        "feet in frame",
        "feet visible",
        "solo",
        "empty hands",
        "standing",
        "mature adult",
    }
    conflicting = {
        "large frame",
        "large breasts",
        "huge breasts",
        "large bust",
        "large hips",
        "wide hips",
        "large ass",
        "huge ass",
        "thick thighs",
        "wide shoulders",
        # Strip previous preset cues when applying a new build to a saved prompt.
        "compact build",
        "average build",
        "smooth midriff",
        "pear-shaped figure",
        "slim build",
        "athletic",
        "fit",
        "toned",
        "muscular",
        "muscular legs",
        "defined abs",
        "abs",
        "defined shoulders",
        "defined calves",
        "lean",
        "narrow shoulders",
        "long neck",
        "long arms",
    }
    replace = (
        framing
        | conflicting
        | {tag for tags in BODY_PRESETS.values() for tag in tags.split(", ")}
        | {tag for group in BODY_DETAILS.values() for tag in group}
    )
    if view:
        replace.update(tag for tags in BODY_VIEWS.values() for tag in tags.split(", "))
        replace.update(
            {
                "looking at viewer",
                "mid-stride",
                "side view",
                "profile",
                "three-quarter view",
                "seated",
                "sitting",
                "kneeling",
                "lying",
                "crouching",
                "running",
            }
        )
    tags = [part.strip() for part in prompt.split(",") if part.strip()]
    keys = [tag.lower().replace("_", " ") for tag in tags]
    keep = [tag for tag, key in zip(tags, keys, strict=True) if key not in replace]
    words = set(" ".join(keys).split())
    cues = ["solo", "full body"]
    poses = (
        "sitting seated kneeling squatting crouching lying reclining jumping dancing walking "
        "running striding floating riding swimming lunging leaning"
    )
    # Clothing names such as "running shorts" do not describe the pose.
    pose_words = set(
        " ".join(keys).replace("running shorts", "").replace("running shoes", "").split()
    )
    if view:
        cues.append(BODY_VIEWS[view])
    elif pose_words.isdisjoint(poses.split()) and not {
        "on back",
        "on side",
        "on stomach",
    }.intersection(keys):
        cues.append("standing")
    cues.append("feet visible")
    if view != "Side view" and not words.intersection({"holding", "carrying", "gripping"}):
        cues.append("empty hands")
    walking = view == "Walking" or (not view and "walking" in keys)
    tags = WALKING_SOFT if walking and preset == "Medium · soft" else BODY_PRESETS[preset]
    build = tags.split(", ")
    for group, value in (overrides or {}).items():
        if value in BODY_DETAILS[group]:
            build = [tag for tag in build if tag not in BODY_DETAILS[group]]
            build.append(value)
    cues.extend(build)
    if not any("adult" in key.split() for key in keys if key != "mature adult"):
        cues.insert(0, "mature adult")
    if not words.intersection({"anime", "illustration", "painting", "sketch", "drawing"}):
        keep.append("anime illustration")
    # Keep the character trigger first, with body cues before long scene descriptions.
    keep[1:1] = cues
    return ", ".join(keep)


def edit_body(owner):
    area = owner.texts["prompt"]
    line = area.index("insert").split(".")[0]
    start, end = (f"{line}.0", f"{line}.end") if owner.is_grid else ("1.0", "end-1c")
    original = area.get(start, end)
    dialog = tk.Toplevel(owner, bg=PAPER, padx=18, pady=16)
    dialog.title("Trainime   /   Full-body presets")
    dialog.transient(owner)
    label(dialog, "Adult proportions", 14, bold=True).pack(anchor="w")
    scope = f"Editing line {line}." if owner.is_grid else "Only the prompt changes."
    label(dialog, f"{scope}   Seeds and saved results stay the same.", 10, MUTED).pack(
        anchor="w", pady=(3, 12)
    )
    names = list(BODY_PRESETS)
    if owner.is_grid:
        names.extend(BUILD_SETS)
    choice = ttk.Combobox(dialog, values=names, state="readonly")
    choice.current(names.index(build_name(original) or names[0]))
    choice.pack(fill="x")
    angle = ttk.Combobox(dialog, values=["Keep current pose", *BODY_VIEWS], state="readonly")
    angle.current(0)
    angle.pack(fill="x", pady=(6, 0))
    walking = tk.BooleanVar(dialog)
    walk_option = tk.Checkbutton(
        dialog,
        variable=walking,
        bg=PAPER,
        activebackground=PAPER,
        text="Set the walking pose with 6 base-only steps for the whole comparison",
    )
    soften = tk.BooleanVar(dialog, value=True)
    tk.Checkbutton(
        dialog,
        variable=soften,
        bg=PAPER,
        activebackground=PAPER,
        text="Add muscle and bulk exclusions to the shared negative prompt",
    ).pack(anchor="w", pady=(4, 0))
    details = {}
    for index, (name, options) in enumerate(BODY_DETAILS.items()):
        if index % 2 == 0:
            line_box = row(dialog, 7)
        label(line_box, name, 9).pack(side="left", padx=(8 if index % 2 else 0, 4))
        field = ttk.Combobox(line_box, values=("Use preset", *options), state="readonly", width=21)
        field.current(0)
        field.pack(side="left", expand=True, fill="x")
        details[name] = field
    label(dialog, "Edit the proposed prompt", 10, bold=True).pack(anchor="w", pady=(12, 4))
    preview = tk.Text(
        dialog,
        width=58,
        height=8,
        wrap="word",
        bg=WASH,
        fg=INK,
        font=("Segoe UI", 10),
        relief="flat",
        padx=8,
        pady=6,
        undo=True,
    )
    preview.pack(fill="both", expand=True)
    add = tk.BooleanVar(dialog)
    if owner.is_grid:
        tk.Checkbutton(
            dialog,
            text="Keep the original and add below it",
            variable=add,
            bg=PAPER,
            activebackground=PAPER,
            fg=INK,
            cursor="hand2",
        ).pack(anchor="w", pady=(8, 0))

    def refresh(event=None):
        builds = BUILD_SETS.get(choice.get())
        view = angle.get() if angle.current() else None
        if event and event.widget == angle:
            walking.set(view == "Walking")
            if walking.get():
                walk_option.pack(after=angle, anchor="w")
            else:
                walk_option.pack_forget()
        for field in details.values():
            field.configure(state="disabled" if builds else "readonly")
        if builds:
            value = "\n".join(full_body_prompt(original, key, view=view) for key in builds)
        else:
            overrides = {key: field.get() for key, field in details.items() if field.current() > 0}
            value = full_body_prompt(original, choice.get(), overrides, view)
        preview.replace("1.0", "end-1c", value)

    def apply():
        edited = preview.get("1.0", "end-1c").strip()
        values = [p.strip() for p in edited.splitlines() if p.strip()]
        if not values or (owner.is_grid and choice.get() in BODY_PRESETS and len(values) > 1):
            return messagebox.showerror(
                "Check prompt", "Enter a prompt for this row.", parent=dialog
            )
        if owner.is_grid:
            others = [
                p.strip()
                for i, p in enumerate(area.get("1.0", "end-1c").splitlines(), 1)
                if add.get() or i != int(line)
            ]
            if len(values) != len(set(values)) or set(values).intersection(others):
                return messagebox.showerror(
                    "Check prompt", "This prompt is already in the grid.", parent=dialog
                )
            edited = "\n".join(values)
        if walking.get():
            steps = owner.inputs["steps"].get()
            if not steps.isdigit() or int(steps) <= 6:
                return messagebox.showerror(
                    "Check sampling steps",
                    "Increase sampling steps above 6 or clear the walking pose option.",
                    parent=dialog,
                )
            owner.inputs["pose_steps"].set("6")
        if soften.get():
            avoid = owner.texts["negative_prompt"]
            current = avoid.get("1.0", "end-1c")
            updated = softer_contours(current)
            if current != updated:
                avoid.edit_separator()
                avoid.replace("1.0", "end-1c", updated)
                avoid.edit_separator()
        area.edit_separator()
        if add.get():
            area.insert(end, "\n" + edited)
        else:
            area.replace(start, end, edited)
        area.edit_separator()
        area.mark_set("insert", f"{int(line) + 1}.0" if add.get() else start)
        area.see("insert")
        dialog.destroy()
        area.focus_set()

    choice.bind("<<ComboboxSelected>>", refresh)
    angle.bind("<<ComboboxSelected>>", refresh)
    for field in details.values():
        field.bind("<<ComboboxSelected>>", refresh)
    refresh()
    footer = row(dialog, 12)
    button(footer, "Apply prompt", apply, True).pack(side="right")
    button(footer, "Cancel", dialog.destroy).pack(side="right", padx=6)
    label(footer, "Ctrl+Z undoes prompt edits", 9, MUTED).pack(side="left")
    dialog.bind("<Escape>", lambda _: dialog.destroy())
    place_dialog(dialog, owner)


def worker_python():
    root = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "MIVIM/LoRA Pipeline/trainer"
    return Path(
        os.environ.get("TRAINIME_INFERENCE_PYTHON") or root / "ai-toolkit/.venv/Scripts/python.exe"
    )


def read_events(process, events):
    # Drain the pipe even while Tk is displaying a dialog or resizing the previews.
    with process.stdout:
        for line in process.stdout:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict):
                events.put(event)
    events.put({"exit": process.wait()})


class PairView(tk.Canvas):
    """The divider and linked 1:1 view operate on the original image pair in memory."""

    def __init__(self, parent):
        super().__init__(parent, bg=WASH, highlightthickness=0, width=200, height=200)
        self.images = None
        self.mode = "Side by side"
        self.fraction = 0.5
        self.center = (0.5, 0.5)
        self.timer = None
        self.bind("<Configure>", self.resize)
        self.bind("<Button-1>", self.move_view)
        self.bind("<B1-Motion>", self.move_view)

    def resize(self, event):
        if self.timer:
            self.after_cancel(self.timer)
        self.timer = self.after(60, self.draw)

    def show(self, images, keep_view=False):
        self.images = images
        if not keep_view:
            self.fraction = 0.5
            self.center = (0.5, 0.5)
        self.draw()

    def move_view(self, event):
        if not self.images:
            return
        if self.mode == "Wipe":
            if not self.scaled:
                self.draw()
                if not self.scaled:
                    return
            self.fraction = min(1, max(0, (event.x - self.left) / self.scaled[0].width))
            self.draw_wipe()
        elif self.mode == "1:1":
            if event.type == tk.EventType.ButtonPress:
                self.start = event.x, event.y, self.center
                return
            if not hasattr(self, "start"):
                return
            x, y, (cx, cy) = self.start
            w, h = self.images[0].size
            self.center = (
                min(1, max(0, cx + (x - event.x) / w)),
                min(1, max(0, cy + (y - event.y) / h)),
            )
            self.draw()

    def draw(self):
        self.delete("all")
        self.scaled = []
        self.refs = []
        self.overlay = None
        if not self.images:
            return
        width, height = self.winfo_width(), self.winfo_height()
        wipe = self.mode == "Wipe"
        self.config(cursor="sb_h_double_arrow" if wipe else "fleur" if self.mode == "1:1" else "")
        cell = width if wipe or len(self.images) == 1 else (width - 12) // 2
        if cell < 2 or height < 2:
            return
        w, h = self.images[0].size
        if self.mode == "1:1":
            cw, ch = min(w, cell), min(h, height)
            x = max(0, min(w - cw, round(self.center[0] * w - cw / 2)))
            y = max(0, min(h - ch, round(self.center[1] * h - ch / 2)))
            self.scaled = [image.crop((x, y, x + cw, y + ch)) for image in self.images]
        else:
            ratio = min(cell / w, height / h)
            target = (max(1, round(w * ratio)), max(1, round(h * ratio)))
            self.scaled = [image.resize(target, Image.Resampling.LANCZOS) for image in self.images]
        self.left = (cell - self.scaled[0].width) // 2
        self.top = (height - self.scaled[0].height) // 2
        for index, image in enumerate(self.scaled):
            if wipe and index == 0:
                continue
            self.refs.append(ImageTk.PhotoImage(image, master=self))
            self.create_image(
                self.left + (0 if wipe else index * (cell + 12)),
                self.top,
                anchor="nw",
                image=self.refs[-1],
            )
        if wipe:
            self.draw_wipe()

    def draw_wipe(self):
        self.delete("divider")
        if not self.scaled:
            return
        image = self.scaled[0]
        cut = round(image.width * self.fraction)
        if cut:
            self.overlay = ImageTk.PhotoImage(image.crop((0, 0, cut, image.height)), master=self)
            self.create_image(self.left, self.top, image=self.overlay, anchor="nw", tags="divider")
        x = self.left + cut
        mid = self.top + image.height // 2
        self.create_line(
            x, self.top, x, self.top + image.height, fill=PAPER, width=3, tags="divider"
        )
        self.create_oval(
            x - 15, mid - 15, x + 15, mid + 15, fill=INK, outline=PAPER, width=2, tags="divider"
        )
        self.create_text(
            x, mid, text="↔", font=("Segoe UI", 13, "bold"), fill=PAPER, tags="divider"
        )


class Comparison(tk.Toplevel):
    def __init__(self, home, folder, model, weights, trigger):
        super().__init__(home, bg=WASH)
        self.home, self.folder, self.model = home, folder, model
        self.process = self.current = None
        self.is_grid = False
        self.grid_folder = None
        self.drafts = {}
        self.run_name = engine.run_label(folder)
        self.title(f"Trainime    /    Compare    /    {self.run_name}")
        self.geometry(
            f"{min(1370, self.winfo_screenwidth() - 60)}x{min(880, self.winfo_screenheight() - 95)}"
        )
        self.minsize(1024, 635)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _: self.hide())
        self.inputs = {}
        self.texts = {}
        self.setup_header()
        self.body = tk.Frame(self, bg=WASH)
        self.body.pack(fill="both", expand=True)
        self.setup_controls(weights, trigger)
        self.setup_preview()
        self.board = GridBrowser(self.body, PairView, self.use_cell, self.export_selected)
        self.latest_grid = button(
            self.board.intro, "Open latest grid", lambda: self.open_saved(self.saved[0]), True
        )
        self.last_button = button(
            self.empty, "Open latest pair", lambda: self.open_pair(self.saved[0]), True
        )
        self.refresh_history()
        self.cover = tk.Frame(self, bg=INK)
        button(self.cover, "Reveal workspace", self.reveal_workspace, True).place(
            relx=0.5, rely=0.5, anchor="center"
        )
        self.after_idle(self.focus_set)

    def setup_header(self):
        header = tk.Frame(self, bg=INK, padx=16, pady=10)
        header.pack(fill="x")
        button(header, "Hide   Esc", self.hide).pack(side="right")
        self.settings_button = button(
            header, "Close settings", lambda: self.show_settings(not self.settings_open)
        )
        self.settings_button.pack(side="right", padx=8)
        history = tk.Frame(header, bg=INK)
        history.pack(side="right", padx=(10, 6))
        self.history_label = label(history, "Saved pairs", 9, "#b4d4d2", True)
        self.history_label.pack(anchor="w", pady=(0, 2))
        self.history = ttk.Combobox(history, width=39, state="readonly")
        self.history.pack()
        # Opening saved images should always be a deliberate choice.
        self.history.bind("<MouseWheel>", lambda _: "break")
        self.history.bind(
            "<<ComboboxSelected>>", lambda _: self.open_saved(self.saved[self.history.current()])
        )
        self.pair_tab = button(header, "Base vs LoRA", lambda: self.set_mode(False), True)
        self.grid_tab = button(header, "Checkpoint grid", lambda: self.set_mode(True))
        for tab in (self.pair_tab, self.grid_tab):
            tab.config(padx=11)
            tab.pack(side="right", padx=(0, 3))
        identity = tk.Frame(header, bg=INK)
        identity.pack(side="left", expand=True, fill="x", padx=(0, 8))
        label(identity, "TRAINIME    /    COMPARE", 9, "#a4e0db", True).pack(anchor="w")
        label(identity, self.run_name, 15, PAPER, True).pack(fill="x")

    def discover_checkpoints(self, weights):
        """List sibling LoRAs trained against this same base, keeping full path identity."""
        self.available = {}
        self.adapters = {}
        self.checkpoints = {}
        runs = {self.folder: weights}
        for path in sorted(self.folder.parent.glob("*/training.json")):
            folder = path.parent
            if folder == self.folder or folder.resolve().parent != self.folder.parent.resolve():
                continue
            try:
                _, base, _, candidate = run_details(folder)
                if candidate and base.resolve() == self.model.resolve():
                    runs[folder] = candidate
            except (OSError, ValueError, TypeError, KeyError, IndexError):
                continue
        meta = json.loads((self.folder / "training.json").read_text(encoding="utf-8")).get(
            "meta", {}
        )
        baseline = None
        for folder in sorted(runs, key=lambda path: path.name != meta.get("compare_to")):
            current = runs[folder]
            name = engine.run_label(folder)
            if folder.name == meta.get("compare_to"):
                baseline = current
                name = meta.get("compare_to_label") or name
            steps = {}
            for path in sorted(current.parent.glob("*.safetensors")):
                try:
                    step = engine.saved_step(path)
                except (OSError, ValueError, TypeError, KeyError, IndexError):
                    continue
                if step not in steps or path == current:
                    steps[step] = path
            for step, path in sorted(steps.items()):
                text = f"{name}  ·  {step:,} training steps"
                if text in self.adapters:
                    text += f"  ({folder.name})"
                self.adapters[text] = path
                self.checkpoints[path] = text
                if folder == self.folder:
                    self.available[step] = path
        self.selected = []
        if self.available:
            last = max(self.available)
            middle = min(self.available, key=lambda step: abs(step - last / 2))
            self.selected = [self.available[step] for step in sorted({middle, last})]
            if baseline in self.checkpoints:
                self.selected = [baseline, self.available[last]]
        self.grid_options = list(self.adapters.items())

    def show_settings(self, show):
        if self.process or self.settings_open == show:
            return
        self.settings_open = show
        if show:
            self.sidebar.pack(
                side="left", fill="y", before=self.board if self.is_grid else self.preview
            )
            self.settings_canvas.yview_moveto(0)
        else:
            self.sidebar.pack_forget()
        self.settings_button.config(text="Close settings" if show else "Show settings")

    def setup_sidebar(self):
        self.settings_open = True
        self.sidebar = tk.Frame(self.body, bg=PAPER)
        self.sidebar.pack(side="left", fill="y")
        self.footer = tk.Frame(self.sidebar, bg=PAPER, padx=16, pady=10)
        self.footer.pack(side="bottom", fill="x")
        tk.Frame(self.sidebar, bg="#d9e2e8", height=1).pack(side="bottom", fill="x")
        canvas = self.settings_canvas = tk.Canvas(
            self.sidebar, bg=PAPER, highlightthickness=0, width=304, height=100, yscrollincrement=24
        )
        bar = ttk.Scrollbar(self.sidebar, command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        canvas.pack(fill="both", expand=True)
        panel = tk.Frame(canvas, bg=PAPER, padx=16, pady=14)
        item = canvas.create_window(0, 0, anchor="nw", window=panel)
        panel.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(item, width=e.width))

        def scroll(event):
            if str(event.widget).startswith(str(canvas)) and not isinstance(event.widget, tk.Text):
                canvas.yview_scroll(-int(event.delta / 120), "units")

        self.bind("<MouseWheel>", scroll)
        return panel

    def text_field(self, panel, key, height):
        area_box = row(panel, 4)
        area = tk.Text(
            area_box,
            width=14,
            height=height,
            wrap="word",
            undo=True,
            font=("Segoe UI", 10),
            fg=INK,
            bg="#f5f8fa",
            padx=8,
            pady=5,
            relief="flat",
            highlightthickness=1,
            highlightbackground="#cbd7dd",
            highlightcolor=ACCENT,
        )
        scroll = ttk.Scrollbar(area_box, command=area.yview)
        scroll.pack(side="right", fill="y")
        area.config(yscrollcommand=scroll.set)
        area.pack(fill="x", expand=True)
        self.texts[key] = area

    def input_field(self, parent, key, title):
        field = tk.Frame(parent, bg=PAPER)
        field.pack(side="left", fill="x", expand=True, padx=(0, 4))
        title_label = label(field, title, 10, INK, True)
        title_label.pack(anchor="w", pady=(0, 3))
        var = self.inputs[key] = tk.StringVar(self)
        if key in ("size", "sampler"):
            choices = engine.SIZES if key == "size" else engine.SAMPLERS
            editor = ttk.Combobox(
                field, textvariable=var, values=choices, width=11, state="readonly"
            )
        else:
            if key == "seed":
                self.seed_title = title_label
                self.dice = button(field, "Randomize", self.random_seed)
                self.dice.config(pady=2, padx=8)
                self.dice.pack(side="right", padx=(4, 0))
            editor = ttk.Entry(field, textvariable=var, width=9)
        editor.pack(fill="x", expand=True)
        return field

    def toggle_advanced(self):
        if self.advanced.winfo_manager():
            self.advanced.pack_forget()
            self.advanced_button.config(text="+  Advanced settings")
            self.settings_canvas.yview_moveto(0)
        else:
            self.advanced.pack(fill="x")
            self.advanced_button.config(text="−  Advanced settings")
            self.advanced.update_idletasks()
            self.settings_canvas.yview_moveto(1)

    def setup_controls(self, weights, trigger):
        panel = self.setup_sidebar()
        self.discover_checkpoints(weights)
        self.suggested, _ = checkpoint_suggestion(self.folder)
        weights = self.available.get(self.suggested, weights)
        self.levels = [1.0]
        self.model_heading = label(panel, "Trained LoRA", 12, bold=True)
        self.model_heading.pack(anchor="w")
        choice = row(panel, 6)
        self.grid_selection = tk.Frame(choice, bg=PAPER)
        self.chosen = label(self.grid_selection, "", 10, INK)
        self.chosen.config(wraplength=265, justify="left")
        self.chosen.pack(fill="x")
        self.grid_config = button(
            self.grid_selection, "Change checkpoints & strength", lambda: edit_grid(self)
        )
        self.grid_config.config(pady=5, padx=6)
        self.grid_config.pack(fill="x", pady=(6, 0))
        self.pair_selection = tk.Frame(choice, bg=PAPER)
        self.pair_selection.pack(fill="x")
        self.adapter = ttk.Combobox(
            self.pair_selection, values=list(self.adapters), width=24, state="readonly"
        )
        self.adapter.set(self.checkpoints.get(weights, weights.name))
        self.adapter.pack(fill="x")
        strength = row(self.pair_selection, 10)
        self.input_field(strength, "strength", "LoRA strength")
        label(strength, "1.0 uses full strength.", 9, MUTED).pack(side="right", anchor="s", pady=3)
        self.base_label = button(panel, "Base model    " + self.model.stem, self.choose_model)
        self.base_label.config(
            anchor="w", pady=4, padx=0, font=("Segoe UI", 9), fg=ACCENT, bg=PAPER
        )
        self.base_label.pack(fill="x", pady=(4, 0))
        tk.Frame(panel, height=1, bg="#d9e2e8").pack(fill="x", pady=(6, 0))
        heading = row(panel, 12)
        self.prompt_title = label(heading, "Prompt", 11, bold=True)
        self.prompt_title.pack(side="left")
        self.edit_cases = button(heading, "Edit list…", lambda: edit_cases(self))
        self.edit_cases.config(pady=2, padx=8)
        self.text_field(panel, "prompt", 5)
        self.body_presets = button(panel, "Full-body presets…", lambda: edit_body(self))
        self.body_presets.config(pady=4, padx=6)
        self.body_presets.pack(fill="x", pady=(5, 0))
        self.input_field(row(panel, 10), "seed", "Seed")
        label(panel, "A seed sets the starting noise for every model.", 9, MUTED).pack(
            anchor="w", pady=(4, 0)
        )
        self.advanced_button = button(panel, "+  Advanced settings", self.toggle_advanced)
        self.advanced_button.config(padx=0, pady=4, anchor="w", bg=PAPER, fg=ACCENT)
        self.advanced_button.pack(fill="x", pady=(10, 0))
        self.advanced = tk.Frame(panel, bg=PAPER)
        self.title_field = tk.Frame(self.advanced, bg=PAPER)
        label(self.title_field, "Comparison name (optional)", 10, bold=True).pack(
            anchor="w", pady=(4, 2)
        )
        self.grid_title = tk.StringVar(self)
        ttk.Entry(self.title_field, textvariable=self.grid_title).pack(fill="x")
        self.avoid_title = label(self.advanced, "What to avoid (negative prompt)", 10, bold=True)
        self.avoid_title.pack(anchor="w", pady=(6, 0))
        self.text_field(self.advanced, "negative_prompt", 4)
        shape = row(self.advanced, 10)
        self.input_field(shape, "size", "Image size")
        self.input_field(shape, "sampler", "Sampler")
        details = row(self.advanced, 10)
        self.input_field(details, "steps", "Sampling steps")
        self.input_field(details, "guidance", "Guidance (CFG)")
        self.input_field(row(self.advanced, 8), "pose_steps", "Base-only steps")
        hint = label(
            self.advanced,
            "Use 0 for normal generation. Try 6 of 28 to set the pose before the LoRA starts.",
            9,
            MUTED,
        )
        hint.config(wraplength=260, justify="left")
        hint.pack(fill="x", pady=(6, 0))
        self.starter = engine.defaults(trigger)
        self.starter_grid = None
        starter_path = self.folder / "grids" / "starter.json"
        if starter_path.is_file():
            try:
                preset = json.loads(starter_path.read_text(encoding="utf-8"))
                prompts, seeds = engine.grid_axes(
                    preset["prompts"], preset["seeds"], len(self.selected)
                )
                self.starter = engine.validate(
                    {**preset["settings"], "prompt": prompts[0], "seed": seeds[0]}
                )
                self.starter_grid = {
                    **self.starter,
                    "prompt": "\n".join(prompts),
                    "seed": ", ".join(map(str, seeds)),
                }
                self.levels = [self.starter["strength"]]
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
                messagebox.showwarning("Cannot load comparison starter", str(error), parent=self)
        self.set_values(self.starter)
        self.save = tk.BooleanVar(self, value=True)
        self.keep = tk.Checkbutton(
            self.footer,
            text="Save images and prompts locally",
            variable=self.save,
            bg=PAPER,
            activebackground=PAPER,
            fg=INK,
            cursor="hand2",
        )
        self.keep.pack(anchor="w")
        self.action = button(self.footer, "Generate pair", self.generate, True)
        self.action.pack(fill="x", pady=(6, 0))
        self.progress = ttk.Progressbar(self.footer, maximum=100)
        self.status = label(self.footer, "One without LoRA and one with it.", 9, MUTED)
        self.status.config(wraplength=275, justify="left")
        self.status.pack(fill="x", pady=(6, 0))
        self.inputs["seed"].trace_add("write", lambda *_: self.update_action())
        self.texts["prompt"].bind("<<Modified>>", self.prompt_changed)

    def setup_preview(self):
        self.preview = preview = tk.Frame(self.body, bg=WASH, padx=20, pady=16)
        preview.pack(fill="both", expand=True)
        self.pair_tools = tools = tk.Frame(preview, bg=WASH)
        controls = row(tools)
        self.tabs = {}
        for mode, title in (
            ("Side by side", "Side by side"),
            ("Wipe", "Slide divider"),
            ("1:1", "Actual size"),
        ):
            tab = button(controls, title, lambda m=mode: self.switch(m), mode == "Side by side")
            tab.pack(side="left", padx=(0, 5))
            self.tabs[mode] = tab
        self.files = button(controls, "Open files", lambda: reveal(self.current))
        self.files.pack(side="right")
        self.files.config(state="disabled")
        captions = row(tools, 14)
        label(captions, "Without LoRA", 11, bold=True).pack(side="left")
        self.with_label = label(captions, "With LoRA", 11, ACCENT, True)
        self.with_label.pack(side="right")
        self.caption = label(preview, "", 10, MUTED)
        self.caption.pack(side="bottom", anchor="w")
        self.view = PairView(preview)
        self.view.pack(fill="both", expand=True, pady=10)
        self.empty = tk.Frame(self.view, bg=WASH)
        self.empty.place(relx=0.5, rely=0.5, anchor="center")
        label(self.empty, "What did this LoRA change?", 17, bold=True).pack()
        label(self.empty, "Compare the same scene with and without your LoRA.", color=MUTED).pack(
            pady=(6, 0)
        )
        label(
            self.empty, "Use Generate pair for new images, or open a saved pair.", color=MUTED
        ).pack(pady=(2, 0))

    def random_seed(self):
        current = self.inputs["seed"].get().strip() if self.is_grid else ""
        self.inputs["seed"].set((current + ", " if current else "") + str(secrets.randbits(32)))

    def prompt_changed(self, event):
        if event.widget.edit_modified():
            event.widget.edit_modified(False)
            self.update_action()

    def update_action(self):
        if self.process:
            return
        title = "Generate pair"
        detail = "One without LoRA and one with it."
        if self.is_grid:
            names = [self.checkpoints.get(path, path.stem) for path in self.selected]
            if len(names) > 3:
                names = names[:2] + [f"+ {len(names) - 2} more checkpoints"]
            levels = ", ".join(str(weight) for weight in self.levels)
            names.append(
                "LoRA strength    " + levels + ("  (full)" if self.levels == [1.0] else "")
            )
            self.chosen.config(text="\n".join(names))
            values = self.values()
            variants = len(self.selected) * len(self.levels)
            try:
                prompts, seeds = engine.grid_axes(values["prompt"], values["seed"], variants)
                bases = len(prompts) * len(seeds)
                title = f"Generate {bases * (1 + variants)} images"
                detail = f"{bases * variants} with LoRA  ·  {bases} without LoRA"
            except ValueError as error:
                title = "Check grid settings"
                detail = str(error)
        self.action.config(text=title, state="normal")
        self.status.config(text=detail)

    def set_mode(self, grid):
        if self.process or self.is_grid == grid:
            return
        self.drafts[self.is_grid] = self.model, self.values()
        if grid in self.drafts:
            self.model, values = self.drafts[grid]
            self.base_label.config(text="Base model    " + self.model.stem)
            self.set_values(values)
        elif grid and self.starter_grid and not self.view.images and self.unchanged_starter():
            self.set_values(self.starter_grid)
        elif grid:
            prompt = self.texts["prompt"]
            single = " ".join(prompt.get("1.0", "end-1c").splitlines())
            prompt.delete("1.0", "end")
            prompt.insert("1.0", single)
        self.is_grid = grid
        self.model_heading.config(text="LoRAs to compare" if grid else "Trained LoRA")
        self.history_label.config(text="Saved comparisons" if grid else "Saved pairs")
        self.prompt_title.config(text="One prompt per line" if grid else "Prompt")
        self.seed_title.config(text="Seeds, separated by commas" if grid else "Seed")
        self.dice.config(text="+ Seed" if grid else "Randomize")
        for tab, active in ((self.grid_tab, grid), (self.pair_tab, not grid)):
            tab.config(bg=ACCENT if active else "#e3edee", fg=PAPER if active else INK)
        if grid:
            self.title_field.pack(fill="x", before=self.avoid_title)
            self.edit_cases.pack(side="right")
            self.preview.pack_forget()
            self.pair_selection.pack_forget()
            self.grid_selection.pack(fill="x")
            self.board.pack(fill="both", expand=True)
        else:
            self.title_field.pack_forget()
            self.edit_cases.pack_forget()
            self.board.pack_forget()
            self.grid_selection.pack_forget()
            self.pair_selection.pack(fill="x")
            self.preview.pack(fill="both", expand=True)
        self.update_action()
        self.refresh_history()
        self.progress["value"] = 0
        self.show_settings(not (self.board.images if grid else self.view.images))
        self.settings_canvas.yview_moveto(0)

    def unchanged_starter(self):
        return all(value == str(self.starter.get(key, 0)) for key, value in self.values().items())

    def switch(self, mode):
        for name, tab in self.tabs.items():
            tab.config(bg=ACCENT if name == mode else "#e3edee", fg=PAPER if name == mode else INK)
        self.view.mode = mode
        self.view.draw()

    def hide(self):
        self.cover.place(relwidth=1, relheight=1)
        self.cover.lift()
        self.cover.focus_set()

    def reveal_workspace(self):
        self.cover.place_forget()
        self.focus_set()

    def choose_model(self):
        path = filedialog.askopenfilename(
            parent=self,
            title="Select SDXL epsilon model",
            filetypes=[("SDXL weights", "*.safetensors")],
        )
        if path:
            self.model = Path(path)
            self.base_label.config(text="Base model    " + self.model.stem)

    def values(self):
        values = {key: var.get() for key, var in self.inputs.items()}
        values.update({key: area.get("1.0", "end-1c") for key, area in self.texts.items()})
        return values

    def set_values(self, values):
        for key, area in self.texts.items():
            area.delete("1.0", "end")
            area.insert("1.0", values[key])
            area.mark_set("insert", "1.0")
            area.edit_reset()
        for key, var in self.inputs.items():
            if key == "pose_steps":
                var.set(values.get(key, 0))
            else:
                var.set(values.get(key, "Euler") if key == "sampler" else values[key])

    def refresh_history(self):
        kind = "grid" if self.is_grid else "pair"
        self.saved = sorted(
            (self.folder / ("grids" if self.is_grid else "comparisons")).glob("*/settings.json"),
            reverse=True,
        )
        labels = []
        for path in self.saved:
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
                when = datetime.fromisoformat(record["created"]).astimezone()
                values = record["settings"]
                title = record.get("title")
                if not title:
                    if self.is_grid:
                        n = len(record["rows"])
                        p = len(record.get("prompts", [values["prompt"]]))
                        s = len(record.get("seeds", [values["seed"]]))
                        title = (
                            f"{n} LoRA{'s' if n != 1 else ''} · {p} prompt{'s' if p != 1 else ''} "
                            f"· {s} seed{'s' if s != 1 else ''}"
                        )
                    else:
                        title = f"Seed {values['seed']} · strength {values['strength']:g}"
                labels.append(f"{title}   /   {when:%b %d %H:%M}")
            except (OSError, ValueError, TypeError, KeyError):
                labels.append(path.parent.name)
        self.history["values"] = labels
        self.history.set(f"Choose a {kind} to open" if self.saved else f"No saved {kind}s yet")
        self.history.config(state="readonly" if self.saved else "disabled")
        current = self.grid_folder if self.is_grid else self.current
        if current and current / "settings.json" in self.saved:
            self.history.current(self.saved.index(current / "settings.json"))
        if self.is_grid:
            if self.saved:
                self.latest_grid.pack(pady=12)
            else:
                self.latest_grid.pack_forget()
            if self.board.images and not current:
                self.history.set("Unsaved grid")
        else:
            if self.saved:
                self.last_button.pack(pady=14)
            else:
                self.last_button.pack_forget()
            if self.view.images and not current:
                self.history.set("Unsaved pair")

    def open_saved(self, path):
        if self.process:
            return
        if not self.is_grid:
            return self.open_pair(path)
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            levels = engine.strengths(record["strengths"])
            selected = [Path(item["weights"]) for item in record["rows"]]
            if not 1 <= len(selected) * len(levels) <= 64:
                raise ValueError("Invalid grid size.")
            settings = engine.validate({**record["settings"], "strength": levels[0]})
            if "prompts" in record:
                prompts, seeds = engine.grid_axes(
                    record["prompts"], record["seeds"], len(selected) * len(levels)
                )
                settings.update(prompt="\n".join(prompts), seed=", ".join(map(str, seeds)))
            model = Path(record["model"])
            images = []
            for file in engine.grid_files(record):
                with Image.open(path.parent / file) as source:
                    if images and source.size != images[0].size:
                        raise ValueError("Inconsistent grid image sizes.")
                    images.append(source.convert("RGB"))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            return messagebox.showerror("Cannot open grid", str(error), parent=self)
        self.model = model
        self.grid_title.set(record.get("title", ""))
        self.base_label.config(text="Base model    " + model.stem)
        self.set_values(settings)
        self.selected, self.levels = selected, levels
        self.update_action()
        recommended = self.available.get(self.suggested)
        self.board.show(record, images, recommended)
        self.grid_saved(path.parent)
        self.show_settings(False)
        self.progress["value"] = 0

    def export_selected(self, checkpoint):
        try:
            path = Path(checkpoint["weights"]).resolve(strict=True)
            folder = engine.weight_run(self.folder, path)
            if engine.saved_step(path) != checkpoint["step"]:
                raise ValueError("This file no longer matches the selected training step.")
            _, _, trigger, _ = run_details(folder)
        except (ValueError, KeyError, OSError, TypeError) as error:
            return messagebox.showerror("Cannot export this checkpoint", str(error), parent=self)
        self.home.export_lora(
            path,
            trigger,
            self.suggested if folder == self.folder else None,
            owner=self,
            selected=checkpoint["step"],
        )

    def grid_saved(self, folder):
        self.grid_folder = folder
        self.refresh_history()
        self.board.files.config(text="Open files", state="normal", command=lambda: reveal(folder))

    def save_grid(self):
        try:
            folder = engine.save_grid(self.folder, self.board.record, self.board.images)
        except (OSError, ValueError) as error:
            return messagebox.showerror("Cannot save grid", str(error), parent=self)
        self.grid_saved(folder)
        self.status.config(text="Saved grid, originals and settings.")

    def use_cell(self, record, checkpoint, strength, base, prompt, seed):
        if self.process:
            return
        self.set_mode(False)
        settings = {**record["settings"], "strength": strength, "prompt": prompt, "seed": seed}
        self.set_values(settings)
        self.model = Path(record["model"])
        self.base_label.config(text="Base model    " + self.model.stem)
        weights = Path(checkpoint["weights"])
        self.adapter.set(self.checkpoints.get(weights, weights.name))
        pair = {key: record[key] for key in ("created", "model", "scheduler")}
        pair.update(
            settings=settings, weights=checkpoint["weights"], lora_sha256=checkpoint["lora_sha256"]
        )
        self.current = None
        self.history.set("Selected from checkpoint grid")
        self.files.config(text="Save pair", command=self.save_preview)
        self.display_pair([self.board.images[base], self.board.images[self.board.b]], pair)
        self.show_settings(True)

    def open_pair(self, path, restore=True):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            settings = engine.validate(record["settings"])
            model, weights = Path(record["model"]), Path(record["weights"])
            images = []
            for file in ("without.png", "with.png"):
                with Image.open(path.parent / file) as image:
                    images.append(image.convert("RGB"))
            if images[0].size != images[1].size:
                raise ValueError("Image sizes differ.")
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            return messagebox.showerror("Cannot open pair", str(error), parent=self)
        if restore:
            self.set_values(settings)
            self.model = model
            self.base_label.config(text="Base model    " + self.model.stem)
            self.adapter.set(self.checkpoints.get(weights, weights.name))
            self.show_settings(False)
            self.progress["value"] = 0
        self.current = path.parent
        self.history.current(self.saved.index(path))
        self.files.config(text="Open files", command=lambda: reveal(self.current))
        self.display_pair(images, record)

    def save_preview(self):
        folder = engine.save_pair(self.folder, self.record, *self.view.images)
        self.refresh_history()
        self.open_pair(folder / "settings.json", restore=False)
        self.status.config(text="Saved both images and settings.")

    def display_pair(self, images, record):
        self.record = record
        settings = record["settings"]
        self.empty.place_forget()
        self.pair_tools.pack(fill="x", before=self.view)
        self.view.show(images)
        self.files.config(state="normal")
        weights = Path(record["weights"])
        title = self.checkpoints.get(weights, weights.stem)
        self.with_label.config(text=f"{title}    ·    Strength {settings['strength']}")
        self.caption.config(
            text=f"Seed {settings['seed']}    ·    {settings['steps']} sampling steps    ·    "
            f"Guidance {settings['guidance']:g}    ·    {settings['size']}    ·    "
            f"{settings.get('sampler', 'Euler')}"
            + (
                f"    ·    {settings['pose_steps']} base-only steps"
                if settings.get("pose_steps")
                else ""
            )
        )

    def generate(self):
        if not self.process and self.home.creating():
            self.status.config(text="An image is already rendering on the Create screen.")
            return
        if self.process:
            self.ticket.close()
            self.action.config(state="disabled")
            self.status.config(text="Stopping after the current step…")
            return
        if self.home.training:
            return messagebox.showinfo(
                "GPU in use", "Wait for training to finish first.", parent=self
            )
        self.show_settings(True)
        values = self.values()
        try:
            if self.is_grid:
                rows, levels = engine.plan_grid(self.folder, self.selected, self.levels)
                prompts, seeds = engine.grid_axes(
                    values["prompt"], values["seed"], len(rows) * len(levels)
                )
                values.update(prompt=prompts[0], seed=seeds[0])
                values["strength"] = 1
            settings = engine.validate(values)
            python = worker_python()
            if not python.is_file():
                raise ValueError("Set TRAINIME_INFERENCE_PYTHON to an AI Toolkit python.exe.")
            weights = self.adapters.get(self.adapter.get())
            if not self.is_grid and (not weights or not weights.is_file()):
                raise ValueError("Choose an available LoRA checkpoint.")
            if not self.model.is_file():
                raise ValueError("Click the base model to locate its SDXL checkpoint.")
            # An empty delete-on-close marker also signals cancellation if the UI quits.
            self.ticket = tempfile.NamedTemporaryFile(prefix="trainime-")
            request = {
                "model": str(self.model),
                "settings": settings,
                "ticket": self.ticket.name,
                "save": self.save.get(),
            }
            if self.is_grid:
                del settings["strength"]
                request.update(
                    checkpoints=[item["weights"] for item in rows],
                    strengths=levels,
                    stream=True,
                    prompts=prompts,
                    seeds=seeds,
                )
                info = {}
                if self.grid_title.get().strip():
                    info["title"] = self.grid_title.get().strip()
                old = self.board.record or {}
                if old.get("prompt_labels") and old.get("prompts") == prompts:
                    info["prompt_labels"] = old["prompt_labels"]
                else:
                    builds = [build_name(p) for p in prompts]
                    if any(builds):
                        info["prompt_labels"] = [
                            b or f"Prompt {i}" for i, b in enumerate(builds, 1)
                        ]
                request.update(info)
            else:
                request["weights"] = str(weights)
            self.process = subprocess.Popen(
                [str(python), "-B", "-u", engine.__file__, str(self.folder)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
                env=dict(os.environ, PYTHONUTF8="1"),
            )
        except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
            return messagebox.showerror("Cannot start generation", str(error), parent=self)
        self.events = queue.Queue()
        threading.Thread(target=read_events, args=(self.process, self.events), daemon=True).start()
        self.process.stdin.write(json.dumps(request).encode() + b"\n")
        self.process.stdin.close()
        if self.is_grid:
            self.grid_folder = None
            self.board.show(
                {
                    **info,
                    "settings": settings,
                    "rows": rows,
                    "strengths": levels,
                    "prompts": prompts,
                    "seeds": seeds,
                },
                [],
            )
            self.board.files.config(state="disabled", text="Open files")
            self.history.set("Generating grid…")
        for control in (
            self.pair_tab,
            self.grid_tab,
            self.grid_config,
            self.base_label,
            self.edit_cases,
            self.body_presets,
        ):
            control.config(state="disabled")
        self.keep.config(state="disabled")
        self.last_button.config(state="disabled")
        self.settings_button.config(state="disabled")
        self.progress.pack(fill="x", before=self.status, pady=(6, 0))
        self.action.config(text="Cancel generation")
        self.history.config(state="disabled")
        self.progress["value"] = 0
        self.status.config(text="Starting…")
        self.outcome = {}
        self.after(100, self.poll)

    def poll(self):
        while not self.events.empty():
            event = self.events.get()
            if "exit" in event:
                self.ticket.close()
                self.process = None
                self.keep.config(state="normal")
                self.last_button.config(state="normal")
                self.settings_button.config(state="normal")
                self.progress.pack_forget()
                for control in (
                    self.pair_tab,
                    self.grid_tab,
                    self.grid_config,
                    self.base_label,
                    self.edit_cases,
                    self.body_presets,
                ):
                    control.config(state="normal")
                self.update_action()
                self.history.config(state="readonly" if self.saved else "disabled")
                if self.is_grid:
                    self.history.set("Incomplete grid")
                if "grid" in self.outcome:
                    self.board.record = self.outcome["grid"]
                    self.board.update_actions()
                    if "result" in self.outcome:
                        self.grid_saved(Path(self.outcome["result"]))
                        self.status.config(text="Saved grid, originals and settings.")
                    else:
                        self.history.set("Private grid")
                        self.board.files.config(
                            state="normal", text="Save grid", command=self.save_grid
                        )
                        self.status.config(text="Private grid   ·   Not saved")
                    self.progress["value"] = 100
                    self.show_settings(False)
                elif "result" in self.outcome:
                    self.refresh_history()
                    self.open_pair(Path(self.outcome["result"]) / "settings.json", restore=False)
                    self.status.config(text="Saved both images and settings.")
                    self.progress["value"] = 100
                elif "preview" in self.outcome:
                    images = []
                    for encoded in self.outcome.pop("preview"):
                        with Image.open(io.BytesIO(base64.b64decode(encoded))) as image:
                            images.append(image.convert("RGB"))
                    self.current = None
                    self.history.set("Private preview")
                    self.files.config(text="Save pair", command=self.save_preview)
                    self.display_pair(images, self.outcome["record"])
                    self.status.config(text="Private preview   ·   Not saved")
                    self.progress["value"] = 100
                elif "cancelled" in self.outcome:
                    self.status.config(text="Cancelled.")
                    self.progress["value"] = 0
                else:
                    self.status.config(text="Generation failed.")
                    messagebox.showerror(
                        "Generation failed",
                        self.outcome.get(
                            "error",
                            f"Worker stopped ({event['exit']}). "
                            "Check GPU memory and the AI Toolkit environment.",
                        )[:600],
                        parent=self,
                    )
                return
            if "grid_cell" in event:
                with Image.open(io.BytesIO(base64.b64decode(event["png"]))) as image:
                    self.board.append(event["grid_cell"], image.convert("RGB"))
            elif "percent" in event and not self.ticket.closed:
                self.progress["value"] = event["percent"]
                self.status.config(text=event["message"])
            else:
                self.outcome = event
        self.after(100, self.poll)

    def close(self):
        if self.process:
            if not messagebox.askyesno(
                "Cancel generation?", "Stop generation and close the comparison?", parent=self
            ):
                return
            self.ticket.close()
        self.destroy()
