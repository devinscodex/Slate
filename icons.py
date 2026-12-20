"""Small vector icons for toolbar buttons, drawn with PIL at 4x and scaled
down so edges are smooth, in whatever colour the theme asks for. No font or
image files: the same icon renders the same on every machine."""
from PIL import Image, ImageDraw, ImageTk

_SCALE = 4
_cache = {}


def _canvas(size):
    n = size * _SCALE
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img), n


def _draw(name, d, n, color, w):
    u = n / 16.0  # drawing grid is 16x16
    box = lambda x0, y0, x1, y1: (x0 * u, y0 * u, x1 * u, y1 * u)
    if name == "sidebar":
        d.rounded_rectangle(box(1.5, 2.5, 14.5, 13.5), radius=2 * u, outline=color, width=w)
        d.line((6 * u, 2.5 * u, 6 * u, 13.5 * u), fill=color, width=w)
    elif name == "grid":
        for x in (2, 9):
            for y in (2, 9):
                d.rounded_rectangle(box(x, y, x + 5, y + 5), radius=1 * u, outline=color, width=w)
    elif name == "minus":
        d.line((3.5 * u, 8 * u, 12.5 * u, 8 * u), fill=color, width=w)
    elif name == "plus":
        d.line((3.5 * u, 8 * u, 12.5 * u, 8 * u), fill=color, width=w)
        d.line((8 * u, 3.5 * u, 8 * u, 12.5 * u), fill=color, width=w)
    elif name == "search":
        d.ellipse(box(2, 2, 10, 10), outline=color, width=w)
        d.line((9 * u, 9 * u, 14 * u, 14 * u), fill=color, width=w)
    elif name == "notes":
        d.rounded_rectangle(box(1.5, 2.5, 14.5, 11.5), radius=2 * u, outline=color, width=w)
        d.line((5 * u, 11.5 * u, 5 * u, 14.5 * u), fill=color, width=w)
        d.line((5 * u, 14.5 * u, 8.5 * u, 11.5 * u), fill=color, width=w)
    elif name == "menu":
        for y in (4, 8, 12):
            d.line((2.5 * u, y * u, 13.5 * u, y * u), fill=color, width=w)
    elif name == "read":
        d.rounded_rectangle(box(3, 1.5, 13, 14.5), radius=1.5 * u, outline=color, width=w)
        d.line((5.5 * u, 5.5 * u, 10.5 * u, 5.5 * u), fill=color, width=w)
        d.line((5.5 * u, 8.5 * u, 10.5 * u, 8.5 * u), fill=color, width=w)
        d.line((5.5 * u, 11.5 * u, 8.5 * u, 11.5 * u), fill=color, width=w)
    elif name == "check":
        d.line((3 * u, 8.5 * u, 6.5 * u, 12 * u), fill=color, width=w)
        d.line((6.5 * u, 12 * u, 13 * u, 4 * u), fill=color, width=w)
    elif name == "chevron":
        d.line((6 * u, 3 * u, 11 * u, 8 * u), fill=color, width=w)
        d.line((11 * u, 8 * u, 6 * u, 13 * u), fill=color, width=w)
    else:
        raise KeyError(name)


def make(name: str, size: int, color: str) -> Image.Image:
    """The icon as an RGBA image `size` px square, drawn in `color` (#rrggbb)."""
    img, d, n = _canvas(size)
    _draw(name, d, n, color, max(2, int(round(1.4 * _SCALE))))
    return img.resize((size, size), Image.LANCZOS)


def photo(master, name: str, size: int, color: str) -> ImageTk.PhotoImage:
    """PhotoImage cached per Tk interpreter (a new root cannot use another
    root's images), name, size and color; the cache also keeps the reference
    Tk needs to keep the image alive."""
    key = (id(master.tk), name, size, color)
    if key not in _cache:
        _cache[key] = ImageTk.PhotoImage(make(name, size, color), master=master)
    return _cache[key]
