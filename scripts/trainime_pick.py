"""Choose source images for a run without changing its files."""

import tkinter as tk
from pathlib import Path
from tkinter import ttk

from PIL import Image, ImageTk

if __package__:
    from .trainime_home import ACCENT, INK, MUTED, PAPER, WASH, button, label, row
else:
    from trainime_home import ACCENT, INK, MUTED, PAPER, WASH, button, label, row


def change_tags(text, remove, add):
    """Match complete comma-delimited tags. Keep the original spelling of other tags."""

    def split(value):
        return [part.strip() for part in value.split(",") if part.strip()]

    def key(tag):
        return tag.casefold().replace("_", " ")

    omit = {key(tag) for tag in split(remove)}
    original = split(text)
    kept = [tag for tag in original if key(tag) not in omit]
    for tag in split(add):
        if key(tag) not in {key(t) for t in kept}:
            kept.append(tag)
    return text if kept == original else ", ".join(kept)


def edit_tags(owner, pairs, excluded, on_change):
    selected = {p: m["text"] for p, m in pairs if p.name not in excluded}
    dialog = tk.Toplevel(owner, bg=PAPER, padx=20, pady=16)
    dialog.title("Trainime   /   Edit tags in bulk")
    dialog.transient(owner)
    label(dialog, f"Edit {len(selected)} included captions", 14, bold=True).pack(anchor="w")
    label(dialog, "Separate tags with commas. Only whole tags match.", color=MUTED).pack(anchor="w")
    remove, add = tk.StringVar(dialog), tk.StringVar(dialog)
    for name, value in (("Remove tags", remove), ("Add tags", add)):
        label(dialog, name, bold=True).pack(anchor="w", pady=(12, 2))
        ttk.Entry(dialog, textvariable=value, width=64).pack(fill="x")
    preview = label(dialog, "", color=MUTED)
    preview.config(wraplength=470, justify="left")
    preview.pack(anchor="w", pady=14)
    actions = row(dialog)
    changes = {}

    def close(apply=False):
        dialog.destroy()
        owner.grab_set()
        if apply:
            on_change(changes)

    def update(*_):
        changes.clear()
        for path, text in selected.items():
            result = change_tags(text, remove.get(), add.get())
            if result != text:
                changes[path] = result
        invalid = "" in changes.values()
        save.config(state="normal" if changes and not invalid else "disabled")
        message = f"{len(changes)} captions would change."
        if invalid:
            message = "A caption would be empty. Keep or add at least one tag."
        elif changes:
            message += "\n\nExample after editing\n" + next(iter(changes.values()))[:350]
        preview.config(text=message)

    save = button(actions, "Apply edits", lambda: close(True), True)
    save.pack(side="right")
    button(actions, "Cancel", close).pack(side="right", padx=6)
    for value in (remove, add):
        value.trace_add("write", update)
    update()
    dialog.protocol("WM_DELETE_WINDOW", close)
    dialog.bind("<Escape>", lambda _: close())
    dialog.grab_set()


