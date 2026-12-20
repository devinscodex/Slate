"""Flat toolbar button: a Label with hover, pressed and selected states.
Native Tk buttons draw a raised bevel that no theme option removes; this
draws only a fill, so it matches the rest of the chrome.

Three modes, chosen by the arguments:
  command only               plain button
  variable (BooleanVar)      toggle; shows selected while the variable is true
  variable + value           radio; shows selected while variable == value
The caller supplies style(state) -> (bg, fg) for state in
"normal" / "hover" / "selected" / "disabled", so colours always come from
the live theme."""
import tkinter as tk


class FlatButton(tk.Label):
    slate_flat = True

    def __init__(self, master, text, style, command=None, variable=None, value=None,
                 padx=10, pady=5, width=0):
        super().__init__(master, text=text, padx=padx, pady=pady, width=width, cursor="hand2", bd=0)
        self._style = style
        self._command = command
        self._variable = variable
        self._value = value
        self._hover = False
        self._enabled = True
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._on_release)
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

    def _set_hover(self, hover: bool):
        self._hover = hover
        self.refresh()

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

    def _on_release(self, event):
        if not self._enabled:
            return
        if not (0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height()):
            return  # released outside: cancelled click
        if self._variable is not None:
            if self._value is None:
                self._variable.set(not self._variable.get())
            else:
                self._variable.set(self._value)
        if self._command is not None:
            self._command()
        self.refresh()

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
        self.refresh()
