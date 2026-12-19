"""Generate one image from a saved run in the main Trainime window."""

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
from tkinter import ttk

from PIL import Image, ImageOps

if __package__:
    from . import compare_sdxl as engine
    from . import ruth_library as ruth
    from .trainime_compare import PairView, read_events, worker_python
    from .trainime_home import (
        ACCENT,
        INK,
        MUTED,
        PAPER,
        WASH,
        button,
        checkpoint_choices,
        checkpoint_suggestion,
        label,
        reveal,
        row,
        run_details,
    )
else:
    import compare_sdxl as engine
    import ruth_library as ruth
    from trainime_compare import PairView, read_events, worker_python
    from trainime_home import (
        ACCENT,
        INK,
        MUTED,
        PAPER,
        WASH,
        button,
        checkpoint_choices,
        checkpoint_suggestion,
        label,
        reveal,
        row,
        run_details,
    )


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_profile(folder):
    _, model, trigger, weights = run_details(folder)
    if not weights or not model.is_file():
        raise ValueError("This run needs a local base model and a trained LoRA.")
    path = folder / "create.json"
    profile = read(path) if path.is_file() else {}
    checkpoints = dict(checkpoint_choices(weights))
    if "step" in profile:
        weights = checkpoints[profile["step"]]
    else:
        weights = checkpoints.get(checkpoint_suggestion(folder)[0], weights)
    if not profile.get("scenes"):
        settings = engine.defaults("")
        profile = dict(
            name=engine.run_label(folder),
            scenes=[
                dict(
                    name="Custom",
                    prefix=trigger,
                    description=settings["prompt"],
                    suffix="",
                    settings=settings,
                )
            ],
        )
    return model, weights, trigger, profile


def compose(scene, description, seed):
    if not description.strip(" ,\n"):
        raise ValueError("Describe a scene or choose one from the list.")
    prompt = ", ".join(filter(None, [scene["prefix"], description.strip(" ,\n"), scene["suffix"]]))
    return engine.validate(dict(scene["settings"], prompt=prompt, seed=seed))


def reference_scene(frame, trigger):
    # Hair, clothing and pose belong to the outfit. Keep them editable.
    settings = engine.defaults("")
    settings.pop("prompt")
    settings.update(strength=1.0, seed=137)
    settings["negative_prompt"] += ", bulky muscles, bodybuilder, exaggerated proportions, photo"
    return dict(
        name=ruth.label_for(frame),
        prefix=f"{trigger}, solo, adult woman, turquoise eyes, freckles, petite, slim build",
        description=frame["tags"] + ", white background",
        suffix="anime illustration, best quality",
        settings=settings,
        reference=frame,
    )


def current_scene(scene, frames, trigger):
    """Update the old Ruth templates in memory while keeping saved renders reproducible."""
    if not frames or scene.get("reference"):
        return scene
    old = ", ".join([scene["prefix"], scene["description"], scene["suffix"]])
    if "35 year old" not in old and "age 32" not in old:
        return scene
    title = scene["name"]
    key = {
        "Cafe portrait": ruth.FACE,
        "Custom": ruth.FACE,
        "Walking turn": ruth.STEP,
        "Side walk": ruth.STEP,
    }.get(title, ruth.BODY)
    ref = next((f for f in frames if (f["look"], f["pose"]) == key), None)
    if not ref:
        return scene
    updated = reference_scene(ref, trigger)
    hair = "long wavy black hair, braided crown" if key == ruth.BODY else "black side braid, bangs"
    description = scene["description"] if "age 32" not in old else "portrait, outdoor cafe"
    if title == "Side walk":
        description += ", black leotard, barefoot"
    updated.update(name=title, description=f"{hair}, {description}".rstrip(", "))
    return updated


