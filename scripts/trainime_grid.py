"""Interactive checkpoint rows, shared strength columns and a linked A/B inspector."""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageOps, ImageTk

if __package__:
    from .compare_sdxl import plan_grid
    from .trainime_home import ACCENT, INK, MUTED, PAPER, WASH, button, label, row
else:
    from compare_sdxl import plan_grid
    from trainime_home import ACCENT, INK, MUTED, PAPER, WASH, button, label, row


def edit_grid(owner):
    dialog = tk.Toplevel(owner, bg=PAPER, padx=22, pady=18)
    dialog.title("Trainime   /   Grid settings")
    dialog.transient(owner)
    dialog.geometry(f"+{owner.winfo_rootx() + 48}+{owner.winfo_rooty() + 60}")
    heading = row(dialog)
    label(heading, "Checkpoints", 14, bold=True).pack(side="left")
    button(heading, "Clear", lambda: choices.selection_clear(0, "end")).pack(side="right")
    button(heading, "All", lambda: choices.selection_set(0, "end")).pack(side="right", padx=4)
    label(dialog, "Click each row to include or remove it.", 10, MUTED).pack(anchor="w", pady=8)
    body = row(dialog)
    choices = tk.Listbox(
        body,
        selectmode="multiple",
        exportselection=False,
        activestyle="none",
        height=min(10, max(3, len(owner.available))),
        width=58,
        bg=WASH,
        fg=INK,
        selectbackground=ACCENT,
        selectforeground=PAPER,
        highlightthickness=0,
        relief="flat",
        font=("Segoe UI", 11),
    )
    scroll = ttk.Scrollbar(body, command=choices.yview)
    choices.config(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    choices.pack(fill="both", expand=True)
    paths = list(owner.available.values())
    for step, path in owner.available.items():
        choices.insert("end", f"  {step:,} steps     ·     {path.name}")
        if path in owner.selected:
            choices.selection_set("end")
    label(dialog, "LoRA strengths", 11, bold=True).pack(anchor="w", pady=(15, 6))
    entry = ttk.Entry(dialog, font=("Segoe UI", 11))
    entry.insert(0, ", ".join(str(level) for level in owner.levels))
    entry.pack(fill="x", ipady=4)
    label(dialog, "0.01 to 2.0   ·   Up to 64 combinations plus the shared base", 10, MUTED).pack(
        anchor="w", pady=8
    )

    def apply():
        selected = [paths[i] for i in choices.curselection()]
        try:
            _, levels = plan_grid(owner.folder, selected, entry.get())
        except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
            return messagebox.showerror("Check grid settings", str(error), parent=dialog)
        owner.selected, owner.levels = selected, levels
        owner.update_action()
        dialog.destroy()

    actions = row(dialog, 8)
    button(actions, "Apply", apply, True).pack(side="right")
    button(actions, "Cancel", dialog.destroy).pack(side="right", padx=6)
    dialog.bind("<Return>", lambda _: apply())
    dialog.bind("<Escape>", lambda _: (dialog.destroy(), owner.hide()))
    dialog.grab_set()
    entry.focus_set()


class GridBrowser(tk.Frame):
    def __init__(self, parent, pair_view, use_cell):
        super().__init__(parent, bg=WASH, padx=16, pady=16)
        self.record = self.pending = None
        self.images = []
        self.use_cell = use_cell
        self.mode = "Grid"
        self.tabs = {}
        tools = row(self)
        for mode in ("Grid", "A / B", "Wipe", "1:1"):
            item = button(tools, mode, lambda m=mode: self.switch(m), mode == "Grid")
            item.pack(side="left", padx=(0, 4))
            self.tabs[mode] = item
        self.files = button(tools, "Open files", None)
        self.files.pack(side="right")
        self.files.config(state="disabled")
        self.use = button(tools, "Use B in pair", self.use_selection)
        self.use.pack(side="right", padx=6)
        controls = row(self, 10)
        self.pin = button(controls, "Pin B as A", lambda: self.select(self.b, pin=True))
        self.reset = button(controls, "Base as A", lambda: self.select(0, pin=True))
        self.ref = button(controls, "Reference…", self.reference)
        self.swapped = False
        self.swap = button(controls, "Swap axes", self.swap_axes)
        for item in (self.pin, self.reset, self.ref, self.swap):
            item.config(padx=9, pady=4)
            item.pack(side="left", padx=(0, 4))
        self.zoom = ttk.Combobox(
            controls,
            state="readonly",
            width=14,
            values=("Full frame", "Upper crop", "Center crop", "Fit all"),
        )
        self.zoom.current(0)
        self.zoom.pack(side="right")
        self.zoom.bind("<<ComboboxSelected>>", lambda _: self.redraw())
        self.labels = row(self, 10)
        self.left = label(self.labels, "A    Base", 10, INK, True)
        self.left.pack(side="left")
        self.right = label(self.labels, "B    Select a cell", 10, ACCENT, True)
        self.right.pack(side="right")
        self.footer = label(
            self,
            "Click to select B. Right-click to pin A. Double-click for a closer look.",
            9,
            MUTED,
        )
        self.footer.pack(side="bottom", anchor="w", pady=(8, 0))
        self.viewport = tk.Frame(self, bg=WASH)
        self.viewport.pack(fill="both", expand=True, pady=(8, 0))
        self.viewport.rowconfigure(1, weight=1)
        self.viewport.columnconfigure(0, weight=1)
        self.header = tk.Canvas(self.viewport, bg=INK, highlightthickness=0, height=30, width=100)
        self.header.grid(row=0, column=0, sticky="ew")
        self.canvas = tk.Canvas(self.viewport, bg=WASH, highlightthickness=0, width=100, height=100)
        self.canvas.grid(row=1, column=0, sticky="nsew")
        self.vert = ttk.Scrollbar(self.viewport, command=self.canvas.yview)
        self.vert.grid(row=1, column=1, sticky="ns")
        self.horiz = ttk.Scrollbar(self.viewport, orient="horizontal", command=self.canvas.xview)
        self.horiz.grid(row=2, column=0, sticky="ew")
        self.canvas.configure(yscrollcommand=self.vert.set, xscrollcommand=self.scroll_header)
        self.canvas.bind("<Configure>", self.resize)
        self.canvas.bind(
            "<MouseWheel>", lambda e: self.canvas.yview_scroll(-int(e.delta / 120), "units")
        )
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<Button-3>", lambda e: self.click(e, pin=True))
        self.canvas.bind("<Double-Button-1>", lambda e: self.click(e, inspect=True))
        self.pair = pair_view(self)
        for widget in (self.pair, self.canvas):
            for key, dx, dy in (("Left", -1, 0), ("Right", 1, 0), ("Up", 0, -1), ("Down", 0, 1)):
                widget.bind(f"<{key}>", lambda event, x=dx, y=dy: self.navigate(x, y))
        self.empty = tk.Frame(self.viewport, bg=WASH)
        self.empty.place(relwidth=1, relheight=1)
        self.intro = tk.Frame(self.empty, bg=WASH)
        self.intro.place(relx=0.5, rely=0.5, anchor="center")
        label(self.intro, "Checkpoint comparison", 16, bold=True).pack()
        label(self.intro, "Rows show training steps. Columns show LoRA weights.", color=MUTED).pack(
            pady=8
        )
        self.update_actions()

    def scroll_header(self, start, end):
        self.horiz.set(start, end)
        self.header.xview_moveto(float(start))

    def resize(self, event):
        if self.pending:
            self.after_cancel(self.pending)
        self.pending = self.after(70, self.redraw)

    def show(self, record, images):
        self.record, self.images = record, images
        self.swapped = len(record["rows"]) > max(4, len(record["strengths"]))
        self.zoom.set("Fit all" if len(record["rows"]) > 4 else "Full frame")
        self.a, self.b = 0, 1
        self.reference_image = None
        self.thumbs = {}
        self.pair.show(None)
        self.empty.place_forget()
        self.canvas.yview_moveto(0)
        self.canvas.xview_moveto(0)
        self.switch("Grid")

    def append(self, index, image):
        if index != len(self.images):
            raise ValueError("Unexpected grid cell order")
        self.images.append(image)
        if self.mode == "Grid":
            self.redraw()
        self.update_actions()

    def coordinates(self, index):
        return divmod(index - 1, len(self.record["strengths"]))

    def grid_index(self, r, c):
        if self.swapped:
            r, c = c, r
        if not (0 <= r < len(self.record["rows"]) and 0 <= c < len(self.record["strengths"])):
            return None
        index = 1 + r * len(self.record["strengths"]) + c
        return index if index < len(self.images) else None

    def swap_axes(self):
        self.swapped = not self.swapped
        self.canvas.yview_moveto(0)
        self.canvas.xview_moveto(0)
        self.redraw()
        self.canvas.focus_set()

    def name(self, index):
        if index is None:
            return "Reference"
        if index == 0:
            return "Base"
        r, c = self.coordinates(index)
        return f"Step {self.record['rows'][r]['step']:,}   × {self.record['strengths'][c]:g}"

    def update_actions(self):
        ready = len(self.images) > 1
        for item in (self.pin, self.reset, self.ref, *self.tabs.values()):
            item.config(state="normal" if ready else "disabled")
        self.use.config(state="normal" if ready and "created" in self.record else "disabled")
        self.swap.config(state="normal" if self.record and self.mode == "Grid" else "disabled")
        if not self.record:
            return
        self.left.config(text=f"A    {self.name(self.a)}")
        self.right.config(text=f"B    {self.name(self.b)}")
        settings = self.record["settings"]
        hint = {
            "Grid": "Click for B  ·  Right-click for A  ·  Double-click to inspect",
            "1:1": "Drag to pan both images  ·  Arrow keys change B",
            "Wipe": "Drag the divider  ·  Arrow keys change B",
            "A / B": (
                "← → change checkpoint   ·   ↑ ↓ change strength"
                if self.swapped
                else "← → change strength   ·   ↑ ↓ change checkpoint"
            ),
        }
        self.footer.config(
            text=f"Seed {settings['seed']}    ·    {settings['steps']} steps    ·    "
            f"CFG {settings['guidance']:g}     |     {hint[self.mode]}"
        )

    def redraw(self):
        self.pending = None
        if not self.record or self.mode != "Grid":
            return
        columns = [f"× {level:g}" for level in self.record["strengths"]]
        rows = [f"{checkpoint['step']:,}" for checkpoint in self.record["rows"]]
        if self.swapped:
            columns, rows = rows, columns
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        if w <= 1 or h <= 1:
            return
        self.header.delete("all")
        self.canvas.delete("all")
        self.gutter = 66
        self.cell = max(
            75 if self.zoom.get() == "Fit all" else 106, (w - self.gutter) // len(columns)
        )
        landscape = self.images and self.images[0].width > self.images[0].height
        self.height = (
            max(55, (h - 1) // len(rows))
            if self.zoom.get() == "Fit all"
            else (
                min(220, self.cell)
                if self.zoom.get().endswith("crop")
                else min(290, round(self.cell * (0.77 if landscape else 1.4)))
            )
        )
        full_w = self.gutter + len(columns) * self.cell
        self.header.configure(scrollregion=(0, 0, full_w, 30))
        self.canvas.configure(
            scrollregion=(0, 0, full_w, len(rows) * self.height), yscrollincrement=30
        )
        self.header.create_text(
            self.gutter // 2,
            15,
            text="Step →" if self.swapped else "Step ↓",
            fill=PAPER,
            font=("Segoe UI", 10, "bold"),
        )
        for c, heading in enumerate(columns):
            self.header.create_text(
                self.gutter + (c + 0.5) * self.cell,
                15,
                text=heading,
                fill=PAPER,
                font=("Segoe UI", 10, "bold"),
            )
        key = (self.cell, self.height, self.zoom.get())
        if getattr(self, "last_size", None) != key:
            self.thumbs = {}
            self.last_size = key
        for r, caption in enumerate(rows):
            y = r * self.height
            self.canvas.create_text(
                self.gutter // 2,
                y + self.height // 2,
                text=caption,
                fill=INK,
                font=("Segoe UI", 10, "bold"),
            )
            for c in range(len(columns)):
                x = self.gutter + c * self.cell
                index = self.grid_index(r, c)
                mark = (
                    "B" if index == self.b else "A" if index is not None and index == self.a else ""
                )
                color = INK if mark == "A" else ACCENT
                self.canvas.create_rectangle(
                    x + 2,
                    y + 2,
                    x + self.cell - 2,
                    y + self.height - 2,
                    fill=PAPER,
                    outline=color if mark else "#cbd7dd",
                    width=3 if mark else 1,
                )
                cx, cy = x + self.cell // 2, y + self.height // 2
                if index is None:
                    self.canvas.create_text(cx, cy, text="…", fill=MUTED)
                    continue
                if index not in self.thumbs:
                    size = self.cell - 10, self.height - 10
                    source = self.images[index]
                    if self.zoom.get().endswith("crop"):
                        width, height = source.size
                        upper = self.zoom.get() == "Upper crop"
                        side = min(width, height) * (4 if upper else 3) // 6
                        left = (width - side) // 2
                        top = 0 if upper else (height - side) // 2
                        source = source.crop((left, top, left + side, top + side))
                    tile = ImageOps.contain(source, size, method=Image.Resampling.LANCZOS)
                    self.thumbs[index] = ImageTk.PhotoImage(tile, master=self.canvas)
                self.canvas.create_image(cx, cy, image=self.thumbs[index])
                if mark:
                    self.canvas.create_rectangle(
                        x + 2, y + 2, x + 27, y + 26, fill=color, outline=""
                    )
                    self.canvas.create_text(
                        x + 14, y + 14, text=mark, fill=PAPER, font=("Segoe UI", 10, "bold")
                    )

    def click(self, event, pin=False, inspect=False):
        if not self.record or not hasattr(self, "cell"):
            return
        c = int((self.canvas.canvasx(event.x) - self.gutter) // self.cell)
        r = int(self.canvas.canvasy(event.y) // self.height)
        index = self.grid_index(r, c)
        if index is not None:
            self.canvas.focus_set()
            self.select(index, pin)
            if inspect:
                self.switch("A / B")

    def navigate(self, dx, dy):
        if len(self.images) < 2:
            return
        r, c = self.coordinates(self.b)
        if self.swapped:
            r, c = c, r
        r, c = r + dy, c + dx
        index = self.grid_index(r, c)
        if index is None:
            return
        self.select(index)
        if self.mode == "Grid":
            x, y = self.gutter + c * self.cell, r * self.height
            width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
            if not self.canvas.canvasy(0) <= y <= self.canvas.canvasy(height) - self.height:
                self.canvas.yview_moveto(y / self.canvas.bbox("all")[3])
            if not self.canvas.canvasx(0) <= x <= self.canvas.canvasx(width) - self.cell:
                self.canvas.xview_moveto((x - self.gutter) / self.canvas.bbox("all")[2])

    def select(self, index, pin=False):
        if pin:
            self.a = index
            self.reference_image = None
        else:
            self.b = index
        self.switch(self.mode, keep_view=True)

    def switch(self, mode, keep_view=False):
        self.mode = mode
        for name, item in self.tabs.items():
            item.config(bg=ACCENT if name == mode else "#e3edee", fg=PAPER if name == mode else INK)
        self.update_actions()
        self.zoom.config(state="readonly" if mode == "Grid" else "disabled")
        if mode == "Grid":
            self.pair.pack_forget()
            self.viewport.pack(fill="both", expand=True, pady=(8, 0))
            self.redraw()
        else:
            self.viewport.pack_forget()
            self.pair.pack(fill="both", expand=True, pady=(8, 0))
            self.pair.update_idletasks()
            self.pair.focus_set()
            self.pair.mode = mode
            self.pair.show(
                [
                    self.reference_image if self.a is None else self.images[self.a],
                    self.images[self.b],
                ],
                keep_view=keep_view,
            )

    def reference(self):
        path = filedialog.askopenfilename(
            parent=self,
            title="Choose a local reference for A",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.webp")],
        )
        if not path:
            return
        try:
            with Image.open(Path(path)) as source:
                self.reference_image = ImageOps.pad(
                    ImageOps.exif_transpose(source).convert("RGB"), self.images[0].size, color=WASH
                )
        except (OSError, ValueError) as error:
            return messagebox.showerror("Cannot open reference", str(error), parent=self)
        self.a = None
        self.switch("A / B")

    def use_selection(self):
        r, c = self.coordinates(self.b)
        self.use_cell(self.record, self.record["rows"][r], self.record["strengths"][c])
