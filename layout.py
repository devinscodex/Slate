"""Canvas-space geometry for stacking multiple rendered pages in
continuous-scroll mode. Pure math only -- no Tk, no fitz.Page objects
held onto past construction. Kept separate from Viewer (viewer.py):
Viewer's page_num/render_page()/next_page() contract is what
single-page mode needs; multi-page canvas layout is a different
concern (Tk-canvas geometry, not document state).

Built fresh whenever page count or zoom changes; scrolling only moves
the canvas viewport over this already-computed geometry.

`cols`: row-major grid, cols=1 collapses to the same vertical-list
geometry as a single column. Every column shares one fixed width (the
widest page in the whole document) rather than a per-column width."""
import fitz


class PageLayout:
    def __init__(self, doc: fitz.Document, zoom: float, gap: int = 2, cols: int = 1,
                 center_offset_x: float = 0.0, crop_rect: "fitz.Rect | None" = None,
                 cover_alone: bool = False, rtl: bool = False):
        """center_offset_x: a single horizontal shift applied to every
        rect, computed by the caller as
        max(0, (viewport_width - content_width) / 2). Applied here once
        so rect_of()'s coordinates, click hit-testing (page_at), and
        highlight placement, and text-selection overlays all get
        centered positions automatically. Zero when content is already
        >= viewport width (left-pinned behavior for real horizontal
        scrolling).

        crop_rect: ONE shared crop rectangle (page-space, pre-zoom),
        from viewer.detect_content_bbox(), applied uniformly to every
        page rather than a per-page-varying crop -- keeps col_w/
        row_heights as the "widest page in the doc" math. The caller is
        responsible for rendering each page's pixmap clipped to this
        same rect (get_pixmap(clip=crop_rect)) so the drawn image size
        matches what this class computes -- this class only does the
        geometry."""
        self.zoom = zoom
        self.gap = gap
        self.cols = cols
        self.center_offset_x = center_offset_x  # public: staleness checks compare against this directly
        self.crop_rect = crop_rect  # public: staleness checks compare against this directly
        self._rects = []  # [(page_num, x0, y0, x1, y1), ...] canvas px
        if crop_rect is not None:
            page_dims = [(crop_rect.width * zoom, crop_rect.height * zoom) for _ in range(doc.page_count)]
        else:
            page_dims = [(doc[i].rect.width * zoom, doc[i].rect.height * zoom) for i in range(doc.page_count)]
        col_w = max((w for w, _h in page_dims), default=0.0)
        self.cover_alone = cover_alone and cols > 1
        self.rtl = rtl
        # (row, col) per page. cover_alone puts page 1 by itself in the
        # last column of the first row, as a book's cover sits on the right;
        # the other pages then fill rows of `cols`. rtl mirrors the columns.
        slots = []
        for i in range(len(page_dims)):
            if self.cover_alone:
                row, col = (0, cols - 1) if i == 0 else divmod(i - 1, cols)
                if i:
                    row += 1
            else:
                row, col = divmod(i, cols)
            if rtl:
                col = cols - 1 - col
            slots.append((row, col))
        self._slots = slots
        n_rows = (max(r for r, _c in slots) + 1) if slots else 0
        row_heights = [0.0] * n_rows
        for (row, _col), (_w, h) in zip(slots, page_dims):
            row_heights[row] = max(row_heights[row], h)
        row_tops = []
        y = 0.0
        for h in row_heights:
            row_tops.append(y)
            y += h + gap
        for i, (w, h) in enumerate(page_dims):
            row, col = slots[i]
            x0 = center_offset_x + col * (col_w + gap)
            row_y = row_tops[row]
            self._rects.append((i, x0, row_y, x0 + w, row_y + h))
        self._total_h = sum(row_heights) + max(0, len(row_heights) - 1) * gap
        # content_width: the real, UN-shifted document width -- callers
        # (slate.py) need this to compute next render's center_offset_x
        # without it compounding the previous pass's own offset.
        self.content_width = cols * col_w + max(0, cols - 1) * gap
        self._total_w = center_offset_x + self.content_width

    def row_pages_of(self, page_num: int) -> list:
        """Every page in the same row as page_num, in page order."""
        row = self._slots[page_num][0]
        return [i for i, (r, _c) in enumerate(self._slots) if r == row]

    def rect_of(self, page_num: int) -> tuple:
        """(x0, y0, x1, y1) canvas-space bounds of one page."""
        return self._rects[page_num][1:]

    def all_rects(self) -> list:
        return list(self._rects)

    def page_at(self, cx: float, cy: float):
        """Which page's rect contains this canvas point -- None if the
        point falls in the inter-page gap/margin (a real, non-error
        case: a click there isn't a click on any page)."""
        for page_num, x0, y0, x1, y1 in self._rects:
            if x0 <= cx <= x1 and y0 <= cy <= y1:
                return page_num
        return None

    def topmost_visible(self, top_y: float) -> int:
        """The page whose top edge is at or above top_y and is the
        LAST such page -- i.e. the page currently at the viewport's
        top edge, for syncing viewer.page_num from scroll position."""
        best = 0
        for page_num, _x0, y0, _x1, _y1 in self._rects:
            if y0 <= top_y:
                best = page_num
            else:
                break
        return best

    def pages_in_range(self, top_y: float, bottom_y: float) -> list:
        """Every page whose rect vertically overlaps [top_y, bottom_y]
        -- the real basis for windowed rendering: callers pass the
        viewport's own bounds expanded by one screenful of slack, so
        "how many pages" falls naturally out of zoom/viewport size
        instead of a tuned page-count constant."""
        return [
            page_num for page_num, _x0, y0, _x1, y1 in self._rects
            if y1 >= top_y and y0 <= bottom_y
        ]

    @property
    def total_size(self) -> tuple:
        return self._total_w, self._total_h
