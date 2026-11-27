#!/usr/bin/env python3
import datetime
import json
import os
import re
import subprocess
import tempfile
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk

CONFIG_DIR = os.path.expanduser("~/.config/minioffice")
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")

COLS = 16
ROWS = 30

PYTHON_SNIPPETS = {
    "pr": ("print()", "print($cursor$)"),
    "im": ("import ", "import $cursor$"),
    "fr": ("from ... import ...", "from $cursor$ import "),
    "def": ("def function_name():", "def $cursor$():\n    pass\n"),
    "cl": ("class ClassName:", "class $cursor$:\n    def __init__(self):\n        pass\n"),
    "if": ("if condition:", "if $cursor$:\n    pass\n"),
    "elif": ("elif condition:", "elif $cursor$:\n    pass\n"),
    "el": ("else:", "else:\n    pass\n"),
    "for": ("for item in items:", "for $cursor$ in items:\n    pass\n"),
    "wh": ("while condition:", "while $cursor$:\n    pass\n"),
    "ret": ("return ", "return $cursor$"),
    "try": ("try / except", "try:\n    $cursor$\nexcept Exception as e:\n    print(e)\n"),
    "main": ("if __name__ == '__main__':", "if __name__ == '__main__':\n    $cursor$\n"),
}

JS_SNIPPETS = {
    "pr": ("console.log()", "console.log($cursor$);"),
    "clg": ("console.log()", "console.log($cursor$);"),
    "im": ("import ... from '...'", "import $cursor$ from '';"),
    "fn": ("function name() {}", "function $cursor$() {\n  \n}\n"),
    "afn": ("const fn = () => {}", "const $cursor$ = () => {\n  \n};\n"),
    "const": ("const x = ", "const $cursor$ = ;"),
    "let": ("let x = ", "let $cursor$ = ;"),
    "if": ("if (cond) {}", "if ($cursor$) {\n  \n}\n"),
    "for": ("for (let i = 0; i < n; i++)", "for (let i = 0; i < $cursor$; i++) {\n  \n}\n"),
    "ret": ("return ", "return $cursor$;"),
    "try": ("try / catch", "try {\n  $cursor$\n} catch (err) {\n  console.error(err);\n}\n"),
    "cls": ("class Name {}", "class $cursor$ {\n  constructor() {}\n}\n"),
}


