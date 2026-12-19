"""Compare training runs across prompts, seeds and LoRA strengths."""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, font, messagebox, ttk

from PIL import Image, ImageOps, ImageTk

if __package__:
    from .compare_sdxl import grid_axes, grid_cases, plan_grid
    from .trainime_home import ACCENT, INK, MUTED, PAPER, WASH, button, label, row
else:
    from compare_sdxl import grid_axes, grid_cases, plan_grid
    from trainime_home import ACCENT, INK, MUTED, PAPER, WASH, button, label, row


def place_dialog(dialog, owner):
    dialog.update_idletasks()
    x = min(owner.winfo_rootx() + 30, dialog.winfo_screenwidth() - dialog.winfo_reqwidth() - 30)
    y = min(owner.winfo_rooty() + 30, dialog.winfo_screenheight() - dialog.winfo_reqheight() - 78)
    dialog.geometry(f"+{max(0, x)}+{max(0, y)}")
    dialog.grab_set()


def edit_cases(owner):
    dialog = tk.Toplevel(owner, bg=PAPER, padx=20, pady=18)
    dialog.title("Trainime   /   Prompts and seeds")
    dialog.transient(owner)
    label(dialog, "Prompts and seeds", 15, bold=True).pack(anchor="w")
    label(dialog, "Each scene uses the same seeds so you can check consistency.", 10, MUTED).pack(
        anchor="w", pady=6
    )
    label(dialog, "Add these words to the start of every prompt (optional)", 10, bold=True).pack(
        anchor="w", pady=(4, 2)
    )
    common = ttk.Entry(dialog, font=("Segoe UI", 10))
    common.pack(fill="x", ipady=3, pady=(0, 8))
    label(dialog, "Scene prompts · start each new scene on a new line", 10, bold=True).pack(
        anchor="w", pady=(0, 4)
    )
    body = row(dialog)
    text = tk.Text(
        body,
        bg=WASH,
        fg=INK,
        width=80,
        height=10,
        wrap="word",
        undo=True,
        relief="flat",
        padx=10,
        pady=8,
        spacing3=10,
        font=("Segoe UI", 11),
    )
    bar = ttk.Scrollbar(body, command=text.yview)
    text.config(yscrollcommand=bar.set)
    bar.pack(side="right", fill="y")
    text.pack(fill="both", expand=True)
    text.insert("1.0", owner.values()["prompt"])
    label(
        dialog, "Seeds · each number gives the scene a different starting image", 10, bold=True
    ).pack(anchor="w", pady=(10, 4))
    seeds = ttk.Entry(dialog, font=("Segoe UI", 11))
    seeds.insert(0, owner.inputs["seed"].get())
    seeds.pack(fill="x", ipady=4)
    footer = row(dialog, 12)

    def apply():
        try:
            prompts, numbers = grid_axes(text.get("1.0", "end-1c"), seeds.get(), 1)
        except ValueError as error:
            return messagebox.showerror("Check prompts and seeds", str(error), parent=dialog)
        prefix = common.get().strip().rstrip(",")
        if prefix:
            prompts = [f"{prefix}, {prompt}" for prompt in prompts]
        owner.set_values(
            {**owner.values(), "prompt": "\n".join(prompts), "seed": ", ".join(map(str, numbers))}
        )
        dialog.destroy()

    button(footer, "Apply set", apply, True).pack(side="right")
    button(footer, "Cancel", dialog.destroy).pack(side="right", padx=6)
    label(footer, "Separate seeds with spaces or commas.", 10, MUTED).pack(side="left")
    dialog.bind("<Escape>", lambda _: (dialog.destroy(), owner.hide()))
    place_dialog(dialog, owner)
    text.focus_set()


