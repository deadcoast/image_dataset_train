"""Browse the local Ruth library, try an outfit, or select whole looks for training."""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from PIL import Image, ImageTk

if __package__:
    from . import ruth_library as db
    from .trainime_compare import PairView
    from .trainime_home import ACCENT, INK, MUTED, PAPER, WASH, button, label, row
else:
    import ruth_library as db
    from trainime_compare import PairView
    from trainime_home import ACCENT, INK, MUTED, PAPER, WASH, button, label, row


class References(tk.Frame):
    def __init__(self, home, frames):
        super().__init__(home, bg=WASH)
        self.home = home
        self.load(frames)
        self.selected = self.eligible.intersection(db.CORE)
        self.look = db.FACE[0]
        self.pose = db.FACE[1]

        left = tk.Frame(self, bg=PAPER, padx=18, pady=14)
        left.pack(side="left", fill="y")
        label(left, "Ruth Warbux", 18, bold=True).pack(anchor="w")
        label(left, "Soccer season   /   Morph B", 10, ACCENT, True).pack(anchor="w")
        self.search = tk.StringVar(self)
        label(left, "Find a look or detail", 10, bold=True).pack(anchor="w", pady=(14, 4))
        ttk.Entry(left, textvariable=self.search, width=28).pack(fill="x")
        self.search.trace_add("write", self.filter)
        self.filter_by = ttk.Combobox(
            left,
            state="readonly",
            values=[
                "All looks",
                "Training selection",
                "Creator approved",
                "Build reference",
                "Self-reviewed",
            ],
        )
        self.filter_by.current(0)
        self.filter_by.pack(fill="x", pady=7)
        self.filter_by.bind("<<ComboboxSelected>>", self.filter)
        self.train = button(left, "", self.prepare, True)
        self.train.pack(side="bottom", fill="x", pady=(8, 0))
        self.summary = label(left, "", 9, MUTED)
        self.summary.config(justify="left", wraplength=230)
        self.summary.pack(side="bottom", anchor="w", pady=(6, 0))
        self.include = tk.BooleanVar(self)
        self.toggle = tk.Checkbutton(
            left,
            text="Include look in training",
            variable=self.include,
            command=self.toggle_look,
            bg=PAPER,
            activebackground=PAPER,
            fg=INK,
        )
        self.toggle.pack(side="bottom", anchor="w", pady=(6, 0))
        counts = row(left)
        self.count = label(counts, "", 9, MUTED)
        self.count.pack(side="left", pady=(0, 4))
        refresh = button(counts, "Refresh copy", self.refresh)
        refresh.config(font=("Segoe UI", 9), padx=6, pady=3)
        refresh.pack(side="right", pady=(0, 4))
        box = tk.Frame(left, bg=PAPER)
        box.pack(fill="both", expand=True)
        self.listing = tk.Listbox(
            box,
            width=26,
            height=4,
            relief="flat",
            bg=PAPER,
            fg=INK,
            activestyle="none",
            selectbackground=ACCENT,
            selectforeground=PAPER,
            exportselection=False,
            highlightthickness=0,
            font=("Segoe UI", 11),
        )
        scroll = ttk.Scrollbar(box, command=self.listing.yview)
        scroll.pack(side="right", fill="y")
        self.listing.config(yscrollcommand=scroll.set)
        self.listing.pack(fill="both", expand=True)
        self.listing.bind("<<ListboxSelect>>", self.choose)

        self.panel = tk.Frame(self, bg=WASH, padx=18, pady=12)
        self.panel.pack(fill="both", expand=True)
        line = row(self.panel)
        self.title = label(line, "", 15, bold=True)
        self.title.pack(side="left")
        self.try_look = button(line, "Use in Create", self.use, True)
        self.try_look.pack(side="right")
        self.compare = button(line, "Compare with image", self.match)
        self.compare.pack(side="right", padx=8)
        self.note = label(self.panel, "", 10, ACCENT, True)
        self.note.pack(anchor="w", pady=(0, 8))
        bottom = tk.Frame(self.panel, bg=WASH)
        bottom.pack(side="bottom", fill="x", pady=(8, 0))
        self.caption_kind = label(bottom, "", 9, MUTED, True)
        self.caption_kind.pack(anchor="w")
        self.caption = label(bottom, "", 10)
        self.caption.config(justify="left", wraplength=520)
        self.caption.pack(anchor="w", fill="x")
        bottom.bind("<Configure>", lambda e: self.caption.config(wraplength=max(260, e.width - 5)))
        self.strip = tk.Frame(self.panel, bg=WASH)
        self.strip.pack(side="left", fill="y", padx=(0, 12))
        self.viewer = PairView(self.panel)
        self.viewer.pack(fill="both", expand=True)
        self.filter()

    def load(self, frames):
        self.looks = {}
        for frame in frames:
            self.looks.setdefault(frame["look"], []).append(frame)
        self.eligible = {k for k, views in self.looks.items() if all(f["tags"] for f in views)}

    def refresh(self):
        folder = Path(__file__).resolve().parents[2] / "ruth_warbux"
        if not folder.is_dir():
            path = filedialog.askdirectory(parent=self, title="Choose the Ruth database folder")
            if not path:
                return
            folder = Path(path)
        self.summary.config(text="Checking the selected files…", fg=MUTED)
        self.update_idletasks()
        try:
            frames = db.snapshot(folder)
        except (OSError, ValueError, KeyError, TypeError) as error:
            self.summary.config(text=f"Kept the previous copy. {error}", fg="#8a4807")
            return
        self.home.frames[:] = frames
        self.load(frames)
        self.selected.intersection_update(self.eligible)
        self.filter()
        self.summary.config(text=f"Local copy updated   ·   {len(frames)} images")

    def filter(self, *_):
        query = self.search.get().casefold().strip()
        kind = self.filter_by.get()
        self.visible = [
            k
            for k, views in self.looks.items()
            if (
                kind == "All looks"
                or (kind == "Training selection" and k in self.selected)
                or kind == views[0]["status"]
            )
            and (
                query in db.name(k).casefold()
                or any(
                    query in (db.label_for(f) + " " + f["original"] + " " + f["tags"]).casefold()
                    for f in views
                )
            )
        ]
        self.listing.delete(0, "end")
        for look in self.visible:
            self.listing.insert("end", ("✓  " if look in self.selected else "    ") + db.name(look))
        self.count.config(text=f"{len(self.visible)} of {len(self.looks)} looks")
        count = sum(len(self.looks[k]) for k in self.selected)
        self.summary.config(
            text=f"{len(self.selected)} looks selected   ·   All on white\n"
            "White space gets less training weight.",
            fg=MUTED,
        )
        self.train.config(text=f"Train on {count} images…", state="normal" if count else "disabled")
        if not self.visible:
            self.panel.pack_forget()
            self.toggle.config(state="disabled")
            self.include.set(False)
            self.count.config(text="No matches")
            return
        self.panel.pack(fill="both", expand=True)
        index = self.visible.index(self.look) if self.look in self.visible else 0
        self.listing.selection_set(index)
        self.listing.activate(index)
        self.listing.see(index)
        self.choose()

    def choose(self, event=None):
        if not self.listing.curselection():
            return
        self.look = self.visible[self.listing.curselection()[0]]
        frames = self.looks[self.look]
        self.title.config(text=db.name(self.look))
        self.include.set(self.look in self.selected)
        self.toggle.config(state="normal" if self.look in self.eligible else "disabled")
        for child in self.strip.winfo_children():
            child.destroy()
        for i in range(4):
            self.strip.rowconfigure(i, weight=0, uniform="")
        self.buttons = {}
        for frame in frames:
            pose = frame["pose"]
            with Image.open(db.photo(frame)) as image:
                image.thumbnail((70, 85))
                thumb = ImageTk.PhotoImage(image, master=self)
                image.thumbnail((42, 56))
                compact = ImageTk.PhotoImage(image, master=self)
            item = button(self.strip, db.POSES.get(pose, "Action"), lambda f=frame: self.show(f))
            item.config(image=thumb, compound="top", padx=8, pady=3, width=82, font=("Segoe UI", 9))
            item.image = thumb
            item.compact = compact
            item.bind("<Configure>", self.fit_thumbnail)
            index = len(self.buttons)
            self.strip.rowconfigure(index, weight=1, uniform="poses")
            item.grid(row=index, column=0, sticky="nsew", pady=(0, 4))
            self.buttons[pose] = item
        selected = next((f for f in frames if f["pose"] == self.pose), frames[0])
        self.show(selected)

    @staticmethod
    def fit_thumbnail(event):
        tile = event.widget
        small = event.height < 116
        if getattr(tile, "small", False) != small:
            tile.small = small
            tile.config(image=tile.compact if small else tile.image)

    def show(self, frame):
        self.frame = frame
        self.pose = frame["pose"]
        for key, item in self.buttons.items():
            active = key == self.pose
            item.config(bg=ACCENT if active else PAPER, fg=PAPER if active else INK)
        role = {db.FACE: "Face reference", db.BODY: "Build reference", db.STEP: "Forward step"}
        detail = role.get((self.look, self.pose), db.POSES.get(self.pose, db.name(self.pose)))
        status = frame["status"]
        if status == "Build reference":
            status = "T1   ·   Awaiting creator selection"
        self.note.config(text=f"{detail}   /   {status}   /   1024 × 1536")
        with Image.open(db.photo(frame)) as image:
            self.viewer.show([image.convert("RGB")])
        if frame["tags"]:
            self.caption_kind.config(text="TRAINING CAPTION")
            self.caption.config(text=db.training_caption(frame))
        else:
            self.caption_kind.config(text="REFERENCE ONLY    /    ORIGINAL CAPTION")
            self.caption.config(text=frame["original"])
        self.update_actions()

    def update_actions(self):
        creator = self.home.creator
        self.try_look.config(
            state="normal" if self.frame["tags"] and self.home.ruth_run() else "disabled"
        )
        self.sample = None
        if creator and not creator.current:
            # Only fall back to a public example explicitly chosen in this run's profile.
            scene = {
                "CLOSE_UP": "Cafe portrait",
                "FRONT_STANDING": "Street style",
                "LOOKBACK_GAZE": "Walking turn",
            }.get(self.pose, "Side walk")
            for item in creator.scenes:
                if item["name"] == scene and item.get("sample"):
                    path = creator.folder / "creations" / item["sample"]
                    if path in creator.saved:
                        self.sample = path
        self.compare.config(
            text="Compare to sample" if self.sample else "Compare with image",
            state="normal" if creator and (creator.current or self.sample) else "disabled",
        )

    def toggle_look(self):
        if self.include.get():
            self.selected.add(self.look)
        else:
            self.selected.discard(self.look)
        self.filter()

    def use(self):
        self.home.run_choice.current(self.home.runs.index(self.home.ruth_run()))
        self.home.show_run()
        self.home.show_create()
        if self.home.creator and self.home.creator.winfo_manager():
            self.home.creator.use_reference(self.frame)

    def match(self):
        self.home.run_choice.current(self.home.runs.index(self.home.creator.folder))
        self.home.show_run()
        self.home.show_create()
        if self.home.creator.winfo_manager():
            if self.sample:
                creator = self.home.creator
                creator.history.current(creator.saved.index(self.sample))
                creator.load_saved(None)
            self.home.creator.compare_reference(self.frame)

    def prepare(self):
        frames = [frame for k, views in self.looks.items() if k in self.selected for frame in views]
        try:
            folder = db.prepare_selection(frames)
        except (OSError, ValueError) as error:
            self.summary.config(text=str(error), fg="#8a4807")
            return
        self.home.new_run(curated=folder)
