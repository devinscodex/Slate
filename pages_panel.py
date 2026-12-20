"""Page thumbnail strip for the left panel: numbered thumbnails, click to
go to a page, ctrl/shift multi-select, drag to reorder, right-click page
actions. The panel owns display and input only; the app owns the document
(callbacks below), so every document change goes through one code path.

Pure helpers (`drop_index`, `to_move_index`, `range_select`) carry the
geometry/selection rules and are tested without a display."""
import tkinter as tk

import fitz
from PIL import Image, ImageTk

THUMB_W = 140
PAD = 10
LABEL_H = 20
CACHE_LIMIT = 300
DRAG_THRESHOLD = 5


def drop_index(y, tops, heights) -> int:
    """Insertion position (0..n) for a drop at canvas y: before the first
    page whose vertical midpoint is below y."""
    for i, (top, h) in enumerate(zip(tops, heights)):
        if y < top + h / 2:
            return i
    return len(tops)


def to_move_index(selected, drop) -> int:
    """merge_split.move_pages wants the block's start among the pages that
    remain once the block is taken out; a drop at `drop` (before page
    index `drop`) maps to the count of non-moving pages before it."""
    moving = set(selected)
    return sum(1 for i in range(drop) if i not in moving)


def range_select(anchor, clicked) -> list:
    lo, hi = sorted((anchor, clicked))
    return list(range(lo, hi + 1))