def edit_grid(owner):
    dialog = tk.Toplevel(owner, bg=PAPER, padx=22, pady=18)
    dialog.title("Trainime   /   Models to compare")
    dialog.transient(owner)
    heading = row(dialog)
    label(heading, "Which versions should be compared?", 14, bold=True).pack(side="left")
    button(heading, "Clear", lambda: choices.selection_clear(0, "end")).pack(side="right")
    button(heading, "Select all", lambda: choices.selection_set(0, "end")).pack(
        side="right", padx=4
    )
    label(
        dialog,
        "A checkpoint is a saved point in training. Click rows to select or remove them.",
        10,
        MUTED,
    ).pack(anchor="w", pady=8)
    body = row(dialog)
    choices = tk.Listbox(
        body,
        selectmode="multiple",
        exportselection=False,
        activestyle="none",
        height=min(12, max(3, len(owner.grid_options))),
        width=66,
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
    paths = [path for _, path in owner.grid_options]
    for title, path in owner.grid_options:
        choices.insert("end", f"  {title}")
        if path in owner.selected:
            choices.selection_set("end")
    label(dialog, "LoRA strengths", 11, bold=True).pack(anchor="w", pady=(15, 6))
    entry = ttk.Entry(dialog, font=("Segoe UI", 11))
    entry.insert(0, ", ".join(str(level) for level in owner.levels))
    entry.pack(fill="x", ipady=4)
    label(
        dialog,
        "1.0 applies the full LoRA. Use commas to compare values from 0.01 to 2.0.",
        10,
        MUTED,
    ).pack(anchor="w", pady=8)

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
    label(actions, "Up to 64 LoRA images across all tests", 10, MUTED).pack(side="left")
    dialog.bind("<Return>", lambda _: apply())
    dialog.bind("<Escape>", lambda _: (dialog.destroy(), owner.hide()))
    place_dialog(dialog, owner)
    entry.focus_set()


# Square size relative to the shorter side, then position in the vertical margin.
# Fixed framing keeps scale and ground position comparable across versions.
CROPS = {
    "Upper crop": (2 / 3, 0),
    "Torso + hips": (2 / 3, 0.25),
    "Center crop": (0.5, 0.5),
    "Feet + floor": (0.5, 1),
}


def frame_image(image, framing):
    if framing not in CROPS:
        return image
    scale, position = CROPS[framing]
    side = max(1, int(min(image.size) * scale))
    if framing == "Feet + floor":
        # A long stride can put either shoe outside a centered square.
        return image.crop((0, image.height - side, image.width, image.height))
    left = (image.width - side) // 2
    top = int((image.height - side) * position)
    return image.crop((left, top, left + side, top + side))


class GridBrowser(tk.Frame):
    def __init__(self, parent, pair_view, use_cell, export_cell=None):
        super().__init__(parent, bg=WASH, padx=16, pady=10)
        self.record = self.pending = None
        self.images = []
        self.use_cell = use_cell
        self.export_cell = export_cell
        self.suggested = None
        self.main_font = font.Font(root=self, family="Segoe UI", size=10, weight="bold")
        self.sub_font = font.Font(root=self, family="Segoe UI", size=9)
        self.mode = "Grid"
        self.multi = self.swapped = False
        self.show_tools = False
        self.top = row(self)
        self.heading = label(self.top, "", 14, bold=True)
        self.heading.config(width=1)
        self.inspect = button(self.top, "Inspect pair", lambda: self.switch("A / B"), True)
        self.files = button(self.top, "Open files", None)
        self.files.config(state="disabled")
        self.more = button(self.top, "Tools ▾", self.toggle_tools)
        self.use = button(self.top, "Reuse right image", self.use_selection, True)
        self.export = button(self.top, "Export LoRA", self.export_selection, True)
        self.export.config(padx=10, pady=5)
        self.tabs = {}
        for mode, name in (
            ("Grid", "‹  Grid"),
            ("A / B", "Side by side"),
            ("Wipe", "Slide divider"),
            ("1:1", "Actual size"),
        ):
            item = button(self.top, name, lambda m=mode: self.switch(m))
            self.tabs[mode] = item
        for item in (self.inspect, self.files, self.more, self.use, *self.tabs.values()):
            item.config(padx=10, pady=5)
        controls = self.controls = row(self, 8)
        self.filters = tk.Frame(controls, bg=WASH)
        self.prompt_filter = ttk.Combobox(self.filters, width=23, state="readonly")
        self.seed_filter = ttk.Combobox(self.filters, width=14, state="readonly")
        for widget in (self.prompt_filter, self.seed_filter):
            widget.pack(side="left", padx=(0, 6))
            widget.bind("<<ComboboxSelected>>", self.filter_cases)
        self.case_label = label(controls, "", 10, MUTED)
        self.details = button(controls, "Prompt details", self.show_details)
        self.details.config(padx=8, pady=3)
        self.zoom = ttk.Combobox(
            controls,
            state="readonly",
            width=14,
            values=("Full frame", *CROPS, "Fit all"),
        )
        self.zoom.current(0)
        self.zoom.bind("<<ComboboxSelected>>", self.change_framing)
        self.tools = tk.Frame(self, bg=PAPER, padx=6, pady=6)
        self.pin = button(
            self.tools, "Pin selection on left", lambda: self.select(self.b, pin=True)
        )
        self.reset = button(self.tools, "Base on left", self.base_as_a)
        self.match = button(self.tools, "Match rows", self.match_case)
        self.ref = button(self.tools, "Load reference…", self.reference)
        self.swap = button(self.tools, "Swap axes", self.swap_axes)
        for item in (self.pin, self.reset, self.ref, self.match, self.swap):
            item.config(padx=6, pady=4)
        self.labels = tk.Frame(self, bg=WASH)
        self.labels.bind("<Configure>", self.wrap_labels)
        self.left = label(self.labels, "", 10, INK, True)
        self.right = label(self.labels, "", 10, ACCENT, True)
        for item, color in ((self.left, INK), (self.right, ACCENT)):
            item.config(bg=color, fg=PAPER, pady=6, anchor="center", width=1, justify="center")
            item.pack(
                side="left", expand=True, fill="x", padx=(0, 3) if item == self.left else (3, 0)
            )
        foot = tk.Frame(self, bg=WASH)
        foot.pack(side="bottom", fill="x", pady=(6, 0))
        self.pager = tk.Frame(foot, bg=WASH)
        self.previous = button(self.pager, "‹  Previous", lambda: self.step_case(-1))
        self.next = button(self.pager, "Next  ›", lambda: self.step_case(1), True)
        for item in self.previous, self.next:
            item.config(padx=10, pady=4)
        self.previous.pack(side="left")
        self.position = label(self.pager, "", 10, bold=True)
        self.position.pack(side="left", padx=12)
        self.next.pack(side="left")
        self.footer = label(foot, "", 9, MUTED)
        self.footer.config(width=1, justify="left")
        self.footer.pack(side="left", expand=True, fill="x")
        self.footer.bind(
            "<Configure>", lambda e: self.footer.config(wraplength=max(220, e.width - 4))
        )
        self.viewport = tk.Frame(self, bg=WASH)
        self.viewport.rowconfigure(1, weight=1)
        self.viewport.columnconfigure(0, weight=1)
        self.header = tk.Canvas(self.viewport, bg=INK, highlightthickness=0, height=54, width=100)
        self.header.grid(row=0, column=0, sticky="ew")
        self.canvas = tk.Canvas(
            self.viewport, bg=WASH, highlightthickness=0, width=100, height=100, cursor="hand2"
        )
        self.canvas.grid(row=1, column=0, sticky="nsew")
        self.vert = ttk.Scrollbar(self.viewport, command=self.canvas.yview)
        self.vert.grid(row=1, column=1, sticky="ns")
        self.horiz = ttk.Scrollbar(self.viewport, orient="horizontal", command=self.canvas.xview)
        self.horiz.grid(row=2, column=0, sticky="ew")
        self.canvas.configure(yscrollcommand=self.vert.set, xscrollcommand=self.scroll_header)
        self.canvas.bind("<Configure>", self.resize)
        self.canvas.bind("<MouseWheel>", self.wheel)
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<Button-3>", lambda e: self.click(e, pin=True))
        self.canvas.bind("<Double-Button-1>", lambda e: self.click(e, inspect=True))
        self.pair = pair_view(self)
        for widget in (self.pair, self.canvas):
            for key, dx, dy in (("Left", -1, 0), ("Right", 1, 0), ("Up", 0, -1), ("Down", 0, 1)):
                widget.bind(f"<{key}>", lambda event, x=dx, y=dy: self.navigate(x, y))
        self.empty = tk.Frame(self, bg=WASH)
        self.empty.place(relwidth=1, relheight=1)
        self.intro = tk.Frame(self.empty, bg=WASH)
        self.intro.place(relx=0.5, rely=0.5, anchor="center")
        label(self.intro, "Which version keeps the character consistent?", 16, bold=True).pack()
        label(self.intro, "Choose the versions to test, then generate a grid.", 11, MUTED).pack(
            pady=(12, 3)
        )
        label(
            self.intro,
            "Compare the same scene across training steps, strengths or runs.",
            10,
            MUTED,
        ).pack()
        self.update_actions()

    def wrap_labels(self, event):
        width = max(240, event.width // 2 - 14)
        for item in (self.left, self.right):
            item.configure(wraplength=width)

    def toggle_tools(self):
        self.show_tools = not self.show_tools
        self.more.config(text="Tools ▴" if self.show_tools else "Tools ▾")
        if self.show_tools:
            self.tools.pack(after=self.controls, fill="x", pady=(7, 0))
        else:
            self.tools.pack_forget()

    def layout(self, mode):
        grid = mode == "Grid"
        for widget in self.top.pack_slaves():
            widget.pack_forget()
        for widget in self.controls.pack_slaves():
            widget.pack_forget()
        if self.export_cell:
            self.export.pack(side="right", padx=(6, 0))
        if grid:
            self.inspect.pack(side="right")
            self.files.pack(side="right", padx=6)
            self.more.pack(side="right")
            self.heading.pack(side="left", fill="x", expand=True)
            self.labels.pack_forget()
        else:
            for tab in self.tabs.values():
                tab.pack(side="left", padx=(0, 4))
            self.use.pack(side="right")
            self.more.pack(side="right", padx=6)
            self.labels.pack(fill="x", pady=(8, 0))
        if mode != "1:1":
            self.zoom.pack(side="right")
        if self.multi:
            self.pager.pack(side="right")
            self.filters.pack(side="left")
        else:
            self.pager.pack_forget()
            self.case_label.pack(side="left", padx=(0, 10))
        self.details.pack(side="left")
        for item in self.tools.pack_slaves():
            item.pack_forget()
        for item in (self.pin, self.reset, self.ref, self.match, self.swap):
            if (item == self.match and not self.multi) or (item == self.swap and not grid):
                continue
            item.pack(side="left", padx=(0, 4))

    def show_details(self):
        record = self.record
        settings = record["settings"]
        case = self.b // self.stride
        prompt, seed = self.cases[case]
        dialog = tk.Toplevel(self, bg=PAPER, padx=20, pady=16)
        dialog.title("Trainime   /   Image settings")
        dialog.transient(self.winfo_toplevel())
        label(dialog, self.case_names[case], 15, bold=True).pack(anchor="w")
        label(
            dialog,
            f"Seed {seed}   ·   {settings['size']}   ·   {settings.get('sampler', 'Euler')}   ·   "
            f"{settings['steps']} sampling steps   ·   CFG {settings['guidance']:g}"
            + (
                f"   ·   {settings['pose_steps']} base-only steps"
                if settings.get("pose_steps")
                else ""
            ),
            10,
            MUTED,
        ).pack(anchor="w", pady=(4, 12))
        label(dialog, "Prompt and settings for the selected image", 11, bold=True).pack(anchor="w")
        body = row(dialog, 6)
        text = tk.Text(
            body,
            bg=WASH,
            fg=INK,
            wrap="word",
            font=("Segoe UI", 10),
            height=16,
            width=68,
            relief="flat",
            padx=10,
            pady=8,
        )
        bar = ttk.Scrollbar(body, command=text.yview)
        text.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        text.pack(fill="both", expand=True)
        lines = [
            prompt,
            "",
            "Negative prompt",
            settings["negative_prompt"] or "None",
            "",
            "Base model",
            str(record.get("model") or "Loading…"),
        ]
        if self.b % self.stride:
            r, _ = divmod(self.b % self.stride - 1, len(record["strengths"]))
            lines.extend(["", self.name(self.b), str(record["rows"][r]["weights"])])
        text.insert("1.0", "\n".join(lines))
        text.config(state="disabled")

        def copy(value, control):
            dialog.clipboard_clear()
            dialog.clipboard_append(str(value))
            caption = control["text"]
            control.config(text="Copied", state="disabled")
            control.after(1100, lambda: control.config(text=caption, state="normal"))

        for caption, value in (
            ("Copy prompt", prompt),
            ("Copy negative", settings["negative_prompt"]),
            ("Copy seed", seed),
        ):
            if value != "":
                control = button(dialog, caption, None)
                control.config(command=lambda v=value, c=control: copy(v, c))
                control.pack(side="left", padx=(0, 6), pady=(10, 0))
        button(dialog, "Close", dialog.destroy, True).pack(side="right", pady=(10, 0))
        dialog.bind("<Escape>", lambda _: (dialog.destroy(), self.winfo_toplevel().hide()))
        place_dialog(dialog, self)
        text.focus_set()

    def scroll_header(self, start, end):
        self.horiz.set(start, end)
        self.header.xview_moveto(float(start))

    def resize(self, event):
        if self.pending:
            self.after_cancel(self.pending)
        self.pending = self.after(70, lambda: self.redraw(focus=True))

    @staticmethod
    def prompt_names_for(record):
        prompts = record.get("prompts", [record["settings"]["prompt"]])
        names = record.get("prompt_labels") or []
        if len(names) == len(prompts):
            return names
        # Old grids have no scene titles. Use a distinctive tag from each prompt.
        names = []
        tags = [[part.strip() for part in prompt.split(",") if part.strip()] for prompt in prompts]
        for i, parts in enumerate(tags):
            other = {tag for j, line in enumerate(tags) if j != i for tag in line}
            unique = next((tag for tag in parts if other and tag not in other), "")
            names.append(f"Prompt {i + 1}" + (f" · {unique[:24]}" if unique else ""))
        return names

    def show(self, record, images, recommended=None):
        self.record, self.images = record, images
        self.cases = grid_cases(record)
        self.visible = list(range(len(self.cases)))
        self.multi = len(self.cases) > 1
        self.by_case = self.multi or len(record["strengths"]) == 1
        self.stride = len(record["rows"]) * len(record["strengths"]) + 1
        self.swapped = not self.by_case and len(record["rows"]) > max(4, len(record["strengths"]))
        self.zoom.set("Fit all" if self.swapped else "Full frame")
        versions = len(record["rows"])
        title = f"{versions} checkpoint{'s' if versions != 1 else ''}"
        if len(record["strengths"]) > 1:
            title += f" at {len(record['strengths'])} strengths"
        self.heading.config(text=record.get("title") or title)
        self.prompt_names = self.prompt_names_for(record)
        self.case_names = [p for p in self.prompt_names for _ in record.get("seeds", [None])]
        self.case_label.config(text=f"Seed {self.cases[0][1]}   ·   Same prompt for every image")
        self.a, self.b = 0, 1
        self.follow = None
        if self.multi:
            self.prompt_filter["values"] = ["All prompts", *self.prompt_names]
            self.seed_filter["values"] = ["All seeds"] + [f"Seed {s}" for s in record["seeds"]]
            self.prompt_filter.current(0)
            self.seed_filter.current(0)
        if self.by_case:
            self.follow = 1 if self.stride > 2 else 0
            if len(images) > 2 and self.stride > 2:
                self.a, self.b = 1, 2
        self.suggested = None
        # A saved visual review compares these specific weights across runs.
        # The automatic tag suggestion applies only within its own training run.
        # A matched review can report a tie or a shared failure without picking a LoRA.
        self.review_summary = "" if record.get("review_pick") else record.get("review_summary", "")
        if record.get("review_pick") or any("run" in item for item in record["rows"]):
            recommended = None
            for item in record["rows"]:
                if item.get("lora_sha256") and item["lora_sha256"] == record.get("review_pick"):
                    recommended = Path(item["weights"])
                    self.review_summary = record.get("review_summary", "")
                    break
        if recommended and record["strengths"] == [1.0] and len(images) >= self.stride:
            for column, item in enumerate(record["rows"], 1):
                if Path(item["weights"]) == recommended:
                    self.suggested = column
                    if self.stride > 3:
                        self.follow = self.a = 0
                        self.b = column
                    break
        self.reference_image = None
        self.thumbs = {}
        self.pair.show(None)
        self.empty.place_forget()
        self.canvas.yview_moveto(0)
        self.canvas.xview_moveto(0)
        self.layout("Grid")
        self.switch("Grid")

    def append(self, index, image):
        if index != len(self.images):
            raise ValueError("Unexpected grid cell order")
        self.images.append(image)
        if (
            self.by_case
            and index == 2
            and self.stride > 2
            and self.follow == 1
            and self.mode == "Grid"
        ):
            self.a, self.b = 1, 2
        if self.mode == "Grid":
            self.redraw()
        self.update_actions()

    def coordinates(self, index):
        if self.by_case:
            case, variant = divmod(index, self.stride)
            return self.visible.index(case), variant
        return divmod(index - 1, len(self.record["strengths"]))

    def filter_cases(self, event):
        p, s = self.prompt_filter.current(), self.seed_filter.current()
        count = len(self.record["seeds"])
        self.visible = [
            i
            for i in range(len(self.cases))
            if (not p or i // count == p - 1) and (not s or i % count == s - 1)
        ]
        case, variant = divmod(self.b, self.stride)
        self.canvas.yview_moveto(0)
        self.canvas.xview_moveto(0)
        if case not in self.visible:
            self.select(self.visible[0] * self.stride + variant)
        else:
            self.switch(self.mode, keep_view=True)
        if self.mode == "Grid":
            self.ensure_visible()
            self.canvas.focus_set()

    def step_case(self, direction):
        if self.swapped:
            self.navigate(direction, 0)
        else:
            self.navigate(0, direction)
        if self.mode == "Grid":
            self.canvas.focus_set()

    def wheel(self, event):
        if (
            self.multi
            and not self.swapped
            and self.height >= self.canvas.winfo_height() - 1
            and len(self.images) == self.stride * len(self.cases)
        ):
            self.step_case(-1 if event.delta > 0 else 1)
        else:
            self.canvas.yview_scroll(-int(event.delta / 120), "units")

    def grid_index(self, r, c):
        if self.swapped:
            r, c = c, r
        if self.by_case:
            if not (0 <= r < len(self.visible) and 0 <= c < self.stride):
                return None
            index = self.visible[r] * self.stride + c
            return index if index < len(self.images) else None
        if not (0 <= r < len(self.record["rows"]) and 0 <= c < len(self.record["strengths"])):
            return None
        index = 1 + r * len(self.record["strengths"]) + c
        return index if index < len(self.images) else None

    def swap_axes(self):
        self.swapped = not self.swapped
        self.canvas.yview_moveto(0)
        self.canvas.xview_moveto(0)
        self.redraw(focus=True)
        self.canvas.focus_set()

    @staticmethod
    def checkpoint(row):
        step = f"{row['step']:,} steps"
        if row.get("label"):
            return row["label"], step
        return step, ""

    def variant(self, index):
        if not index:
            return "Base model", "Without LoRA"
        r, c = divmod(index - 1, len(self.record["strengths"]))
        title, step = self.checkpoint(self.record["rows"][r])
        level = float(self.record["strengths"][c])
        return title, (step + "   ·   " if step else "") + f"Strength {level}"

    def name(self, index):
        if index is None:
            return "Reference image"
        case, variant = divmod(index, self.stride)
        main, sub = self.variant(variant)
        if variant == self.suggested:
            main += " (suggested)"
        if self.multi:
            main += f"   ·   {self.case_names[case]}   ·   Seed {self.cases[case][1]}"
        return f"{main}\n{sub}"

    def update_actions(self):
        ready = len(self.images) > 1
        for item in (self.pin, self.reset, self.ref, self.match, self.inspect, *self.tabs.values()):
            item.config(state="normal" if ready else "disabled")
        self.use.config(
            state="normal"
            if ready and "created" in self.record and self.b % self.stride
            else "disabled"
        )
        self.export.config(state=self.use["state"])
        if not self.record:
            return
        self.left.config(text=self.name(self.a))
        self.right.config(text=self.name(self.b))
        if self.multi:
            state = "readonly" if len(self.images) == self.stride * len(self.cases) else "disabled"
            self.prompt_filter.config(state=state)
            self.seed_filter.config(state=state)
            self.match.config(text="Unlink rows" if self.follow is not None else "Match rows")
            pos, variant = self.coordinates(self.b)
            self.position.config(text=f"Test {pos + 1} of {len(self.visible)}")
            self.previous.config(state="normal" if pos else "disabled")
            can_advance = pos + 1 < len(self.visible) and self.visible[
                pos + 1
            ] * self.stride + variant < len(self.images)
            self.next.config(state="normal" if can_advance else "disabled")
        hint = {
            "Grid": "Click to select. Right-click to pin. Double-click to compare.",
            "1:1": "Drag to pan both images. Arrow keys move the selection.",
            "Wipe": "Drag the divider to reveal either image.",
            "A / B": "Arrow keys change the right image. Return to Grid to pick a new pair.",
        }
        if self.multi and self.follow is not None:
            hint["A / B"] = "Each test uses the same prompt and seed for both versions."
        if self.suggested:
            hint["Grid"] = "★ " + (
                self.review_summary
                or "Suggested checkpoint. Double-click to compare. Export saves the selected LoRA."
            )
        elif self.review_summary:
            hint["Grid"] = self.review_summary
        cases = self.record.get("case_notes")
        if isinstance(cases, list) and self.a is not None:
            case = self.b // self.stride
            if case == self.a // self.stride and case < len(cases) and isinstance(cases[case], str):
                hint["A / B"] = f"Row review   ·   {cases[case]}"
        # A review belongs to the exact two saved images, even if the sides are swapped.
        notes = self.record.get("review_notes")
        if isinstance(notes, dict) and self.a is not None:
            key = f"{min(self.a, self.b)},{max(self.a, self.b)}"
            note = notes.get(key)
            if isinstance(note, str) and note:
                if not self.review_summary:
                    hint["Grid"] = "Select an image, then choose Inspect pair to see the review."
                hint["A / B"] = f"Review   ·   {note}"
        self.footer.config(text=hint[self.mode])

    def axes(self):
        if self.by_case:
            columns = [self.variant(i) for i in range(self.stride)]
            if self.suggested:
                title, sub = columns[self.suggested]
                columns[self.suggested] = "★ " + title, sub
            rows = [(self.case_names[i], f"Seed {self.cases[i][1]}") for i in self.visible]
            titles = ("Prompt and seed", "Version")
        else:
            columns = [(f"Strength {level:g}", "") for level in self.record["strengths"]]
            rows = [self.checkpoint(row) for row in self.record["rows"]]
            titles = ("Training", "LoRA strength")
        return (columns, rows, titles[1]) if self.swapped else (rows, columns, titles[0])

    def caption(self, widget, title, subtitle, x, y, width):
        dark = widget is self.header

        def line(value, face, dy, color):
            if face.measure(value) > width:
                while value and face.measure(value + "…") > width:
                    value = value[:-1]
                value += "…"
            widget.create_text(x, y + dy, text=value, fill=color, font=face)

        line(title, self.main_font, -10 if subtitle else 0, PAPER if dark else INK)
        if subtitle:
            line(subtitle, self.sub_font, 10, "#c2d8df" if dark else MUTED)

    def change_framing(self, event):
        if self.mode == "Grid":
            self.redraw(focus=True)
        else:
            self.switch(self.mode, keep_view=True)

    def redraw(self, focus=False):
        self.pending = None
        if not self.record or self.mode != "Grid":
            return
        rows, columns, title = self.axes()
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        if w <= 1 or h <= 1:
            return
        self.header.delete("all")
        self.canvas.delete("all")
        framing = self.zoom.get()
        overview = framing == "Fit all"
        # Allow sufficient space for two named training runs at the same step.
        self.gutter = min(
            190 if self.by_case else 152,
            max(92, max(self.main_font.measure(name) + 16 for name, _ in rows)),
        )
        self.gutter = max(self.main_font.measure(title) + 16, self.gutter)
        named = any(r.get("label") for r in self.record["rows"])
        minimum = (158 if named else 111) if self.by_case else 99 if overview else 114
        self.cell = max(minimum, (w - self.gutter) // len(columns))
        self.height = (
            max(64, (h - 1) // len(rows))
            if overview
            else min(h - 1, max(130, round(self.cell * 1.43)))
        )
        if framing in CROPS:
            self.height = min(h - 1, self.cell // 2 + 5 if framing == "Feet + floor" else self.cell)
        self.height = max(64, self.height)
        self.full_w = self.gutter + len(columns) * self.cell
        self.full_h = len(rows) * self.height
        if self.full_w > w:
            self.horiz.grid()
        else:
            self.horiz.grid_remove()
        self.header.configure(scrollregion=(0, 0, self.full_w, 54))
        self.canvas.configure(scrollregion=(0, 0, self.full_w, self.full_h))
        self.caption(self.header, title, "", self.gutter // 2, 27, self.gutter - 8)
        for c, (heading, sub) in enumerate(columns):
            x = self.gutter + c * self.cell
            self.header.create_line(x, 9, x, 45, fill=MUTED)
            self.caption(self.header, heading, sub, x + self.cell // 2, 27, self.cell - 10)
        self.header.xview_moveto(self.canvas.xview()[0])
        key = (self.cell, self.height, framing)
        if getattr(self, "last_size", None) != key:
            self.thumbs = {}
            self.last_size = key
        for r, (caption, detail) in enumerate(rows):
            y = r * self.height
            self.caption(
                self.canvas,
                caption,
                detail,
                self.gutter // 2,
                y + self.height // 2,
                self.gutter - 8,
            )
            for c in range(len(columns)):
                x = self.gutter + c * self.cell
                index = self.grid_index(r, c)
                mark = (
                    "Selected"
                    if index == self.b
                    else "Pinned"
                    if index is not None and index == self.a
                    else ""
                )
                color = INK if mark == "Pinned" else ACCENT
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
                    self.canvas.create_text(cx, cy, text="Waiting…", fill=MUTED)
                    continue
                if index not in self.thumbs:
                    size = self.cell - 10, self.height - 10
                    source = frame_image(self.images[index], framing)
                    tile = ImageOps.contain(source, size, method=Image.Resampling.LANCZOS)
                    self.thumbs[index] = ImageTk.PhotoImage(tile, master=self.canvas)
                self.canvas.create_image(cx, cy, image=self.thumbs[index])
                tag_width = self.sub_font.measure(mark) + 16 if mark else 0
                if mark and self.cell - self.thumbs[index].width() >= 2 * tag_width:
                    self.canvas.create_rectangle(
                        x + 2, y + 2, x + tag_width, y + 24, fill=color, outline=""
                    )
                    self.canvas.create_text(
                        x + tag_width // 2 + 1, y + 13, text=mark, fill=PAPER, font=self.sub_font
                    )
        if focus:
            self.ensure_visible()

    def ensure_visible(self):
        r, c = self.coordinates(self.b)
        if self.swapped:
            r, c = c, r
        x, y = self.gutter + c * self.cell, r * self.height
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        if not self.canvas.canvasy(0) <= y <= self.canvas.canvasy(height) - self.height:
            self.canvas.yview_moveto(y / self.full_h)
        if not self.canvas.canvasx(0) <= x <= self.canvas.canvasx(width) - self.cell:
            self.canvas.xview_moveto((x - self.gutter) / self.full_w)

    def click(self, event, pin=False, inspect=False):
        if not self.record or not hasattr(self, "cell"):
            return
        c = int((self.canvas.canvasx(event.x) - self.gutter) // self.cell)
        r = int(self.canvas.canvasy(event.y) // self.height)
        index = self.grid_index(r, c)
        if index is not None and len(self.images) > 1:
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
            self.ensure_visible()

    def base_as_a(self):
        self.follow = 0 if self.multi else None
        self.a = self.b // self.stride * self.stride
        self.reference_image = None
        self.switch(self.mode, keep_view=True)

    def match_case(self):
        if self.follow is not None:
            self.follow = None
        else:
            self.follow = (self.a or 0) % self.stride
            self.reference_image = None
            self.a = self.b // self.stride * self.stride + self.follow
            if self.a >= len(self.images):
                self.a = self.b // self.stride * self.stride
        self.switch(self.mode, keep_view=True)

    def select(self, index, pin=False):
        if pin:
            self.follow = None
            self.a = index
            self.reference_image = None
        else:
            if self.follow is not None:
                base = index // self.stride * self.stride
                if index % self.stride == self.follow:
                    self.follow = self.b % self.stride
                self.a = base + self.follow if base + self.follow < len(self.images) else base
            self.b = index
        self.switch(self.mode, keep_view=True)

    def switch(self, mode, keep_view=False):
        changed = mode != self.mode
        if changed:
            self.layout(mode)
        self.mode = mode
        for name, item in self.tabs.items():
            item.config(bg=ACCENT if name == mode else "#e3edee", fg=PAPER if name == mode else INK)
        self.update_actions()
        if mode == "Grid":
            self.pair.pack_forget()
            self.viewport.pack(fill="both", expand=True, pady=(8, 0))
            self.redraw(focus=changed)
        else:
            self.viewport.pack_forget()
            self.pair.pack(fill="both", expand=True, pady=(8, 0))
            self.pair.update_idletasks()
            self.pair.focus_set()
            self.pair.mode = mode
            left = self.reference_image if self.a is None else self.images[self.a]
            images = [left, self.images[self.b]]
            if mode != "1:1":
                images = [frame_image(image, self.zoom.get()) for image in images]
            self.pair.show(images, keep_view=keep_view)

    def reference(self):
        path = filedialog.askopenfilename(
            parent=self,
            title="Choose a reference image for the left side",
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
        self.follow = None
        self.switch("A / B")

    def export_selection(self):
        variant = self.b % self.stride
        if self.export_cell and variant:
            index = (variant - 1) // len(self.record["strengths"])
            self.export_cell(self.record["rows"][index])

    def use_selection(self):
        case, variant = divmod(self.b, self.stride)
        r, c = divmod(variant - 1, len(self.record["strengths"]))
        self.use_cell(
            self.record,
            self.record["rows"][r],
            self.record["strengths"][c],
            case * self.stride,
            *self.cases[case],
        )