class MiniOfficeLinuxSuite:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("MiniOffice Suite - Linux Edition")
        self.root.geometry("1120x720")

        self.settings = self.load_settings()
        self.current_file = None
        self.workspace_mode = self.settings.get("workspace_mode", "calc")  # "calc" or "code"
        self.lang = self.settings.get("lang", "Python")
        self.font_family = self.settings.get("font_family", "Noto Sans")
        self.font_size = self.settings.get("font_size", 11)
        self.indent_spaces = self.settings.get("indent_spaces", 4)
        self.dark_theme = self.settings.get("dark_theme", False)
        self.auto_complete_enabled = self.settings.get("auto_complete_enabled", True)

        self.sheets = {"Sheet1": {}}
        self.sheet_order = ["Sheet1"]
        self.active_sheet = "Sheet1"
        self.selected_cell = (0, 0)
        self.cell_entries = {}
        self.autocomplete_items = []

        self.style = ttk.Style(self.root)
        try:
            self.style.theme_use("clam")
        except Exception:
            pass

        self.build_menubar()
        self.build_toolbars()
        self.build_formula_bar()
        self.build_main_workspace()
        self.build_sheet_bar()
        self.build_status_bar()

        self.apply_theme()
        self.refresh_grid()
        self.refresh_code_outline()
        self.update_status()

    def load_settings(self):
        default = {
            "workspace_mode": "calc",
            "lang": "Python",
            "font_family": "Noto Sans",
            "font_size": 11,
            "indent_spaces": 4,
            "dark_theme": False,
            "auto_complete_enabled": True,
        }
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    default.update(json.load(f))
        except Exception:
            pass
        return default

    def save_settings(self):
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=2)
        except Exception as e:
            messagebox.showwarning("Warning", f"Failed to save settings: {e}")

    # =====================================================
    #  Spreadsheet Helpers & Formula Engine
    # =====================================================

    @staticmethod
    def col_label(col_idx: int) -> str:
        name = ""
        c = col_idx + 1
        while c > 0:
            c, rem = divmod(c - 1, 26)
            name = chr(65 + rem) + name
        return name

    def cell_ref(self, r: int, c: int) -> str:
        return f"{self.col_label(c)}{r + 1}"

    def get_cell_meta(self, r: int, c: int) -> dict:
        sheet_data = self.sheets[self.active_sheet]
        key = (r, c)
        if key not in sheet_data:
            sheet_data[key] = {
                "value": "",
                "bold": False,
                "italic": False,
                "underline": False,
                "fg": None,
                "bg": None,
                "align": "w",
                "num_fmt": "general",
            }
        return sheet_data[key]

    def eval_cell_display(self, r: int, c: int, visited=None) -> str:
        if visited is None:
            visited = set()
        if (r, c) in visited:
            return "#CIRCULAR!"
        visited.add((r, c))

        meta = self.get_cell_meta(r, c)
        raw = str(meta.get("value", ""))
        num_fmt = meta.get("num_fmt", "general")

        val_str = raw
        if raw.startswith("="):
            expr = raw[1:].strip()
            try:
                if expr.upper().startswith("SUM(") and expr.endswith(")"):
                    total = self._eval_range_sum(expr[4:-1].strip(), visited)
                    val_str = f"{total:g}"
                elif expr.upper().startswith("AVG(") and expr.endswith(")"):
                    vals = self._eval_range_values(expr[4:-1].strip(), visited)
                    avg = sum(vals) / len(vals) if vals else 0.0
                    val_str = f"{avg:g}"
                else:
                    res = eval(expr, {"__builtins__": {}})
                    val_str = f"{res:g}" if isinstance(res, float) else str(res)
            except Exception:
                val_str = "#ERR"

        try:
            num = float(val_str)
            if num_fmt == "currency":
                return f"${num:,.2f}"
            if num_fmt == "percent":
                return f"{num * 100:.1f}%" if abs(num) <= 1 else f"{num:.1f}%"
            if num_fmt == "dec_add":
                return f"{num:.2f}"
            if num_fmt == "dec_del":
                return f"{round(num)}"
        except ValueError:
            pass

        return val_str

    def _parse_cell_coord(self, ref: str):
        ref = ref.strip().upper()
        letters = "".join(ch for ch in ref if ch.isalpha())
        digits = "".join(ch for ch in ref if ch.isdigit())
        if not letters or not digits:
            return None
        col = 0
        for ch in letters:
            col = col * 26 + (ord(ch) - 64)
        return int(digits) - 1, col - 1

    def _eval_range_values(self, range_expr: str, visited: set):
        nums = []
        current_cell = list(visited)[-1] if visited else None
        for part in range_expr.split(","):
            part = part.strip()
            if ":" in part:
                a, b = part.split(":", 1)
                c1 = self._parse_cell_coord(a)
                c2 = self._parse_cell_coord(b)
                if c1 and c2:
                    r_min, r_max = min(c1[0], c2[0]), max(c1[0], c2[0])
                    c_min, c_max = min(c1[1], c2[1]), max(c1[1], c2[1])
                    for rr in range(r_min, r_max + 1):
                        for cc in range(c_min, c_max + 1):
                            if (rr, cc) != current_cell:
                                try:
                                    nums.append(float(self.eval_cell_display(rr, cc, set(visited))))
                                except ValueError:
                                    pass
            else:
                coord = self._parse_cell_coord(part)
                if coord and coord != current_cell:
                    try:
                        nums.append(float(self.eval_cell_display(coord[0], coord[1], set(visited))))
                    except ValueError:
                        pass
                else:
                    try:
                        nums.append(float(part))
                    except ValueError:
                        pass
        return nums

    def _eval_range_sum(self, range_expr: str, visited: set) -> float:
        return sum(self._eval_range_values(range_expr, visited))

    # =====================================================
    #  Menu Bar & Modern ttk Toolbars
    # =====================================================

    def build_menubar(self):
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="New", command=self.new_file)
        file_menu.add_command(label="Open...", command=self.open_file)
        file_menu.add_command(label="Save", command=self.save_file)
        file_menu.add_command(label="Save As...", command=self.save_file_as)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.quit)
        menubar.add_cascade(label="File", menu=file_menu)

        edit_menu = tk.Menu(menubar, tearoff=0)
        edit_menu.add_command(label="Find & Replace...", command=self.find_replace)
        edit_menu.add_command(label="Clear Cell", command=self.clear_cell)
        edit_menu.add_command(label="Insert Date/Time", command=self.insert_datetime)
        menubar.add_cascade(label="Edit", menu=edit_menu)

        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label="Toggle Calc / Code Mode", command=self.toggle_workspace_mode)
        view_menu.add_command(label="Toggle Dark Theme", command=self.toggle_theme)
        view_menu.add_command(label="Zoom In (+1)", command=lambda: self.change_font(1))
        view_menu.add_command(label="Zoom Out (-1)", command=lambda: self.change_font(-1))
        menubar.add_cascade(label="View", menu=view_menu)

        format_menu = tk.Menu(menubar, tearoff=0)
        format_menu.add_command(label="Bold", command=self.toggle_bold)
        format_menu.add_command(label="Italic", command=self.toggle_italic)
        format_menu.add_command(label="Underline", command=self.toggle_underline)
        format_menu.add_separator()
        format_menu.add_command(label="Align Left", command=lambda: self.set_align("w"))
        format_menu.add_command(label="Align Center", command=lambda: self.set_align("center"))
        format_menu.add_command(label="Align Right", command=lambda: self.set_align("e"))
        format_menu.add_separator()
        format_menu.add_command(label="Currency ($)", command=lambda: self.set_num_fmt("currency"))
        format_menu.add_command(label="Percent (%)", command=lambda: self.set_num_fmt("percent"))
        format_menu.add_command(label="Add Decimal (.00)", command=lambda: self.set_num_fmt("dec_add"))
        format_menu.add_command(label="Delete Decimal", command=lambda: self.set_num_fmt("dec_del"))
        menubar.add_cascade(label="Format", menu=format_menu)

        code_menu = tk.Menu(menubar, tearoff=0)
        code_menu.add_command(label="Switch to Code IDE", command=lambda: self.set_workspace_mode("code"))
        code_menu.add_command(label="Switch to Calc Sheet", command=lambda: self.set_workspace_mode("calc"))
        code_menu.add_command(label="Language: Python", command=lambda: self.set_lang("Python"))
        code_menu.add_command(label="Language: JavaScript", command=lambda: self.set_lang("JavaScript"))
        code_menu.add_command(label="Run Code in Terminal", command=self.run_code_in_terminal)
        code_menu.add_command(label="Insert Code Template", command=self.insert_code_template)
        menubar.add_cascade(label="Code (PY/JS)", menu=code_menu)

        tools_menu = tk.Menu(menubar, tearoff=0)
        tools_menu.add_command(label="Settings...", command=self.open_settings_dialog)
        tools_menu.add_command(label="Statistics", command=self.show_stats)
        menubar.add_cascade(label="Tools", menu=tools_menu)

        self.root.config(menu=menubar)

    def build_toolbars(self):
        self.toolbar_top = ttk.Frame(self.root, padding=(6, 4))
        self.toolbar_top.pack(fill=tk.X)

        top_buttons = [
            ("New", self.new_file),
            ("Open", self.open_file),
            ("Save", self.save_file),
            ("sep", None),
            ("Find", self.find_replace),
            ("Clear", self.clear_cell),
            ("sep", None),
            ("Calc / Code", self.toggle_workspace_mode),
            ("PY / JS", self.cycle_lang),
            ("Run", self.run_code_in_terminal),
            ("Snippet", self.insert_code_template),
            ("sep", None),
            ("Theme", self.toggle_theme),
            ("Settings", self.open_settings_dialog),
        ]
        for label, cmd in top_buttons:
            if label == "sep":
                ttk.Separator(self.toolbar_top, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=5)
            else:
                ttk.Button(self.toolbar_top, text=label, command=cmd).pack(side=tk.LEFT, padx=2)

        self.toolbar_fmt = ttk.Frame(self.root, padding=(6, 3))
        self.toolbar_fmt.pack(fill=tk.X)

        self.font_var = tk.StringVar(value=self.font_family)
        font_combo = ttk.Combobox(
            self.toolbar_fmt,
            textvariable=self.font_var,
            values=["Noto Sans", "DejaVu Sans", "Liberation Sans", "DejaVu Sans Mono"],
            width=15,
            state="readonly",
        )
        font_combo.pack(side=tk.LEFT, padx=2)
        font_combo.bind("<<ComboboxSelected>>", lambda _e: self._on_font_family_change(self.font_var.get()))

        self.size_var = tk.StringVar(value=str(self.font_size))
        size_combo = ttk.Combobox(
            self.toolbar_fmt,
            textvariable=self.size_var,
            values=["9", "10", "11", "12", "14", "16", "18", "20"],
            width=5,
            state="readonly",
        )
        size_combo.pack(side=tk.LEFT, padx=2)
        size_combo.bind("<<ComboboxSelected>>", lambda _e: self._on_font_size_change(self.size_var.get()))

        ttk.Separator(self.toolbar_fmt, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=5)

        fmt_buttons = [
            ("B", self.toggle_bold),
            ("I", self.toggle_italic),
            ("U", self.toggle_underline),
            ("sep", None),
            ("FG", self.pick_fg_color),
            ("BG", self.pick_bg_color),
            ("sep", None),
            ("Left", lambda: self.set_align("w")),
            ("Center", lambda: self.set_align("center")),
            ("Right", lambda: self.set_align("e")),
            ("sep", None),
            ("$", lambda: self.set_num_fmt("currency")),
            ("%", lambda: self.set_num_fmt("percent")),
            (".00", lambda: self.set_num_fmt("dec_add")),
            (".0", lambda: self.set_num_fmt("dec_del")),
            ("sep", None),
            ("A-Z", lambda: self.sort_selected_col(False)),
            ("Z-A", lambda: self.sort_selected_col(True)),
            ("Reset", self.reset_cell_style),
        ]
        for label, cmd in fmt_buttons:
            if label == "sep":
                ttk.Separator(self.toolbar_fmt, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=4)
            else:
                ttk.Button(self.toolbar_fmt, text=label, width=4 if len(label) <= 3 else 6, command=cmd).pack(
                    side=tk.LEFT, padx=1
                )

    def build_formula_bar(self):
        self.formula_bar = ttk.Frame(self.root, padding=(6, 3))
        self.formula_bar.pack(fill=tk.X)

        self.name_box = ttk.Entry(self.formula_bar, width=8, justify="center")
        self.name_box.pack(side=tk.LEFT, padx=(0, 6))
        self.name_box.insert(0, "A1")
        self.name_box.bind("<Return>", self._on_name_box_enter)

        ttk.Label(self.formula_bar, text="fx").pack(side=tk.LEFT, padx=(0, 6))

        self.formula_entry = ttk.Entry(self.formula_bar)
        self.formula_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.formula_entry.bind("<Return>", self._on_formula_enter)

    # =====================================================
    #  Main Workspace: Spreadsheet Grid + Code IDE (PY/JS)
    # =====================================================

    def build_main_workspace(self):
        self.workspace_container = ttk.Frame(self.root)
        self.workspace_container.pack(fill=tk.BOTH, expand=True)

        # --- 1) Calc Spreadsheet Grid ---
        self.calc_frame = ttk.Frame(self.workspace_container)
        self.calc_frame.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(self.calc_frame, highlightthickness=0)
        v_scroll = ttk.Scrollbar(self.calc_frame, orient=tk.VERTICAL, command=canvas.yview)
        h_scroll = ttk.Scrollbar(self.calc_frame, orient=tk.HORIZONTAL, command=canvas.xview)
        canvas.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)

        v_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        h_scroll.pack(side=tk.BOTTOM, fill=tk.X)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        grid_inner = tk.Frame(canvas)
        canvas.create_window((0, 0), window=grid_inner, anchor="nw")
        grid_inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))

        tk.Label(grid_inner, text="", width=5, relief=tk.FLAT, bg="#CBD5E1").grid(row=0, column=0, padx=1, pady=1)
        for c in range(COLS):
            tk.Label(
                grid_inner,
                text=self.col_label(c),
                width=13,
                relief=tk.FLAT,
                bg="#E2E8F0",
                fg="#0F172A",
                font=(self.font_family, 9, "bold"),
            ).grid(row=0, column=c + 1, sticky="nsew", padx=1, pady=1)

        for r in range(ROWS):
            tk.Label(
                grid_inner,
                text=str(r + 1),
                width=5,
                relief=tk.FLAT,
                bg="#E2E8F0",
                fg="#0F172A",
                font=(self.font_family, 9, "bold"),
            ).grid(row=r + 1, column=0, sticky="nsew", padx=1, pady=1)

            for c in range(COLS):
                ent = tk.Entry(grid_inner, width=13, relief=tk.FLAT, highlightthickness=1, highlightbackground="#CBD5E1")
                ent.grid(row=r + 1, column=c + 1, sticky="nsew", padx=0.5, pady=0.5)
                ent.bind("<FocusIn>", lambda _e, rr=r, cc=c: self.select_cell(rr, cc))
                ent.bind("<Return>", lambda _e, rr=r, cc=c: self._on_cell_return(rr, cc))
                self.cell_entries[(r, c)] = ent

        # --- 2) Code IDE Frame (Shortcuts + Outline + Terminal Runner) ---
        self.code_frame = ttk.Frame(self.workspace_container, padding=(6, 4))

        code_top = ttk.Frame(self.code_frame)
        code_top.pack(fill=tk.X, pady=(0, 4))

        self.code_lang_badge = ttk.Label(code_top, text=f"Language: {self.lang}")
        self.code_lang_badge.pack(side=tk.LEFT, padx=(0, 8))

        ttk.Button(code_top, text="Python", command=lambda: self.set_lang("Python")).pack(side=tk.LEFT, padx=2)
        ttk.Button(code_top, text="JavaScript", command=lambda: self.set_lang("JavaScript")).pack(side=tk.LEFT, padx=2)
        ttk.Button(code_top, text="Insert Template", command=self.insert_code_template).pack(side=tk.LEFT, padx=4)
        ttk.Button(code_top, text="Outline Refresh", command=self.refresh_code_outline).pack(side=tk.LEFT, padx=2)
        ttk.Button(code_top, text="Run Code", command=self.run_code_in_terminal).pack(side=tk.LEFT, padx=6)
        ttk.Button(code_top, text="Clear Terminal", command=self.clear_terminal).pack(side=tk.LEFT, padx=2)
        ttk.Button(code_top, text="Back to Calc", command=lambda: self.set_workspace_mode("calc")).pack(side=tk.RIGHT)

        # Vertical split: Top (Editor + Code Outline) / Bottom (Embedded Terminal)
        v_pane = ttk.PanedWindow(self.code_frame, orient=tk.VERTICAL)
        v_pane.pack(fill=tk.BOTH, expand=True)

        h_pane = ttk.PanedWindow(v_pane, orient=tk.HORIZONTAL)
        v_pane.add(h_pane, weight=3)

        # Code editor area + Autocomplete popup
        editor_holder = ttk.Frame(h_pane)
        h_pane.add(editor_holder, weight=4)

        self.code_text = tk.Text(editor_holder, undo=True, wrap=tk.NONE, padx=12, pady=10)
        code_v_scroll = ttk.Scrollbar(editor_holder, orient=tk.VERTICAL, command=self.code_text.yview)
        code_h_scroll = ttk.Scrollbar(editor_holder, orient=tk.HORIZONTAL, command=self.code_text.xview)
        self.code_text.configure(yscrollcommand=code_v_scroll.set, xscrollcommand=code_h_scroll.set)

        code_v_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        code_h_scroll.pack(side=tk.BOTTOM, fill=tk.X)
        self.code_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.code_text.bind("<KeyRelease>", self._on_code_key_release)
        self.code_text.bind("<Tab>", self._on_code_tab)
        self.code_text.bind("<Down>", self._on_autocomplete_nav)
        self.code_text.bind("<Up>", self._on_autocomplete_nav)
        self.code_text.bind("<Return>", self._on_autocomplete_enter)
        self.code_text.bind("<Escape>", lambda _e: self.hide_autocomplete())

        self.autocomplete_box = tk.Listbox(editor_holder, height=6, width=30, relief=tk.SOLID, borderwidth=1)
        self.autocomplete_box.bind("<Double-Button-1>", lambda _e: self.apply_selected_autocomplete())

        # Code Structure / Outline panel (Functions, Classes, Sections)
        outline_holder = ttk.Frame(h_pane, padding=(6, 0))
        h_pane.add(outline_holder, weight=1)

        ttk.Label(outline_holder, text="Code Outline").pack(anchor="w", pady=(0, 4))
        self.outline_list = tk.Listbox(outline_holder, relief=tk.FLAT, highlightthickness=1, highlightbackground="#CBD5E1")
        self.outline_list.pack(fill=tk.BOTH, expand=True)
        self.outline_list.bind("<<ListboxSelect>>", self._on_outline_select)

        # Embedded Terminal Output Panel
        term_holder = ttk.Frame(v_pane, padding=(0, 4, 0, 0))
        v_pane.add(term_holder, weight=1)

        ttk.Label(term_holder, text="Terminal Output").pack(anchor="w")
        self.terminal_out = tk.Text(term_holder, height=7, state=tk.DISABLED, padx=10, pady=6)
        self.terminal_out.pack(fill=tk.BOTH, expand=True)

    # =====================================================
    #  Autocomplete & Code Outline & Terminal Runner
    # =====================================================

    def _current_snippet_map(self) -> dict:
        return PYTHON_SNIPPETS if self.lang == "Python" else JS_SNIPPETS

    def _current_word_prefix(self) -> str:
        line_prefix = self.code_text.get("insert linestart", "insert")
        match = re.search(r"([A-Za-z_]+)$", line_prefix)
        return match.group(1) if match else ""

    def _on_code_key_release(self, event=None):
        if event and event.keysym in ("Up", "Down", "Return", "Escape", "Tab"):
            return
        self.update_status()
        self.refresh_code_outline()
        if not self.auto_complete_enabled:
            self.hide_autocomplete()
            return

        prefix = self._current_word_prefix().lower()
        if len(prefix) < 2:
            self.hide_autocomplete()
            return

        snips = self._current_snippet_map()
        matches = [
            (key, desc, tpl)
            for key, (desc, tpl) in sorted(snips.items())
            if key.startswith(prefix) or desc.lower().startswith(prefix)
        ]
        if not matches:
            self.hide_autocomplete()
            return

        self.autocomplete_items = matches
        self.autocomplete_box.delete(0, tk.END)
        for key, desc, _ in matches:
            self.autocomplete_box.insert(tk.END, f"{key}  ->  {desc}")

        bbox = self.code_text.bbox("insert")
        if bbox:
            x, y, _w, h = bbox
            self.autocomplete_box.place(x=x + 12, y=y + h + 10)
            self.autocomplete_box.selection_clear(0, tk.END)
            self.autocomplete_box.selection_set(0)
            self.autocomplete_box.lift()

    def hide_autocomplete(self):
        self.autocomplete_box.place_forget()
        self.autocomplete_items = []

    def _on_autocomplete_nav(self, event):
        if not self.autocomplete_box.winfo_ismapped():
            return
        cur = self.autocomplete_box.curselection()
        idx = cur[0] if cur else 0
        next_idx = min(len(self.autocomplete_items) - 1, idx + 1) if event.keysym == "Down" else max(0, idx - 1)
        self.autocomplete_box.selection_clear(0, tk.END)
        self.autocomplete_box.selection_set(next_idx)
        return "break"

    def _on_autocomplete_enter(self, _event):
        if self.autocomplete_box.winfo_ismapped():
            self.apply_selected_autocomplete()
            return "break"
        return None

    def _on_code_tab(self, _event):
        if self.autocomplete_box.winfo_ismapped():
            self.apply_selected_autocomplete()
            return "break"
        self.code_text.insert(tk.INSERT, " " * self.indent_spaces)
        return "break"

    def apply_selected_autocomplete(self):
        if not self.autocomplete_items:
            self.hide_autocomplete()
            return
        sel = self.autocomplete_box.curselection()
        idx = sel[0] if sel else 0
        key, _desc, tpl = self.autocomplete_items[idx]

        prefix = self._current_word_prefix()
        if prefix:
            start_idx = f"insert-{len(prefix)}c"
            self.code_text.delete(start_idx, "insert")

        expanded = tpl.replace("$cursor$", "")
        cursor_offset = tpl.find("$cursor$")
        insert_pos = self.code_text.index("insert")
        self.code_text.insert(insert_pos, expanded)

        if cursor_offset != -1:
            target_pos = self.code_text.index(f"{insert_pos}+{cursor_offset}c")
            self.code_text.mark_set("insert", target_pos)
            self.code_text.see("insert")

        self.hide_autocomplete()
        self.refresh_code_outline()
        self.update_status()

    def refresh_code_outline(self):
        self.outline_list.delete(0, tk.END)
        self._outline_lines = []
        lines = self.code_text.get("1.0", "end-1c").splitlines()
        pattern = re.compile(r"^\s*(def |class |async def |function |const \w+\s*=|let \w+\s*=|#\s*==)")
        for idx, line in enumerate(lines, start=1):
            if pattern.match(line):
                clean = line.strip()
                self.outline_list.insert(tk.END, f"L{idx}: {clean}")
                self._outline_lines.append(idx)

    def _on_outline_select(self, _event):
        sel = self.outline_list.curselection()
        if not sel:
            return
        line_no = self._outline_lines[sel[0]]
        self.code_text.mark_set("insert", f"{line_no}.0")
        self.code_text.see(f"{line_no}.0")
        self.code_text.focus_set()

    def append_terminal(self, text: str):
        self.terminal_out.configure(state=tk.NORMAL)
        self.terminal_out.insert(tk.END, text)
        self.terminal_out.see(tk.END)
        self.terminal_out.configure(state=tk.DISABLED)

    def clear_terminal(self):
        self.terminal_out.configure(state=tk.NORMAL)
        self.terminal_out.delete("1.0", tk.END)
        self.terminal_out.configure(state=tk.DISABLED)

    def run_code_in_terminal(self):
        self.set_workspace_mode("code")
        code_content = self.code_text.get("1.0", "end-1c")
        if not code_content.strip():
            self.append_terminal("[MiniOffice] Editor is empty.\n")
            return

        suffix = ".py" if self.lang == "Python" else ".js"
        cmd = ["python3"] if self.lang == "Python" else ["node"]

        self.append_terminal(f"\n$ {cmd[0]} <script{suffix}>\n")
        try:
            with tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False, encoding="utf-8") as tmp:
                tmp.write(code_content)
                tmp_path = tmp.name

            proc = subprocess.run(
                cmd + [tmp_path],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if proc.stdout:
                self.append_terminal(proc.stdout)
            if proc.stderr:
                self.append_terminal(proc.stderr)
            self.append_terminal(f"[Exit code: {proc.returncode}]\n")
        except FileNotFoundError:
            self.append_terminal(f"[Error] '{cmd[0]}' is not installed on this system.\n")
        except subprocess.TimeoutExpired:
            self.append_terminal("[Error] Execution timed out (15s limit).\n")
        finally:
            try:
                if "tmp_path" in locals() and os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except Exception:
                pass

    # =====================================================
    #  Sheet Bar & Status Bar
    # =====================================================

    def build_sheet_bar(self):
        self.sheet_bar = ttk.Frame(self.root, padding=(6, 2))
        self.sheet_bar.pack(fill=tk.X)
        self.rebuild_sheet_tabs()

    def rebuild_sheet_tabs(self):
        for w in self.sheet_bar.winfo_children():
            w.destroy()

        ttk.Button(self.sheet_bar, text="+", width=3, command=self.add_sheet).pack(side=tk.LEFT, padx=(0, 6))
        for s_name in self.sheet_order:
            is_act = s_name == self.active_sheet
            ttk.Button(
                self.sheet_bar,
                text=f"[{s_name}]" if is_act else s_name,
                command=lambda name=s_name: self.switch_sheet(name),
            ).pack(side=tk.LEFT, padx=2)

    def build_status_bar(self):
        self.status_bar = ttk.Label(self.root, anchor="w", padding=(10, 5))
        self.status_bar.pack(fill=tk.X)

    # =====================================================
    #  Theme, Modes & Settings
    # =====================================================

    def apply_theme(self):
        bg = "#0F172A" if self.dark_theme else "#FFFFFF"
        fg = "#F1F5F9" if self.dark_theme else "#0F172A"
        panel_bg = "#1E293B" if self.dark_theme else "#F8FAFC"

        self.style.configure(".", font=(self.font_family, self.font_size), background=panel_bg, foreground=fg)
        self.style.configure("TFrame", background=panel_bg)
        self.style.configure("TLabel", background=panel_bg, foreground=fg)
        self.style.configure("TButton", padding=(6, 3))

        self.code_text.configure(
            bg=bg,
            fg=fg,
            insertbackground="#38BDF8" if self.dark_theme else "#0F172A",
            font=("DejaVu Sans Mono", self.font_size + 1),
        )
        self.terminal_out.configure(
            bg="#020617" if self.dark_theme else "#F1F5F9",
            fg="#38BDF8" if self.dark_theme else "#0F172A",
            font=("DejaVu Sans Mono", max(9, self.font_size)),
        )
        self.outline_list.configure(
            bg=bg,
            fg=fg,
            font=("DejaVu Sans Mono", max(9, self.font_size)),
        )
        self.autocomplete_box.configure(
            bg=panel_bg,
            fg=fg,
            font=("DejaVu Sans Mono", max(9, self.font_size)),
        )

        if self.workspace_mode == "code":
            self.calc_frame.pack_forget()
            self.formula_bar.pack_forget()
            self.sheet_bar.pack_forget()
            self.code_frame.pack(fill=tk.BOTH, expand=True)
        else:
            self.hide_autocomplete()
            self.code_frame.pack_forget()
            if not self.formula_bar.winfo_manager():
                self.formula_bar.pack(fill=tk.X, before=self.workspace_container)
            if not self.sheet_bar.winfo_manager():
                self.sheet_bar.pack(fill=tk.X, after=self.workspace_container)
            self.calc_frame.pack(fill=tk.BOTH, expand=True)

        self.code_lang_badge.configure(text=f"Language: {self.lang}")
        self.refresh_grid()

        self.settings["workspace_mode"] = self.workspace_mode
        self.settings["lang"] = self.lang
        self.settings["font_family"] = self.font_family
        self.settings["font_size"] = self.font_size
        self.settings["indent_spaces"] = self.indent_spaces
        self.settings["dark_theme"] = self.dark_theme
        self.settings["auto_complete_enabled"] = self.auto_complete_enabled
        self.save_settings()

    def _on_font_family_change(self, family: str):
        self.font_family = family
        self.apply_theme()

    def _on_font_size_change(self, size_str: str):
        try:
            self.font_size = int(size_str)
            self.apply_theme()
        except ValueError:
            pass

    def change_font(self, delta: int):
        self.font_size = max(8, min(26, self.font_size + delta))
        self.size_var.set(str(self.font_size))
        self.apply_theme()

    def toggle_workspace_mode(self):
        self.workspace_mode = "code" if self.workspace_mode == "calc" else "calc"
        self.apply_theme()
        self.update_status()

    def set_workspace_mode(self, mode: str):
        self.workspace_mode = mode
        self.apply_theme()
        self.update_status()

    def set_lang(self, lang: str):
        self.lang = lang
        self.workspace_mode = "code"
        self.apply_theme()
        self.update_status()

    def cycle_lang(self):
        self.set_lang("JavaScript" if self.lang == "Python" else "Python")

    def toggle_theme(self):
        self.dark_theme = not self.dark_theme
        self.apply_theme()

    def insert_code_template(self):
        self.set_workspace_mode("code")
        pad = " " * self.indent_spaces
        if self.lang == "Python":
            tpl = (
                f"def greet(name: str):\n"
                f"{pad}print(f'Hello {{name}} from MiniOffice Python!')\n\n\n"
                f"if __name__ == '__main__':\n"
                f"{pad}greet('Linux')\n"
            )
        else:
            tpl = (
                f"function greet(name) {{\n"
                f"{pad}console.log(`Hello ${{name}} from MiniOffice JavaScript!`);\n"
                f"}}\n\n"
                f"greet('Linux');\n"
            )
        self.code_text.insert(tk.INSERT, tpl)
        self.refresh_code_outline()
        self.update_status()

    def open_settings_dialog(self):
        win = tk.Toplevel(self.root)
        win.title("MiniOffice Settings")
        win.geometry("390x340")
        win.transient(self.root)

        ttk.Label(win, text="MiniOffice Preferences").pack(pady=8)
        ttk.Button(win, text=f"Workspace: {self.workspace_mode.upper()} (Toggle)", width=36, command=lambda: [self.toggle_workspace_mode(), win.destroy()]).pack(pady=3)
        ttk.Button(win, text=f"Language: {self.lang} (Switch PY/JS)", width=36, command=lambda: [self.cycle_lang(), win.destroy()]).pack(pady=3)
        ttk.Button(win, text=f"Autocomplete: {'ON' if self.auto_complete_enabled else 'OFF'} (Toggle)", width=36, command=lambda: [setattr(self, "auto_complete_enabled", not self.auto_complete_enabled), self.apply_theme(), win.destroy()]).pack(pady=3)
        ttk.Button(win, text=f"Theme: {'Dark' if self.dark_theme else 'Light'} (Toggle)", width=36, command=lambda: [self.toggle_theme(), win.destroy()]).pack(pady=3)
        ttk.Button(win, text=f"Indent: {self.indent_spaces} spaces (Toggle 2/4)", width=36, command=lambda: [setattr(self, "indent_spaces", 2 if self.indent_spaces == 4 else 4), self.apply_theme(), win.destroy()]).pack(pady=3)
        ttk.Button(win, text="Close", width=16, command=win.destroy).pack(pady=10)

    # =====================================================
    #  Cell Selection, Formatting & Data Operations
    # =====================================================

    def select_cell(self, r: int, c: int):
        self.selected_cell = (r, c)
        self.name_box.delete(0, tk.END)
        self.name_box.insert(0, self.cell_ref(r, c))
        meta = self.get_cell_meta(r, c)
        self.formula_entry.delete(0, tk.END)
        self.formula_entry.insert(0, str(meta.get("value", "")))
        self.update_status()

    def _on_cell_return(self, r: int, c: int):
        meta = self.get_cell_meta(r, c)
        meta["value"] = self.cell_entries[(r, c)].get()
        self.refresh_grid()
        next_r = min(ROWS - 1, r + 1)
        self.cell_entries[(next_r, c)].focus_set()
        self.select_cell(next_r, c)

    def _on_formula_enter(self, _event=None):
        r, c = self.selected_cell
        self.get_cell_meta(r, c)["value"] = self.formula_entry.get()
        self.refresh_grid()
        self.select_cell(r, c)

    def _on_name_box_enter(self, _event=None):
        coord = self._parse_cell_coord(self.name_box.get())
        if coord:
            rr = max(0, min(ROWS - 1, coord[0]))
            cc = max(0, min(COLS - 1, coord[1]))
            self.cell_entries[(rr, cc)].focus_set()
            self.select_cell(rr, cc)

    def set_active_value(self, val: str):
        r, c = self.selected_cell
        self.get_cell_meta(r, c)["value"] = val
        self.refresh_grid()
        self.select_cell(r, c)

    def insert_into_active(self, snippet: str):
        r, c = self.selected_cell
        meta = self.get_cell_meta(r, c)
        meta["value"] = f"{meta.get('value', '')}{snippet}"
        self.refresh_grid()
        self.select_cell(r, c)

    def clear_cell(self):
        self.set_active_value("")

    def toggle_bold(self):
        r, c = self.selected_cell
        m = self.get_cell_meta(r, c)
        m["bold"] = not m.get("bold", False)
        self.refresh_grid()

    def toggle_italic(self):
        r, c = self.selected_cell
        m = self.get_cell_meta(r, c)
        m["italic"] = not m.get("italic", False)
        self.refresh_grid()

    def toggle_underline(self):
        r, c = self.selected_cell
        m = self.get_cell_meta(r, c)
        m["underline"] = not m.get("underline", False)
        self.refresh_grid()

    def set_align(self, anchor_dir: str):
        r, c = self.selected_cell
        self.get_cell_meta(r, c)["align"] = anchor_dir
        self.refresh_grid()

    def set_num_fmt(self, fmt: str):
        r, c = self.selected_cell
        self.get_cell_meta(r, c)["num_fmt"] = fmt
        self.refresh_grid()

    def pick_fg_color(self):
        color = colorchooser.askcolor(title="Font Color")[1]
        if color:
            r, c = self.selected_cell
            self.get_cell_meta(r, c)["fg"] = color
            self.refresh_grid()

    def pick_bg_color(self):
        color = colorchooser.askcolor(title="Background Color")[1]
        if color:
            r, c = self.selected_cell
            self.get_cell_meta(r, c)["bg"] = color
            self.refresh_grid()

    def reset_cell_style(self):
        r, c = self.selected_cell
        m = self.get_cell_meta(r, c)
        m.update({"bold": False, "italic": False, "underline": False, "fg": None, "bg": None, "align": "w", "num_fmt": "general"})
        self.refresh_grid()

    def sort_selected_col(self, descending: bool = False):
        _, c = self.selected_cell
        rows_with_vals = []
        for r in range(ROWS):
            val = str(self.get_cell_meta(r, c).get("value", ""))
            if val.strip():
                rows_with_vals.append((r, val))
        if not rows_with_vals:
            return
        sorted_vals = sorted([v for _, v in rows_with_vals], key=lambda x: x.lower(), reverse=descending)
        for (r, _), new_val in zip(rows_with_vals, sorted_vals):
            self.get_cell_meta(r, c)["value"] = new_val
        self.refresh_grid()

    def refresh_grid(self):
        default_bg = "#1E293B" if self.dark_theme else "#FFFFFF"
        default_fg = "#F1F5F9" if self.dark_theme else "#0F172A"
        sel_bg = "#1D4ED8" if self.dark_theme else "#DBEAFE"
        align_map = {"w": "left", "center": "center", "e": "right"}

        for (r, c), ent in self.cell_entries.items():
            meta = self.get_cell_meta(r, c)
            ent.delete(0, tk.END)
            ent.insert(0, self.eval_cell_display(r, c))

            styles = []
            if meta.get("bold"):
                styles.append("bold")
            if meta.get("italic"):
                styles.append("italic")
            if meta.get("underline"):
                styles.append("underline")
            font_tuple = (self.font_family, self.font_size, " ".join(styles)) if styles else (self.font_family, self.font_size)

            is_sel = (r, c) == self.selected_cell
            ent.configure(
                font=font_tuple,
                bg=meta.get("bg") or (sel_bg if is_sel else default_bg),
                fg=meta.get("fg") or default_fg,
                justify=align_map.get(meta.get("align", "w"), "left"),
            )

    # =====================================================
    #  Sheets, File I/O, Search & Stats
    # =====================================================

    def add_sheet(self):
        idx = len(self.sheet_order) + 1
        name = f"Sheet{idx}"
        while name in self.sheets:
            idx += 1
            name = f"Sheet{idx}"
        self.sheets[name] = {}
        self.sheet_order.append(name)
        self.active_sheet = name
        self.rebuild_sheet_tabs()
        self.refresh_grid()

    def switch_sheet(self, name: str):
        self.active_sheet = name
        self.rebuild_sheet_tabs()
        self.refresh_grid()
        self.select_cell(*self.selected_cell)

    def insert_datetime(self):
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        if self.workspace_mode == "code":
            self.code_text.insert(tk.INSERT, now)
        else:
            self.insert_into_active(now)

    def find_replace(self):
        target = simpledialog.askstring("Find & Replace", "Find:")
        if not target:
            return
        repl = simpledialog.askstring("Find & Replace", "Replace with:")
        if repl is None:
            return

        if self.workspace_mode == "code":
            txt = self.code_text.get("1.0", tk.END)
            cnt = txt.count(target)
            self.code_text.delete("1.0", tk.END)
            self.code_text.insert("1.0", txt.replace(target, repl))
            self.refresh_code_outline()
            messagebox.showinfo("Find & Replace", f"Replaced {cnt} occurrence(s).")
        else:
            cnt = 0
            for meta in self.sheets[self.active_sheet].values():
                val = str(meta.get("value", ""))
                if target in val:
                    cnt += val.count(target)
                    meta["value"] = val.replace(target, repl)
            self.refresh_grid()
            messagebox.showinfo("Find & Replace", f"Replaced {cnt} occurrence(s).")

    def show_stats(self):
        if self.workspace_mode == "code":
            txt = self.code_text.get("1.0", "end-1c")
            lines = len(txt.splitlines()) if txt else 0
            messagebox.showinfo("Code Stats", f"Language: {self.lang}\nLines: {lines}\nChars: {len(txt)}")
        else:
            non_empty = sum(1 for m in self.sheets[self.active_sheet].values() if str(m.get("value", "")).strip())
            messagebox.showinfo("Sheet Stats", f"Sheet: {self.active_sheet}\nPopulated Cells: {non_empty}")

    def new_file(self):
        self.current_file = None
        if self.workspace_mode == "code":
            self.code_text.delete("1.0", tk.END)
            self.refresh_code_outline()
        else:
            self.sheets = {"Sheet1": {}}
            self.sheet_order = ["Sheet1"]
            self.active_sheet = "Sheet1"
            self.rebuild_sheet_tabs()
            self.refresh_grid()
        self.update_status()

    def open_file(self):
        path = filedialog.askopenfilename(
            filetypes=[("Code / Sheet / JSON", "*.py *.js *.mcalc *.json *.txt"), ("All Files", "*.*")]
        )
        if not path:
            return
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            raw = f.read()

        self.current_file = path
        if path.endswith(".py"):
            self.set_lang("Python")
            self.code_text.delete("1.0", tk.END)
            self.code_text.insert("1.0", raw)
            self.refresh_code_outline()
        elif path.endswith(".js"):
            self.set_lang("JavaScript")
            self.code_text.delete("1.0", tk.END)
            self.code_text.insert("1.0", raw)
            self.refresh_code_outline()
        else:
            try:
                data = json.loads(raw)
                if isinstance(data, dict) and "sheets" in data:
                    self.sheet_order = data.get("sheet_order", ["Sheet1"])
                    self.active_sheet = self.sheet_order[0]
                    self.sheets = {s: {} for s in self.sheet_order}
                    for s_name, cells in data["sheets"].items():
                        for coord_str, meta in cells.items():
                            r_s, c_s = coord_str.split(",")
                            self.sheets[s_name][(int(r_s), int(c_s))] = meta
                    self.set_workspace_mode("calc")
                    self.rebuild_sheet_tabs()
                    self.refresh_grid()
                else:
                    raise ValueError("Not a sheet payload")
            except Exception:
                self.set_workspace_mode("code")
                self.code_text.delete("1.0", tk.END)
                self.code_text.insert("1.0", raw)
                self.refresh_code_outline()

        self.update_status()

    def save_file(self):
        if not self.current_file:
            self.save_file_as()
            return
        if self.workspace_mode == "code":
            payload = self.code_text.get("1.0", "end-1c")
        else:
            serialized_sheets = {
                s_name: {f"{r},{c}": m for (r, c), m in cells.items()}
                for s_name, cells in self.sheets.items()
            }
            payload = json.dumps({"sheet_order": self.sheet_order, "sheets": serialized_sheets}, indent=2)

        with open(self.current_file, "w", encoding="utf-8") as f:
            f.write(payload)
        messagebox.showinfo("Save", "File saved successfully.")

    def save_file_as(self):
        default_ext = ".py" if (self.workspace_mode == "code" and self.lang == "Python") else (
            ".js" if self.workspace_mode == "code" else ".mcalc"
        )
        path = filedialog.asksaveasfilename(defaultextension=default_ext)
        if not path:
            return
        self.current_file = path
        self.save_file()
        self.update_status()

    def update_status(self):
        fname = os.path.basename(self.current_file) if self.current_file else "Untitled"
        if self.workspace_mode == "code":
            txt = self.code_text.get("1.0", "end-1c")
            lines = len(txt.splitlines()) if txt else 0
            self.status_bar.config(
                text=f"File: {fname}   |   Mode: Code ({self.lang})   |   Lines: {lines}   |   Autocomplete: {'ON' if self.auto_complete_enabled else 'OFF'}"
            )
        else:
            ref = self.cell_ref(*self.selected_cell)
            self.status_bar.config(
                text=f"File: {fname}   |   Sheet: {self.active_sheet}   |   Cell: {ref}   |   Font: {self.font_family} {self.font_size}pt"
            )


def main():
    root = tk.Tk()
    MiniOfficeLinuxSuite(root)
    root.mainloop()


if __name__ == "__main__":
    main()