class PagesPanel(tk.Frame):
    def __init__(self, master, get_doc, get_palette, on_goto, on_move, on_action, colorize=None):
        super().__init__(master)
        self._get_doc = get_doc
        self._get_palette = get_palette
        self._on_goto = on_goto
        self._on_move = on_move
        self._on_action = on_action
        self._colorize = colorize
        self.canvas = tk.Canvas(self, width=THUMB_W + 2 * PAD + 14, highlightthickness=0, bd=0, takefocus=True)
        self.vscroll = tk.Scrollbar(self, orient=tk.VERTICAL, command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self._on_scroll)
        self.vscroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.tops = []
        self.heights = []
        self.selected = set()
        self.current = 0
        self._anchor = 0
        self._images = {}
        self._press = None
        self._dragging = False
        self._drop_at = None
        self._palette_key = None
        self._last_view = None
        self._bg = None
        self.canvas.bind("<Configure>", lambda e: self.redraw())
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_motion)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Button-3>", self._on_context)
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.canvas.bind("<Button-4>", lambda e: self.canvas.yview_scroll(-3, "units"))
        self.canvas.bind("<Button-5>", lambda e: self.canvas.yview_scroll(3, "units"))
        self.canvas.bind("<Delete>", lambda e: self._act("delete"))
        self.canvas.bind("<Control-a>", self._select_all)

    # ---- layout ----------------------------------------------------
    def reload(self):
        """Recompute geometry for the current document and drop cached
        thumbnails (page indexes may now point at different pages)."""
        doc = self._get_doc()
        self._images.clear()
        self.tops, self.heights = [], []
        y = PAD
        if doc is not None:
            for i in range(doc.page_count):
                r = doc[i].rect
                h = THUMB_W * (r.height / r.width) if r.width else THUMB_W
                self.tops.append(y)
                self.heights.append(h + LABEL_H)
                y += h + LABEL_H + PAD
        self.selected = {p for p in self.selected if p < len(self.tops)}
        self.current = min(self.current, max(0, len(self.tops) - 1))
        self.canvas.configure(scrollregion=(0, 0, THUMB_W + 2 * PAD, max(y, 1)))
        self.redraw()

    def _thumb(self, i):
        img = self._images.get(i)
        if img is None:
            doc = self._get_doc()
            page = doc[i]
            scale = THUMB_W / page.rect.width if page.rect.width else 1
            pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
            raw = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            if self._colorize is not None:
                raw = self._colorize(raw)
            img = ImageTk.PhotoImage(raw)
            if len(self._images) >= CACHE_LIMIT:
                self._images.pop(next(iter(self._images)))
            self._images[i] = img
        return img

    def _visible_range(self):
        if not self.tops:
            return range(0)
        y0 = self.canvas.canvasy(0)
        y1 = y0 + self.canvas.winfo_height()
        first = 0
        while first < len(self.tops) - 1 and self.tops[first] + self.heights[first] < y0:
            first += 1
        last = first
        while last < len(self.tops) - 1 and self.tops[last + 1] < y1:
            last += 1
        return range(first, last + 1)

    def redraw(self):
        pal = self._get_palette()
        if self._bg != pal["canvas_bg"]:
            self._bg = pal["canvas_bg"]
            self.canvas.configure(bg=self._bg)
        self.canvas.delete("all")
        doc = self._get_doc()
        if doc is None or not self.tops:
            return
        x0 = max(PAD, (self.canvas.winfo_width() - THUMB_W) // 2)
        for i in self._visible_range():
            top = self.tops[i]
            img = self._thumb(i)
            self.canvas.create_image(x0, top, anchor=tk.NW, image=img, tags=("thumb",))
            border = pal["select_bg"] if i == self.current else (pal["fg"] if i in self.selected else pal["border"])
            width = 3 if i == self.current else (2 if i in self.selected else 1)
            self.canvas.create_rectangle(
                x0, top, x0 + img.width(), top + img.height(), outline=border, width=width
            )
            if i in self.selected and i != self.current:
                self.canvas.create_rectangle(
                    x0, top, x0 + img.width(), top + img.height(), outline="", fill=pal["select_bg"],
                    stipple="gray25",
                )
            self.canvas.create_text(
                x0 + img.width() / 2, top + img.height() + LABEL_H / 2,
                text=str(i + 1), fill=pal["fg"],
                font=("TkDefaultFont", 9, "bold" if i == self.current else "normal"),
            )
        if self._drop_at is not None:
            y = (self.tops[self._drop_at] - PAD / 2) if self._drop_at < len(self.tops) else (
                self.tops[-1] + self.heights[-1] + PAD / 2
            )
            self.canvas.create_line(x0, y, x0 + THUMB_W, y, fill=pal["select_bg"], width=3)

    def _on_scroll(self, first, last):
        self.vscroll.set(first, last)
        # Tk also calls this after plain option changes; redraw only when
        # the view actually moved, or redraw -> configure -> redraw loops.
        if first != self._last_view:
            self._last_view = first
            self.after_idle(self.redraw)

    def _on_wheel(self, e):
        steps = int(e.delta / 120) if abs(e.delta) >= 120 else (1 if e.delta > 0 else -1)
        self.canvas.yview_scroll(-3 * steps, "units")
        return "break"

    # ---- current page ------------------------------------------------
    def set_current(self, page_num):
        if page_num == self.current or not self.tops:
            return
        self.current = max(0, min(page_num, len(self.tops) - 1))
        self.selected = {self.current}
        self._anchor = self.current
        self._scroll_into_view(self.current)
        self.redraw()

    def _scroll_into_view(self, i):
        total = self.canvas.cget("scrollregion").split()
        if len(total) != 4:
            return
        total_h = float(total[3])
        view_h = self.canvas.winfo_height()
        y0 = self.canvas.canvasy(0)
        top, bottom = self.tops[i], self.tops[i] + self.heights[i]
        if top < y0 or bottom > y0 + view_h:
            self.canvas.yview_moveto(max(0.0, (top - PAD) / total_h))

    # ---- input -------------------------------------------------------
    def _index_at(self, y):
        cy = self.canvas.canvasy(y)
        for i, (top, h) in enumerate(zip(self.tops, self.heights)):
            if top <= cy <= top + h:
                return i
        return None

    def _on_press(self, e):
        self.canvas.focus_set()
        i = self._index_at(e.y)
        self._press = (i, e.x, e.y, bool(e.state & 0x4), bool(e.state & 0x1))
        self._dragging = False
        if i is None:
            return
        ctrl, shift = self._press[3], self._press[4]
        if shift:
            self.selected = set(range_select(self._anchor, i))
        elif ctrl:
            self.selected ^= {i}
            self._anchor = i
        elif i not in self.selected:
            self.selected = {i}
            self._anchor = i
        self.redraw()

    def _on_motion(self, e):
        if not self._press or self._press[0] is None:
            return
        _i, x0, y0, _c, _s = self._press
        if not self._dragging and abs(e.x - x0) + abs(e.y - y0) < DRAG_THRESHOLD:
            return
        self._dragging = True
        h = self.canvas.winfo_height()
        if e.y < 20:
            self.canvas.yview_scroll(-1, "units")
        elif e.y > h - 20:
            self.canvas.yview_scroll(1, "units")
        self._drop_at = drop_index(self.canvas.canvasy(e.y), self.tops, self.heights)
        self.redraw()

    def _on_release(self, e):
        press, dragging, drop = self._press, self._dragging, self._drop_at
        self._press, self._dragging, self._drop_at = None, False, None
        if press is None or press[0] is None:
            return
        i, _x, _y, ctrl, shift = press
        if dragging:
            sel = sorted(self.selected)
            self.redraw()
            if sel and drop is not None:
                self._on_move(sel, to_move_index(sel, drop))
            return
        if ctrl or shift:
            return
        self.selected = {i}
        self._anchor = i
        self.current = i
        self.redraw()
        self._on_goto(i)

    def _select_all(self, _e=None):
        self.selected = set(range(len(self.tops)))
        self.redraw()
        return "break"

    def _act(self, name):
        if self.selected:
            self._on_action(name, sorted(self.selected))

    def _on_context(self, e):
        i = self._index_at(e.y)
        if i is None:
            return
        if i not in self.selected:
            self.selected = {i}
            self._anchor = i
            self.redraw()
        menu = tk.Menu(self, tearoff=0)
        for label, name in (
            ("Rotate 90", "rotate"),
            ("Delete", "delete"),
            ("Extract...", "extract"),
            (None, None),
            ("Insert blank page after", "blank"),
            ("Insert pages from file...", "insert"),
        ):
            if label is None:
                menu.add_separator()
            else:
                menu.add_command(label=label, command=lambda n=name: self._act(n))
        menu.tk_popup(e.x_root, e.y_root)