def choose_images(owner, pairs, excluded, on_change):
    """Stage toggles locally. Leave independently edited crops alone until a parent changes."""
    omitted = set(excluded)
    originals, crops = [], {}
    for path, meta in pairs:
        source = meta.get("source") or path.name
        if meta.get("crop"):
            crops.setdefault(source, set()).add(path.name)
        else:
            text = f"{source} {meta.get('text', '')}".casefold().replace("_", " ")
            originals.append((path, source, text))

    window = tk.Toplevel(owner, bg=PAPER, padx=16, pady=14)
    window.title("Trainime   /   Choose training images")
    window.transient(owner)
    width = min(1040, window.winfo_screenwidth() - 60)
    height = min(785, window.winfo_screenheight() - 110)
    window.geometry(f"{width}x{height}")
    window.minsize(640, 440)
    header = row(window)
    label(header, "Choose originals", 14, bold=True).pack(side="left")
    count = label(header, "", 11, ACCENT, True)
    count.pack(side="right")
    filters = row(window, 8)
    label(filters, "Filter by filename or caption").pack(side="left", padx=(0, 8))
    search = tk.StringVar(window)
    ttk.Entry(filters, textvariable=search).pack(side="left", fill="x", expand=True)
    footer = row(window, 10)
    footer.pack(side="bottom")
    label(footer, "Changing an original also changes its crops.", 10, MUTED).pack(side="left")
    grid = row(window, 10)
    grid.pack(expand=True, fill="both")
    canvas = tk.Canvas(grid, bg=WASH, highlightthickness=0, cursor="hand2")
    scroll = ttk.Scrollbar(grid, command=lambda *args: move(*args))
    canvas.config(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    canvas.pack(fill="both", expand=True)
    shown, cache, pending = [], {}, []
    pitch, timer = 198, None

    def load_next():
        # Decode a single visible thumbnail between UI events, even for large folders.
        nonlocal timer
        path, x, y = pending.pop()
        try:
            with Image.open(path) as image:
                image.thumbnail((142, 148), Image.Resampling.LANCZOS)
                cache[path] = ImageTk.PhotoImage(image, master=canvas)
            canvas.create_image(x, y, image=cache[path])
        except (OSError, ValueError):
            canvas.create_text(x, y, text="Cannot preview", fill=MUTED)
        timer = canvas.after(1, load_next) if pending else None

    def layout():
        width = canvas.winfo_width()
        columns = max(1, width // 158)
        return columns, width / columns

    def draw(event=None):
        nonlocal timer
        if timer is not None:
            canvas.after_cancel(timer)
            timer = None
        pending.clear()
        canvas.delete("all")
        selected = sum(p.name not in omitted for p, _, _ in originals)
        count.config(text=f"{selected} of {len(originals)} selected   ·   {len(shown)} shown")
        columns, cell = layout()
        height = (len(shown) + columns - 1) // columns * pitch
        canvas.config(scrollregion=(0, 0, canvas.winfo_width(), height))
        if not shown:
            canvas.create_text(canvas.winfo_width() / 2, 70, text="No matching images", fill=MUTED)
            return
        first = max(0, int(canvas.canvasy(0) // pitch)) * columns
        last = (int(canvas.canvasy(canvas.winfo_height()) // pitch) + 1) * columns
        if len(cache) > 120:
            for p in cache.keys() - {item[0] for item in shown[first:last]}:
                del cache[p]
        for index, (path, source, _) in enumerate(shown[first:last], first):
            r, c = divmod(index, columns)
            x, y = c * cell, r * pitch
            mid = x + cell / 2
            kept = path.name not in omitted
            color = ACCENT if kept else "#c7d4d9"
            canvas.create_rectangle(
                x + 5, y + 5, x + cell - 5, y + pitch - 5, fill=PAPER, outline=color, width=2
            )
            canvas.create_rectangle(
                x + 5, y + pitch - 35, x + cell - 5, y + pitch - 5, fill=color, outline=""
            )
            name = Path(source).name
            if len(name) > 18:
                name = name[:8] + "…" + name[-8:]
            canvas.create_text(
                mid,
                y + pitch - 20,
                text=("✓  " if kept else "–  ") + name,
                font=("Segoe UI", 10, "bold"),
                fill=PAPER if kept else INK,
            )
            if path in cache:
                canvas.create_image(mid, y + 84, image=cache[path])
            else:
                pending.append((path, mid, y + 84))
        if pending:
            pending.reverse()
            timer = canvas.after(1, load_next)

    def move(*args):
        canvas.yview(*args)
        draw()

    def change(items, keep):
        for path, source, _ in items:
            if keep != (path.name not in omitted):
                group = {path.name} | crops.get(source, set())
                if keep:
                    omitted.difference_update(group)
                else:
                    omitted.update(group)
        draw()

    def click(event):
        columns, cell = layout()
        index = int(canvas.canvasy(event.y) // pitch) * columns + int(event.x // cell)
        if 0 <= index < len(shown):
            change([shown[index]], shown[index][0].name in omitted)

    def filter_images(*_):
        words = [s.strip() for s in search.get().casefold().replace("_", " ").split(",")]
        shown[:] = [item for item in originals if all(s in item[2] for s in words)]
        move("moveto", 0)

    def close(apply=False):
        if timer is not None:
            canvas.after_cancel(timer)
        window.destroy()
        owner.grab_set()
        if apply:
            on_change(omitted)

    button(filters, "Keep shown", lambda: change(shown, True)).pack(side="left", padx=6)
    button(filters, "Clear shown", lambda: change(shown, False)).pack(side="left")
    button(footer, "Apply selection", lambda: close(True), True).pack(side="right")
    button(footer, "Cancel", close).pack(side="right", padx=6)
    canvas.bind("<Configure>", draw)
    canvas.bind("<Button-1>", click)
    canvas.bind("<MouseWheel>", lambda e: move("scroll", -int(e.delta / 120), "units"))
    search.trace_add("write", filter_images)
    window.protocol("WM_DELETE_WINDOW", close)
    window.bind("<Escape>", lambda _: close())
    window.grab_set()
    filter_images()
    return window
