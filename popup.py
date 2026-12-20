"""App-drawn popup menus and panels, themed like the rest of the window
(the native Windows menu ignores theme colours). Built on a borderless
Toplevel that takes a local grab so a click anywhere else closes it.

`menu_rows(tk_menu)` reads an ordinary tk.Menu, so every existing menu
definition feeds the popup: commands, check and radio items, separators and
cascades. Rows that cannot act now (state disabled) are left out rather than
greyed."""
import tkinter as tk


def menu_rows(menu):
    """[(kind, label, accel, checked, cascade_menu, index)] for the entries
    of `menu` that can act now. kind: command, check, radio, cascade, sep."""
    rows = []
    try:
        last = menu.index("end")
    except tk.TclError:
        return rows
    if last is None:
        return rows
    for i in range(last + 1):
        kind = menu.type(i)
        if kind in ("tearoff",):
            continue
        if kind == "separator":
            if rows and rows[-1][0] != "sep":
                rows.append(("sep", "", "", False, None, i))
            continue
        try:
            if menu.entrycget(i, "state") == "disabled":
                continue
        except tk.TclError:
            pass
        label = menu.entrycget(i, "label")
        accel = menu.entrycget(i, "accelerator") if kind != "cascade" else ""
        if kind == "cascade":
            sub = menu.nametowidget(menu.entrycget(i, "menu"))
            rows.append(("cascade", label, "", False, sub, i))
        elif kind == "checkbutton":
            var = menu.entrycget(i, "variable")
            on = str(menu.getvar(var)) == str(menu.entrycget(i, "onvalue"))
            rows.append(("check", label, accel, on, None, i))
        elif kind == "radiobutton":
            var = menu.entrycget(i, "variable")
            on = str(menu.getvar(var)) == str(menu.entrycget(i, "value"))
            rows.append(("radio", label, accel, on, None, i))
        else:
            rows.append(("command", label, accel, False, None, i))
    while rows and rows[-1][0] == "sep":
        rows.pop()
    return rows


def leaf_commands(menu, path=()):
    """Every actionable leaf of `menu` and its submenus as
    (path_label, accelerator, menu, index), for the command palette and the
    shortcuts list. Cascades whose postcommand fills them are refreshed."""
    out = []
    for kind, label, accel, _on, sub, i in menu_rows(menu):
        if kind == "sep":
            continue
        if kind == "cascade":
            _run_postcommand(sub)
            out.extend(leaf_commands(sub, path + (label,)))
        else:
            out.append((" > ".join(path + (label,)), accel, menu, i))
    return out


def _run_postcommand(menu):
    cmd = menu.cget("postcommand")
    if cmd:
        try:
            menu.tk.call(cmd)
        except tk.TclError:
            pass


class Popup(tk.Toplevel):
    """Borderless themed window. `colors` is a callable returning a dict
    with bg, fg, hover, border, muted, accent."""
    chain = []  # open popups, outermost first

    def __init__(self, root, colors, x, y, parent=None):
        # A submenu is a child of its parent popup, so the parent's grab covers
        # it. With a separate toplevel the grab stayed on the submenu and the
        # rows of the parent stopped hovering once any submenu had opened.
        self.app = parent.app if parent is not None else root
        super().__init__(parent if parent is not None else root)
        self.withdraw()
        self.overrideredirect(True)
        self._colors = colors
        self._x, self._y = x, y
        self.parent_popup = parent
        self.child = None
        c = colors()
        self.configure(bg=c["border"])
        self.body = tk.Frame(self, bg=c["bg"])
        self.body.pack(padx=1, pady=1)
        self.bind("<Escape>", lambda e: Popup.close_all())

    def show(self):
        self.update_idletasks()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        x = max(0, min(self._x, sw - w - 4))
        y = max(0, min(self._y, sh - h - 4))
        self.geometry(f"+{x}+{y}")
        self.deiconify()
        self.lift()
        Popup.chain.append(self)
        self.bind("<ButtonPress-1>", self._on_press, add="+")
        if self.parent_popup is not None:
            return  # the root popup holds the grab for the whole chain
        try:
            self.focus_force()
            self.grab_set()
        except tk.TclError:
            pass  # not viewable yet (headless): clicks away just won't auto-close

    def _inside(self, x_root, y_root):
        for p in Popup.chain:
            try:
                if (p.winfo_rootx() <= x_root < p.winfo_rootx() + p.winfo_width()
                        and p.winfo_rooty() <= y_root < p.winfo_rooty() + p.winfo_height()):
                    return True
            except tk.TclError:
                continue
        return False

    def _on_press(self, event):
        if not self._inside(event.x_root, event.y_root):
            Popup.close_all()

    def close_child(self):
        if self.child is not None:
            self.child.close()
            self.child = None

    def close(self):
        self.close_child()
        if self in Popup.chain:
            Popup.chain.remove(self)
        try:
            self.grab_release()
        except tk.TclError:
            pass
        try:
            self.destroy()
        except tk.TclError:
            pass
        if Popup.chain and Popup.chain[-1].parent_popup is None:
            try:
                Popup.chain[-1].grab_set()
            except tk.TclError:
                pass

    @staticmethod
    def close_all():
        for p in list(Popup.chain):
            if p.parent_popup is None:
                p.close()
        Popup.chain.clear()


