"""Flat toolbar button: a Label with hover, pressed and selected states.
Native Tk buttons draw a raised bevel that no theme option removes; this
draws only a fill, so it matches the rest of the chrome.

Three modes, chosen by the arguments:
  command only               plain button
  variable (BooleanVar)      toggle; shows selected while the variable is true
  variable + value           radio; shows selected while variable == value
The caller supplies style(state) -> (bg, fg) for state in
"normal" / "hover" / "selected" / "disabled", so colours always come from
the live theme. `icon` (a name from icons.py) draws a vector icon in the
text colour; `tooltip` is shown after the pointer rests on the button."""
import tkinter as tk

import icons


class FlatButton(tk.Label):
    slate_flat = True

    def __init__(self, master, text, style, command=None, variable=None, value=None,
                 padx=10, pady=5, width=0, icon=None, icon_size=16, tooltip=None):
        super().__init__(master, text=text, padx=padx, pady=pady, width=width, cursor="hand2", bd=0)
        self._style = style
        self._command = command
        self._variable = variable
        self._value = value
        self._icon = icon
        self._icon_size = icon_size
        self._tooltip = tooltip
        self._tip = None
        self._tip_after = None
        self._hover = False
        self._enabled = True
        if icon:
            self.configure(compound=tk.LEFT if text else tk.CENTER)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", lambda e: self._hide_tip())
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Destroy>", lambda e: self._hide_tip())
        if variable is not None:
            self._trace = variable.trace_add("write", lambda *a: self._safe_refresh())
        self.refresh()

    def is_selected(self) -> bool:
        if self._variable is None:
            return False
        if self._value is None:
            return bool(self._variable.get())
        return self._variable.get() == self._value

    def set_enabled(self, enabled: bool):
        self._enabled = enabled
        self.config(cursor="hand2" if enabled else "arrow")
        self.refresh()

    def _on_enter(self, _e):
        self._hover = True
        self.refresh()
        if self._tooltip and self._tip_after is None:
            self._tip_after = self.after(500, self._show_tip)

    def _on_leave(self, _e):
        self._hover = False
        self._hide_tip()
        self.refresh()

    def _show_tip(self):
        self._tip_after = None
        if self._tip is not None or not self.winfo_exists():
            return
        bg, fg = self._style("hover")
        tip = tk.Toplevel(self)
        tip.overrideredirect(True)
        tk.Label(tip, text=self._tooltip, bg=bg, fg=fg, padx=6, pady=3, bd=1, relief=tk.SOLID).pack()
        tip.geometry(f"+{self.winfo_rootx()}+{self.winfo_rooty() + self.winfo_height() + 4}")
        self._tip = tip

    def _hide_tip(self):
        if self._tip_after is not None:
            try:
                self.after_cancel(self._tip_after)
            except tk.TclError:
                pass
            self._tip_after = None
        if self._tip is not None:
            try:
                self._tip.destroy()
            except tk.TclError:
                pass
            self._tip = None

    def _safe_refresh(self):
        try:
            self.refresh()
        except tk.TclError:
            pass  # widget already destroyed

    def refresh(self):
        if not self._enabled:
            state = "disabled"
        elif self.is_selected():
            state = "selected"
        elif self._hover:
            state = "hover"
        else:
            state = "normal"
        bg, fg = self._style(state)
        self.configure(bg=bg, fg=fg)
        if self._icon:
            self.configure(image=icons.photo(self, self._icon, self._icon_size, fg))

    def _on_release(self, event):
        if not self._enabled:
            return
        if not (0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height()):
            return  # released outside: cancelled click
        self.invoke()

    def invoke(self):
        """Same effect as a click (tests and keyboard paths use this)."""
        if not self._enabled:
            return
        if self._variable is not None:
            if self._value is None:
                self._variable.set(not self._variable.get())
            else:
                self._variable.set(self._value)
        if self._command is not None:
            self._command()
        self._safe_refresh()