class Create(tk.Frame):
    def __init__(self, home):
        super().__init__(home, bg=WASH)
        self.home = home
        self.process = self.ticket = self.current = self.folder = None
        left = tk.Frame(self, bg=PAPER, padx=22, pady=16)
        left.pack(side="left", fill="y")
        self.name = label(left, "", 19, INK, True)
        self.name.pack(anchor="w")
        self.info = label(left, "", 10, ACCENT, True)
        self.info.pack(anchor="w", pady=(0, 14))
        label(left, "Scene", 10, bold=True).pack(anchor="w")
        self.scene = ttk.Combobox(left, state="readonly", width=31)
        self.scene.pack(fill="x", pady=(4, 8))
        self.scene.bind("<<ComboboxSelected>>", self.choose_scene)
        self.editor = tk.Text(
            left,
            height=5,
            width=34,
            font=("Segoe UI", 10),
            bg=WASH,
            fg=INK,
            relief="flat",
            wrap="word",
            padx=10,
            pady=8,
            undo=True,
        )
        self.editor.pack(fill="x")
        self.identity = label(left, "", 9, MUTED)
        self.identity.config(wraplength=292, justify="left")
        self.identity.pack(anchor="w", pady=(6, 10))
        line = row(left)
        label(line, "Seed", 10, bold=True).pack(side="left")
        self.seed = tk.StringVar(self)
        self.seed_entry = ttk.Entry(line, width=12, textvariable=self.seed)
        self.seed_entry.pack(side="left", padx=8)
        self.seed_button = button(line, "Use shown", self.toggle_seed)
        self.seed_button.pack(side="right")
        self.seed.trace_add("write", self.update_seed)
        self.fine = tk.BooleanVar(self, True)
        self.detail_toggle = tk.Checkbutton(
            left,
            text="Fine detail   ·   1.5× resolution",
            variable=self.fine,
            bg=PAPER,
            activebackground=PAPER,
            fg=INK,
        )
        self.detail_toggle.pack(anchor="w", pady=8)
        self.action = button(left, "Generate", self.generate, True)
        self.action.config(font=("Segoe UI", 11, "bold"), pady=11)
        self.action.pack(fill="x")
        self.meter = ttk.Progressbar(left, maximum=100)
        self.meter.pack(fill="x", pady=(9, 4))
        self.message = label(left, "", 9, MUTED)
        self.message.config(wraplength=292, justify="left")
        self.message.pack(anchor="w")
        self.advanced = button(left, "Compare & advanced settings", self.compare)
        self.advanced.pack(side="bottom", fill="x", pady=(8, 0))

        right = tk.Frame(self, bg=WASH, padx=16, pady=12)
        right.pack(fill="both", expand=True)
        top = row(right)
        label(top, "History", 10, bold=True).pack(side="left", padx=(0, 8))
        self.files = button(top, "Open file", self.open_file)
        self.files.pack(side="right")
        self.files.config(state="disabled")
        self.history = ttk.Combobox(top, state="readonly", width=28)
        self.history.pack(side="left", expand=True, fill="x", padx=(0, 8))
        self.history.bind("<<ComboboxSelected>>", self.load_saved)
        self.history.bind("<MouseWheel>", lambda _: "break")
        self.viewer = PairView(right)
        self.viewer.pack(fill="both", expand=True, pady=10)
        self.caption = label(right, "", 10, INK, True)
        self.caption.pack(anchor="center")
        line = row(right, 8)
        label(line, "View", 10, bold=True).pack(side="left", padx=(0, 8))
        self.view_mode = ttk.Combobox(line, state="readonly", width=21)
        self.view_mode.pack(side="left", padx=(0, 6))
        self.view_mode.bind("<<ComboboxSelected>>", self.draw)
        self.ref_label = label(line, "Compare with", 10, bold=True)
        self.ref_label.pack(side="left", padx=(6, 8))
        self.reference = ttk.Combobox(line, state="disabled", width=18)
        self.reference.pack(side="left", fill="x", expand=True)
        self.reference.bind("<<ComboboxSelected>>", self.draw)
        self.reference.bind("<MouseWheel>", lambda _: "break")

    def select_run(self, folder):
        model, weights, trigger, profile = load_profile(folder)
        self.folder, self.model, self.weights, self.trigger = folder, model, weights, trigger
        self.profile = profile
        self.frames = self.home.frames if trigger in ("ruth-mk02", ruth.TRIGGER) else []
        self.scenes = list(profile["scenes"])
        if self.frames:
            self.profile["name"] = "Ruth"
            preferred = (ruth.FACE, ruth.BODY, ruth.STEP)
            frames = {(f["look"], f["pose"]): f for f in self.frames if f["tags"]}
            self.scenes[:0] = [
                reference_scene(frames[k], trigger) for k in preferred if k in frames
            ]
        self.name.config(text=profile["name"])
        self.scene.config(values=[s["name"] for s in self.scenes])
        self.scene.current(0)
        self.current = None
        self.action.config(text="Generate " + profile["name"])
        self.choose_scene()

    def use_reference(self, frame):
        self.select_reference(frame)
        self.choose_scene()

    def select_reference(self, frame):
        title = ruth.label_for(frame)
        scene = reference_scene(frame, self.trigger)
        if title not in self.scene["values"]:
            self.scenes.append(scene)
            self.scene.config(values=[s["name"] for s in self.scenes])
        self.scene.set(title)
        self.scenes[self.scene.current()] = scene

    def describe(self, scene):
        self.active_scene = scene
        text = self.profile.get("identity") or f"Trigger   {self.trigger}"
        if scene.get("reference"):
            text = "Adds turquoise eyes, freckles and a slim build. Edit hair and clothing above."
        self.identity.config(text=text)
        version = self.profile.get("checkpoint") or f"Step {engine.saved_step(self.weights):,}"
        self.info.config(text=f"{version}   ·   Strength {scene['settings']['strength']}")
        if scene.get("reference") and self.trigger != ruth.TRIGGER:
            self.message.config(
                text="This LoRA predates these references. Only the prompt goes into generation."
            )
        elif self.frames and not scene.get("reference"):
            self.identity.config(text="Original saved prompt   ·   Earlier Ruth styling")
            self.message.config(text="Open Ruth references for current styling.")
        else:
            self.message.config(text="Images and settings save on this computer.")

    def choose_scene(self, event=None):
        self.pinned = None
        scene = current_scene(self.scenes[self.scene.current()], self.frames, self.trigger)
        self.editor.replace("1.0", "end", scene["description"])
        self.editor.edit_reset()
        self.seed.set("Random")
        self.describe(scene)
        self.meter["value"] = 0
        # Only show a deliberately selected demo on startup, never private history.
        sample = scene.get("sample")
        self.show(self.folder / "creations" / sample if sample else None)
        if frame := scene.get("reference"):
            with Image.open(ruth.photo(frame)) as image:
                self.viewer.mode = "Image"
                self.viewer.show([image.convert("RGB")])
            self.caption.config(text=f"Database reference   /   {ruth.label_for(frame)}")

    def update_seed(self, *_):
        random = self.seed.get().strip().lower() == "random"
        self.seed_button.config(
            text="Use shown" if random else "Random",
            state="disabled" if self.process or (random and not self.current) else "normal",
        )

    def toggle_seed(self):
        if self.seed.get().strip().lower() == "random" and self.current:
            self.seed.set(self.record["settings"]["seed"])
        else:
            self.seed.set("Random")

    def settings(self, *, compare=False):
        seed = self.seed.get().strip()
        if seed.lower() == "random":
            seed = (
                self.record["settings"]["seed"]
                if compare and self.current
                else secrets.randbits(32)
            )
        return compose(self.active_scene, self.editor.get("1.0", "end-1c"), seed)

    def compare(self):
        try:
            settings = self.settings(compare=True)
        except ValueError as error:
            self.message.config(text=str(error))
            return
        self.home.compare(self.folder, self.model, self.weights, self.trigger)
        view = self.home.comparison
        if view and not view.process:
            view.set_values(settings)
            view.adapter.set(view.checkpoints[self.weights])
            view.show_settings(True)

    def show(self, folder):
        self.saved = []
        names = []
        for path in sorted((self.folder / "creations").glob("*/settings.json"), reverse=True):
            try:
                record = read(path)
                date = datetime.fromisoformat(record["created"]).astimezone()
                if not (path.parent / record["image"]).is_file():
                    continue
                names.append(
                    f"{record['scene']}   ·   {record['settings']['seed']}   ·   "
                    f"{date:%b %d, %H:%M:%S}"
                )
                self.saved.append(path.parent)
            except (OSError, KeyError, TypeError, ValueError):
                continue
        self.history.config(values=names)
        self.current = folder if folder in self.saved else None
        self.update_seed()
        self.files.config(state="normal" if self.current else "disabled")
        self.history.set("Saved images" if names else "No saved images yet")
        self.view_mode.set("Image")
        self.reference.set("")
        self.reference.config(state="disabled")
        self.reference.pack_forget()
        self.ref_label.pack_forget()
        self.view_mode.config(state="disabled")
        if not self.current:
            self.viewer.show(None)
            self.caption.config(text="Your image will appear here.")
            return
        self.history.current(self.saved.index(self.current))
        self.record = read(folder / "settings.json")
        self.refs = [(p, n) for p, n in zip(self.saved, names, strict=True) if p != folder]
        if "refinement" in self.record:
            self.refs.insert(0, (None, "Standard pass"))
        scene = self.active_scene
        if self.frames:
            for frame in self.frames:
                if frame["look"] in ruth.CORE:
                    self.refs.append((ruth.photo(frame), "Reference · " + ruth.label_for(frame)))
        self.reference.config(values=[n for p, n in self.refs])
        modes = ["Image", "Actual size"]
        if self.refs:
            self.reference.current(0)
            modes += ["Side by side", "Slide divider", "Compare detail"]
        self.view_mode.config(state="readonly", values=modes)
        if scene.get("reference") and self.record["scene"] == scene["name"]:
            self.compare_reference(scene["reference"])
        else:
            self.draw()

    def compare_reference(self, frame):
        self.pinned = frame
        path = ruth.photo(frame)
        if not any(p == path for p, _ in self.refs):
            self.refs.append((path, "Reference · " + ruth.label_for(frame)))
            self.reference.config(values=[title for _, title in self.refs])
        self.reference.current(next(i for i, (p, _) in enumerate(self.refs) if p == path))
        self.view_mode.config(
            values=["Image", "Actual size", "Side by side", "Slide divider", "Compare detail"]
        )
        self.view_mode.set("Side by side")
        self.draw()

    def load_saved(self, event):
        folder = self.saved[self.history.current()]
        pinned = self.pinned if self.view_mode.get() == "Side by side" else None
        record = read(folder / "settings.json")
        for frame in self.frames:
            if frame["tags"] and ruth.label_for(frame) == record["scene"]:
                self.select_reference(frame)
                break
        for index, scene in enumerate(self.scenes):
            if record["scene"] == scene["name"]:
                self.scene.current(index)
                text = record["settings"]["prompt"]
                current = current_scene(scene, self.frames, self.trigger)
                if text.startswith(current["prefix"] + ", "):
                    scene = current
                self.describe(dict(scene, settings=record["settings"]))
                self.seed.set(record["settings"]["seed"])
                if scene["prefix"]:
                    text = text.removeprefix(scene["prefix"] + ", ")
                if scene["suffix"]:
                    text = text.removesuffix(", " + scene["suffix"])
                self.editor.replace("1.0", "end", text)
                break
        self.fine.set("refinement" in record)
        self.show(folder)
        if pinned:
            self.compare_reference(pinned)

    def open_file(self):
        reveal(self.current / self.record["image"])

    def draw(self, event=None):
        mode = self.view_mode.get()
        paired = mode not in ("Image", "Actual size")
        if paired:
            self.ref_label.pack(side="left", padx=(6, 8))
            self.reference.pack(side="left", fill="x", expand=True)
            self.reference.config(state="readonly")
        else:
            self.ref_label.pack_forget()
            self.reference.pack_forget()
        with Image.open(self.current / self.record["image"]) as image:
            images = [image.convert("RGB")]
        size = images[0].size
        text = f"{self.record['scene']}   ·   Seed {self.record['settings']['seed']}   ·   "
        text += f"{size[0]} × {size[1]}"
        if paired:
            other, title = self.refs[self.reference.current()]
            if event is not None and event.widget == self.reference:
                self.pinned = next((f for f in self.frames if ruth.photo(f) == other), None)
            if other is None:
                file = self.current / "standard.png"
            elif other.is_file():
                file = other
            else:
                file = other / read(other / "settings.json")["image"]
            with Image.open(file) as image:
                images.insert(0, image.convert("RGB"))
            if images[0].size != size:
                images[0] = ImageOps.pad(
                    images[0], size, method=Image.Resampling.LANCZOS, color="white"
                )
            left = title.rsplit("   ·   ", 1)[0]
            if other and other.is_file():
                seed = self.record["settings"]["seed"]
                text = f"Left   {left}     /     Right   {self.record['scene']} · Seed {seed}"
            else:
                text = f"Left   {left}       /       Right   {text}"
        if mode in ("Compare detail", "Actual size"):
            text += "   ·   Drag to pan"
        self.caption.config(text=text)
        self.viewer.mode = {
            "Slide divider": "Wipe",
            "Compare detail": "1:1",
            "Actual size": "1:1",
        }.get(mode, mode)
        self.viewer.show(images)

    def cancel(self):
        if self.ticket:
            self.ticket.close()
            self.message.config(text="Stopping generation…")

    def generate(self):
        if self.process:
            self.cancel()
            return
        compare = self.home.comparison
        if self.home.training or (compare and compare.winfo_exists() and compare.process):
            self.message.config(text="The GPU is busy with a comparison or training run.")
            return
        try:
            settings = self.settings()
            python = worker_python()
            if not python.is_file():
                raise ValueError("The local inference environment is unavailable.")
            self.ticket = tempfile.NamedTemporaryFile(prefix="trainime-create-")
            request = dict(
                action="create",
                scene=self.scene.get(),
                model=str(self.model),
                weights=str(self.weights),
                settings=settings,
                fine=self.fine.get(),
                ticket=self.ticket.name,
            )
            self.process = subprocess.Popen(
                [str(python), "-B", "-u", engine.__file__, str(self.folder)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
                env=dict(os.environ, PYTHONUTF8="1"),
            )
        except (OSError, ValueError) as error:
            if self.ticket:
                self.ticket.close()
            self.message.config(text=str(error))
            return
        self.events = queue.Queue()
        threading.Thread(target=read_events, args=(self.process, self.events), daemon=True).start()
        self.process.stdin.write(json.dumps(request).encode() + b"\n")
        self.process.stdin.close()
        self.meter["value"] = 0
        self.message.config(text="Starting local generation…")
        self.action.config(text="Cancel generation")
        self.advanced.config(state="disabled")
        self.scene.config(state="disabled")
        self.history.config(state="disabled")
        self.editor.config(state="disabled")
        self.seed_entry.config(state="disabled")
        self.detail_toggle.config(state="disabled")
        self.update_seed()
        self.outcome = {}
        self.after(100, self.poll)

    def poll(self):
        while not self.events.empty():
            event = self.events.get_nowait()
            if "exit" in event:
                self.process = None
                self.ticket.close()
                self.ticket = None
                self.scene.config(state="readonly")
                self.history.config(state="readonly")
                self.advanced.config(state="normal")
                self.editor.config(state="normal")
                self.seed_entry.config(state="normal")
                self.detail_toggle.config(state="normal")
                self.update_seed()
                self.action.config(text="Generate " + self.profile["name"])
                if "result" in self.outcome:
                    self.show(Path(self.outcome["result"]))
                    self.meter["value"] = 100
                    self.message.config(
                        text="Opened an exact match from history."
                        if self.outcome.get("reused")
                        else "Saved in this run’s image history."
                    )
                elif self.outcome.get("cancelled"):
                    self.message.config(text="Generation stopped.")
                else:
                    self.message.config(text=self.outcome.get("error", "Generation failed.")[:230])
                return
            if "percent" in event:
                self.meter["value"] = event["percent"]
                self.message.config(text=event["message"])
            elif "standard" in event:
                self.show(Path(event["standard"]))
            else:
                self.outcome.update(event)
        self.after(100, self.poll)