class MenuPopup(Popup):
    def __init__(self, root, colors, menu, x, y, run, parent=None):
        super().__init__(root, colors, x, y, parent)
        self._menu = menu
        self._run = run  # run(menu, index): invoke an entry after closing
        c = colors()
        _run_postcommand(menu)
        self._rows = menu_rows(menu)
        self._widgets = []
        for kind, label, accel, checked, sub, index in self._rows:
            if kind == "sep":
                tk.Frame(self.body, bg=c["border"], height=1).pack(fill=tk.X, pady=3, padx=6)
                continue
            row = tk.Frame(self.body, bg=c["bg"], cursor="hand2")
            row.pack(fill=tk.X, padx=3, pady=1)
            mark = tk.Label(row, text="\u2713" if checked else "", width=2, bg=c["bg"], fg=c["accent"], anchor="w")
            mark.pack(side=tk.LEFT, padx=(6, 0))
            name = tk.Label(row, text=label, bg=c["bg"], fg=c["fg"], anchor="w")
            name.pack(side=tk.LEFT, padx=(2, 18), pady=5)
            tail = tk.Label(row, text="\u203a" if kind == "cascade" else accel, bg=c["bg"], fg=c["muted"], anchor="e")
            tail.pack(side=tk.RIGHT, padx=(0, 10))
            parts = (row, mark, name, tail)
            for w in parts:
                w.bind("<Enter>", lambda e, p=parts, k=kind, s=sub, r=row: self._hover(p, k, s, r))
                w.bind("<ButtonRelease-1>", lambda e, k=kind, s=sub, i=index, r=row: self._click(k, s, i, r))
            self._widgets.append(parts)

    def _paint(self, parts, bg):
        for w in parts:
            w.configure(bg=bg)

    def _hover(self, parts, kind, sub, row):
        c = self._colors()
        for p in self._widgets:
            self._paint(p, c["bg"])
        self._paint(parts, c["hover"])
        if kind == "cascade":
            self._open_sub(sub, row)
        else:
            self.close_child()

    def _open_sub(self, sub, row):
        if self.child is not None and getattr(self.child, "_menu", None) is sub:
            return
        self.close_child()
        x = self.winfo_rootx() + self.winfo_width() - 2
        y = row.winfo_rooty() - 4
        self.child = MenuPopup(self.app, self._colors, sub, x, y, self._run, parent=self)
        self.child.show()

    def _click(self, kind, sub, index, row):
        if kind == "cascade":
            self._open_sub(sub, row)
            return
        menu = self._menu
        Popup.close_all()
        self.app.after(15, lambda: self._run(menu, index))


class PanelPopup(Popup):
    """Popup that holds arbitrary widgets (the pages-per-row panel); the
    caller fills `self.body` before show()."""
