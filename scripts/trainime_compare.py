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
    from .trainime_grid import GridBrowser, edit_grid
    from .trainime_home import ACCENT, INK, MUTED, PAPER, WASH, button, label, reveal, row
else:
    import compare_sdxl as engine
    from trainime_grid import GridBrowser, edit_grid
    from trainime_home import ACCENT, INK, MUTED, PAPER, WASH, button, label, reveal, row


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
        cell = width if wipe else (width - 12) // 2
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
        self.title(f"Trainime   /   Compare   /   {folder.name}")
        self.geometry(
            f"{min(1370, self.winfo_screenwidth() - 60)}x{min(880, self.winfo_screenheight() - 95)}"
        )
        self.minsize(970, 660)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _: self.hide())
        self.inputs = {}
        self.texts = {}
        header = tk.Frame(self, bg=INK, padx=22, pady=14)
        header.pack(fill="x")
        label(header, "Compare images", 16, PAPER, True).pack(side="left")
        label(header, folder.name, 10, "#b4d4d2").pack(side="left", padx=18)
        button(header, "Hide   Esc", self.hide).pack(side="right")
        self.history = ttk.Combobox(header, width=34, state="readonly")
        self.history.pack(side="right", padx=14)
        self.history.bind(
            "<<ComboboxSelected>>", lambda _: self.open_saved(self.saved[self.history.current()])
        )
        label(header, "History", 10, "#d2e6e8").pack(side="right")
        self.body = tk.Frame(self, bg=WASH)
        self.body.pack(fill="both", expand=True)
        panel = tk.Frame(self.body, bg=PAPER, padx=20, pady=16)
        panel.pack(side="left", fill="y")
        self.setup_controls(panel, weights, trigger)
        self.setup_preview()
        self.board = GridBrowser(self.body, PairView, self.use_cell)
        self.latest_grid = button(
            self.board.intro, "Open latest grid", lambda: self.open_saved(self.saved[0]), True
        )
        self.refresh_history()
        if self.saved:
            self.last_button = button(
                self.empty, "Open latest pair", lambda: self.open_pair(self.saved[0]), True
            )
            self.last_button.pack(pady=14)
        self.cover = tk.Frame(self.body, bg=INK)
        button(self.cover, "Reveal workspace", self.reveal_workspace, True).place(
            relx=0.5, rely=0.5, anchor="center"
        )
        self.after_idle(self.focus_set)

    def setup_controls(self, panel, weights, trigger):
        modes = row(panel)
        self.pair_tab = button(modes, "Pair", lambda: self.set_mode(False), True)
        self.grid_tab = button(modes, "Checkpoint grid", lambda: self.set_mode(True))
        self.pair_tab.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.grid_tab.pack(side="left", fill="x", expand=True)
        self.base_label = button(panel, self.model.name, self.choose_model)
        self.base_label.config(width=30, anchor="w", pady=5)
        self.base_label.pack(fill="x", pady=(8, 0))
        self.adapters = {p.name: p for p in sorted(weights.parent.glob("*.safetensors"))}
        self.available = {}
        for path in self.adapters.values():
            try:
                self.available[engine.saved_step(path)] = path
            except (OSError, ValueError, KeyError, TypeError, IndexError):
                continue
        self.available = dict(sorted(self.available.items()))
        self.selected = list(self.available.values())[-16:]
        self.levels = [0.6, 0.8, 1.0, 1.2]
        choice = row(panel, 7)
        self.grid_config = button(choice, "", lambda: edit_grid(self))
        self.grid_config.config(pady=4)
        self.adapter = ttk.Combobox(choice, values=list(self.adapters), width=32, state="readonly")
        self.adapter.set(weights.name)
        self.adapter.pack(fill="x")
        for key, title, lines in [
            ("prompt", "Prompt", 6 if self.winfo_screenheight() >= 850 else 4),
            ("negative_prompt", "Negative prompt", 2),
        ]:
            label(panel, title, bold=True).pack(anchor="w", pady=(12, 4))
            area = tk.Text(
                panel,
                width=33,
                height=lines,
                wrap="word",
                undo=True,
                font=("Segoe UI", 10),
                fg=INK,
                bg="#f5f8fa",
                padx=8,
                pady=6,
                relief="flat",
                highlightthickness=1,
                highlightbackground="#cbd7dd",
                highlightcolor=ACCENT,
            )
            area.pack(fill="x")
            self.texts[key] = area
        for pair in (("size", "seed"), ("steps", "guidance", "strength")):
            line = row(panel, 12)
            for i, key in enumerate(pair):
                field = tk.Frame(line, bg=PAPER)
                if key == "strength":
                    self.strength_field = field
                field.pack(side="left", expand=True, fill="x", padx=(8 if i else 0, 0))
                label(
                    field,
                    {"size": "Size", "guidance": "CFG", "strength": "LoRA weight"}.get(
                        key, key.title()
                    ),
                    9,
                    MUTED,
                    True,
                ).pack(anchor="w")
                var = self.inputs[key] = tk.StringVar(self)
                if key == "size":
                    editor = ttk.Combobox(
                        field, textvariable=var, values=engine.SIZES, width=13, state="readonly"
                    )
                else:
                    if key == "seed":
                        button(
                            field, "↻", lambda: self.inputs["seed"].set(secrets.randbits(32))
                        ).pack(side="right")
                    editor = ttk.Entry(field, textvariable=var, width=10)
                editor.pack(fill="x", expand=True)
        self.set_values(engine.defaults(trigger))
        self.save = tk.BooleanVar(self, value=True)
        self.keep = tk.Checkbutton(
            panel,
            text="Save images and prompts to history",
            variable=self.save,
            bg=PAPER,
            activebackground=PAPER,
            fg=INK,
            cursor="hand2",
        )
        self.keep.pack(anchor="w", pady=(10, 0))
        self.action = button(panel, "Generate pair", self.generate, True)
        self.action.pack(fill="x", pady=(8, 8))
        self.progress = ttk.Progressbar(panel, maximum=100)
        self.progress.pack(fill="x")
        self.status = label(panel, "Ready   ·   Local GPU", 9, MUTED)
        self.status.pack(anchor="w", pady=(6, 0))

    def setup_preview(self):
        self.preview = preview = tk.Frame(self.body, bg=WASH, padx=20, pady=16)
        preview.pack(fill="both", expand=True)
        controls = row(preview)
        self.tabs = {}
        for mode in ("Side by side", "Wipe", "1:1"):
            tab = button(controls, mode, lambda m=mode: self.switch(m), mode == "Side by side")
            tab.pack(side="left", padx=(0, 5))
            self.tabs[mode] = tab
        self.files = button(controls, "Open files", lambda: reveal(self.current))
        self.files.pack(side="right")
        self.files.config(state="disabled")
        captions = row(preview, 14)
        label(captions, "A    Without LoRA", 11, bold=True).pack(side="left")
        self.with_label = label(captions, "B    With LoRA", 11, ACCENT, True)
        self.with_label.pack(side="right")
        self.caption = label(
            preview, "Both renders use identical prompts, settings and starting noise.", 10, MUTED
        )
        self.caption.pack(side="bottom", anchor="w")
        self.view = PairView(preview)
        self.view.pack(fill="both", expand=True, pady=10)
        self.empty = tk.Frame(self.view, bg=WASH)
        self.empty.place(relx=0.5, rely=0.5, anchor="center")
        label(self.empty, "Compare one change at a time", 15, bold=True).pack()
        label(self.empty, "Generate a pair or choose one from history.", color=MUTED).pack(pady=4)
        label(self.empty, "Uncheck saving for a private preview.", 9, MUTED).pack()

    def update_action(self):
        n, m = len(self.selected), len(self.levels)
        self.grid_config.config(text=f"{n} checkpoints  ×  {m} strengths     Edit…")
        self.action.config(
            text=f"Generate grid   ·   {n * m} + base" if self.is_grid else "Generate pair",
            state="normal",
        )

    def set_mode(self, grid):
        if self.process or self.is_grid == grid:
            return
        self.drafts[self.is_grid] = self.model, self.values()
        if grid in self.drafts:
            self.model, values = self.drafts[grid]
            self.base_label.config(text=self.model.name)
            self.set_values(values)
        self.is_grid = grid
        for tab, active in ((self.grid_tab, grid), (self.pair_tab, not grid)):
            tab.config(bg=ACCENT if active else "#e3edee", fg=PAPER if active else INK)
        if grid:
            self.preview.pack_forget()
            self.strength_field.pack_forget()
            self.adapter.pack_forget()
            self.grid_config.pack(fill="x")
            self.board.pack(fill="both", expand=True)
        else:
            self.board.pack_forget()
            self.grid_config.pack_forget()
            self.adapter.pack(fill="x")
            self.strength_field.pack(side="left", expand=True, fill="x", padx=(8, 0))
            self.preview.pack(fill="both", expand=True)
        self.update_action()
        self.refresh_history()
        self.progress["value"] = 0
        self.status.config(text="Ready   ·   Local GPU")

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
            self.base_label.config(text=self.model.name)

    def values(self):
        values = {key: var.get() for key, var in self.inputs.items()}
        values.update({key: area.get("1.0", "end-1c") for key, area in self.texts.items()})
        return values

    def set_values(self, values):
        for key, area in self.texts.items():
            area.delete("1.0", "end")
            area.insert("1.0", values[key])
            area.edit_reset()
        for key, var in self.inputs.items():
            var.set(values[key])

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
                choice = (
                    f"{len(record['rows'])} × {len(record['strengths'])}"
                    if self.is_grid
                    else f"× {values['strength']:g}"
                )
                labels.append(f"{when:%b %d %H:%M}   ·   {choice}   ·   Seed {values['seed']}")
            except (OSError, ValueError, TypeError, KeyError):
                labels.append(path.parent.name)
        self.history["values"] = labels
        self.history.set(f"{len(self.saved)} saved {kind}{'s' if len(self.saved) != 1 else ''}")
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
        elif self.view.images and not current:
            self.history.set("Private preview")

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
        self.base_label.config(text=model.name)
        self.set_values(settings)
        self.selected, self.levels = selected, levels
        self.update_action()
        self.board.show(record, images)
        self.grid_saved(path.parent)
        self.status.config(text="Loaded grid and settings.")
        self.progress["value"] = 0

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

    def use_cell(self, record, checkpoint, strength):
        if self.process:
            return
        self.set_mode(False)
        settings = {**record["settings"], "strength": strength}
        self.set_values(settings)
        self.model = Path(record["model"])
        self.base_label.config(text=self.model.name)
        self.adapter.set(Path(checkpoint["weights"]).name)
        pair = {key: record[key] for key in ("created", "model", "scheduler")}
        pair.update(
            settings=settings, weights=checkpoint["weights"], lora_sha256=checkpoint["lora_sha256"]
        )
        self.current = None
        self.history.set(f"From grid   ·   Step {checkpoint['step']:,}")
        self.files.config(text="Save pair", command=self.save_preview)
        self.display_pair([self.board.images[0], self.board.images[self.board.b]], pair)
        self.status.config(text="Loaded selected cell against base.")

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
            self.base_label.config(text=self.model.name)
            self.adapter.set(weights.name)
            self.status.config(text="Loaded saved images and settings.")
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
        self.view.show(images)
        self.files.config(state="normal")
        self.with_label.config(text=f"B    With LoRA    × {settings['strength']:g}")
        self.caption.config(
            text=f"Seed {settings['seed']}    ·    {settings['steps']} steps    ·    "
            f"CFG {settings['guidance']:g}    ·    {settings['size']}    ·    "
            f"{Path(record['weights']).stem}"
        )

    def generate(self):
        if self.process:
            self.ticket.close()
            self.action.config(state="disabled")
            self.status.config(text="Stopping after the current step…")
            return
        if self.home.training:
            return messagebox.showinfo(
                "GPU in use", "Wait for training to finish first.", parent=self
            )
        values = self.values()
        try:
            if self.is_grid:
                rows, levels = engine.plan_grid(self.folder, self.selected, self.levels)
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
                    checkpoints=[item["weights"] for item in rows], strengths=levels, stream=True
                )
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
            self.board.show({"settings": settings, "rows": rows, "strengths": levels}, [])
            self.board.files.config(state="disabled", text="Open files")
            self.history.set("Generating grid…")
        for control in (self.pair_tab, self.grid_tab, self.grid_config, self.base_label):
            control.config(state="disabled")
        self.keep.config(state="disabled")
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
                for control in (self.pair_tab, self.grid_tab, self.grid_config, self.base_label):
                    control.config(state="normal")
                self.update_action()
                self.history.config(state="readonly")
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
