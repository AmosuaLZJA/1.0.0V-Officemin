#!/usr/bin/env python3
"""
MiniOffice — a modern, LibreOffice-inspired productivity suite for Linux ARM64.

Features:
  • Calc workspace   : spreadsheet grid (A..P × 1..30), formulas (=SUM, =AVG, ...),
                       number formats, column sorting, multiple sheet tabs.
  • Code workspace   : Python / JavaScript editor with syntax highlighting,
                       snippet autocomplete, outline panel, embedded runner.
  • Settings         : persisted to ~/.config/minioffice/settings.json.
  • Themes           : clean Light / Dark palettes.

Standard library only (tkinter / ttk). No external dependencies.
"""

import json
import os
import re
import subprocess
import tempfile
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# ─────────────────────────────────────────────────────────────────────────────
# Constants & configuration
# ─────────────────────────────────────────────────────────────────────────────

APP_NAME = "MiniOffice"
APP_VERSION = "2.0"
CONFIG_DIR = os.path.expanduser("~/.config/minioffice")
SETTINGS_FILE = os.path.join(CONFIG_DIR, "settings.json")
DEFAULT_SHEET = "Sheet1"
NUM_ROWS, NUM_COLS = 30, 16
COLS = [chr(ord("A") + i) for i in range(NUM_COLS)]
ROWS = list(range(1, NUM_ROWS + 1))

DEFAULT_SETTINGS = {
    "theme": "light",
    "font_family": "Noto Sans",
    "font_size": 10,
    "mono_font_family": "DejaVu Sans Mono",
    "mono_font_size": 11,
    "workspace": "calc",
    "language": "python",
    "indent_spaces": 4,
    "autocomplete": True,
}

PALETTES = {
    "light": {
        "bg": "#f5f6f8",
        "surface": "#ffffff",
        "surface_alt": "#eef1f5",
        "border": "#d5d9e0",
        "fg": "#1f2328",
        "fg_muted": "#5b6472",
        "accent": "#2d6cb5",
        "accent_hover": "#3b7dc9",
        "accent_fg": "#ffffff",
        "selection": "#cfe2ff",
        "selection_fg": "#0d1f33",
        "grid_header": "#e8ecf2",
        "grid_line": "#e3e6eb",
        "code_bg": "#ffffff",
        "code_fg": "#1f2328",
        "kw": "#a626a4",
        "str": "#50a14f",
        "com": "#8a9199",
        "num": "#986801",
        "err": "#c0392b",
        "tab_active": "#ffffff",
        "tab_inactive": "#e6eaf0",
    },
    "dark": {
        "bg": "#1e1f22",
        "surface": "#26282c",
        "surface_alt": "#2f3237",
        "border": "#3c4046",
        "fg": "#e4e6eb",
        "fg_muted": "#9aa0a6",
        "accent": "#4a9eff",
        "accent_hover": "#61b0ff",
        "accent_fg": "#0b1a2b",
        "selection": "#1d4f8c",
        "selection_fg": "#ffffff",
        "grid_header": "#303338",
        "grid_line": "#3c4046",
        "code_bg": "#1b1c1f",
        "code_fg": "#e4e6eb",
        "kw": "#c678dd",
        "str": "#98c379",
        "com": "#7a7f87",
        "num": "#d19a66",
        "err": "#e06c75",
        "tab_active": "#26282c",
        "tab_inactive": "#2f3237",
    },
}

PY_KEYWORDS = {
    "def", "class", "import", "from", "as", "if", "elif", "else", "for", "while",
    "return", "try", "except", "finally", "with", "pass", "break", "continue",
    "and", "or", "not", "in", "is", "None", "True", "False", "lambda", "yield",
    "raise", "global", "nonlocal", "assert", "del", "async", "await",
}

JS_KEYWORDS = {
    "function", "var", "let", "const", "if", "else", "for", "while", "do",
    "switch", "case", "break", "continue", "return", "try", "catch", "finally",
    "throw", "new", "this", "class", "extends", "import", "export", "from",
    "default", "async", "await", "yield", "typeof", "instanceof", "in", "of",
    "null", "undefined", "true", "false", "void", "delete", "static", "get",
    "set", "super", "console",
}

PY_SNIPPETS = {
    "pr":    "print()",
    "im":    "import ",
    "def":   "def name():\n    pass",
    "cl":    "class Name:\n    def __init__(self):\n        pass",
    "if":    "if condition:\n    pass",
    "for":   "for i in range(10):\n    pass",
    "ret":   "return ",
    "try":   "try:\n    pass\nexcept Exception as e:\n    print(e)",
    "while": "while condition:\n    pass",
}

JS_SNIPPETS = {
    "fn":      "function name() {\n    \n}",
    "cl":      "class Name {\n    constructor() {\n        \n    }\n}",
    "if":      "if (condition) {\n    \n}",
    "for":     "for (let i = 0; i < n; i++) {\n    \n}",
    "ret":     "return ",
    "try":     "try {\n    \n} catch (e) {\n    console.error(e);\n}",
    "arrow":   "const fn = () => {\n    \n};",
    "console": "console.log()",
}

SAMPLE_CODE = {
    "python": (
        "# Welcome to MiniOffice Code — Python\n"
        "# Press Ctrl+R or click Run to execute.\n\n"
        "def greet(name):\n"
        "    return f\"Hello, {name}!\"\n\n"
        "class Counter:\n"
        "    def __init__(self):\n"
        "        self.count = 0\n\n"
        "    def increment(self):\n"
        "        self.count += 1\n"
        "        return self.count\n\n\n"
        "if __name__ == \"__main__\":\n"
        "    print(greet(\"MiniOffice\"))\n"
        "    c = Counter()\n"
        "    for _ in range(3):\n"
        "        print(\"count =\", c.increment())\n"
    ),
    "javascript": (
        "// Welcome to MiniOffice Code — JavaScript\n"
        "// Press Ctrl+R or click Run to execute.\n\n"
        "function greet(name) {\n"
        "    return `Hello, ${name}!`;\n"
        "}\n\n"
        "class Counter {\n"
        "    constructor() {\n"
        "        this.count = 0;\n"
        "    }\n"
        "    increment() {\n"
        "        this.count += 1;\n"
        "        return this.count;\n"
        "    }\n"
        "}\n\n"
        "console.log(greet(\"MiniOffice\"));\n"
        "const c = new Counter();\n"
        "for (let i = 0; i < 3; i++) {\n"
        "    console.log(\"count =\", c.increment());\n"
        "}\n"
    ),
}

# ─────────────────────────────────────────────────────────────────────────────
# Settings helpers
# ─────────────────────────────────────────────────────────────────────────────


def load_settings():
    data = {}
    try:
        with open(SETTINGS_FILE) as f:
            data = json.load(f)
    except Exception:
        data = {}
    for k, v in DEFAULT_SETTINGS.items():
        data.setdefault(k, v)
    return data


def save_settings(settings):
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(SETTINGS_FILE, "w") as f:
            json.dump(settings, f, indent=2)
    except Exception as e:
        print("MiniOffice: could not save settings:", e)


# ─────────────────────────────────────────────────────────────────────────────
# Formula helpers
# ─────────────────────────────────────────────────────────────────────────────


def col_to_num(letter):
    n = 0
    for ch in letter:
        n = n * 26 + (ord(ch) - ord("A") + 1)
    return n


def num_to_col(n):
    s = ""
    while n > 0:
        n, r = divmod(n - 1, 26)
        s = chr(ord("A") + r) + s
    return s


def parse_range(spec):
    m = re.match(r"^([A-Z]+)(\d+):([A-Z]+)(\d+)$", spec.strip())
    if not m:
        return []
    c1, r1, c2, r2 = m.group(1), int(m.group(2)), m.group(3), int(m.group(4))
    cn1, cn2 = col_to_num(c1), col_to_num(c2)
    refs = []
    for c in range(min(cn1, cn2), max(cn1, cn2) + 1):
        for r in range(min(r1, r2), max(r1, r2) + 1):
            refs.append(num_to_col(c) + str(r))
    return refs


# ─────────────────────────────────────────────────────────────────────────────
# Main application
# ─────────────────────────────────────────────────────────────────────────────


class MiniOfficeApp:
    def __init__(self, root):
        self.root = root
        self.settings = load_settings()
        self.palette = PALETTES[self.settings["theme"]]
        self.current_file = None
        self._menus = []
        self._highlight_job = None
        self._outline_job = None
        self._active_edit = None

        # Workspace data
        self.sheets = {DEFAULT_SHEET: {"cells": {}, "formats": {}}}
        self.current_sheet = DEFAULT_SHEET
        self.current_cell = "A1"

        # Widget handles populated during _build_ui
        self.code_editor = None
        self.output_text = None
        self.name_box = None
        self.formula_entry = None
        self.grid = None
        self.outline = None
        self.notebook = None
        self.sheet_tab_frame = None

        self._build_fonts()
        self._build_ui()
        self._apply_theme()

        # Restore workspace tab
        if self.settings.get("workspace") == "code":
            self.notebook.select(1)
        else:
            self.notebook.select(0)

        self.refresh_grid()
        self._load_workspace_text()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ─────────────────────────────────────────────────────────────
    # Fonts
    # ─────────────────────────────────────────────────────────────
    def _build_fonts(self):
        import tkinter.font as tkfont

        available = set(tkfont.families())
        base = next(
            (c for c in (self.settings["font_family"], "Noto Sans", "DejaVu Sans", "Arial")
             if c in available),
            "TkDefaultFont",
        )
        mono = next(
            (c for c in (self.settings["mono_font_family"], "DejaVu Sans Mono",
                         "Liberation Mono", "Courier New")
             if c in available),
            "TkFixedFont",
        )
        s = self.settings["font_size"]
        ms = self.settings["mono_font_size"]
        self.fonts = {
            "base": (base, s),
            "bold": (base, s, "bold"),
            "small": (base, s - 1),
            "header": (base, s + 1, "bold"),
            "mono": (mono, ms),
            "mono_bold": (mono, ms, "bold"),
        }

    # ─────────────────────────────────────────────────────────────
    # UI construction
    # ─────────────────────────────────────────────────────────────
    def _build_ui(self):
        self.root.title(f"{APP_NAME} — LibreOffice-inspired productivity suite")
        self.root.geometry("1240x820")
        self.root.minsize(900, 600)

        self._build_menu()
        self._build_toolbar()

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=6, pady=(2, 0))
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        self._build_calc_tab()
        self._build_code_tab()
        self._build_statusbar()

        # Keyboard shortcuts
        self.root.bind("<Control-n>", lambda e: (self._new_file(), "break")[1])
        self.root.bind("<Control-o>", lambda e: (self._open_file(), "break")[1])
        self.root.bind("<Control-s>", lambda e: (self._save_file(), "break")[1])
        self.root.bind("<Control-r>", lambda e: (self._run_code(), "break")[1])
        self.root.bind("<Control-Key-1>", lambda e: self.notebook.select(0))
        self.root.bind("<Control-Key-2>", lambda e: self.notebook.select(1))

    # ── Menu ────────────────────────────────────────────────────
    def _build_menu(self):
        p = self.palette
        menubar = tk.Menu(
            self.root, bg=p["surface_alt"], fg=p["fg"],
            activebackground=p["accent"], activeforeground=p["accent_fg"],
            bd=0, relief="flat",
        )
        self.root.configure(menu=menubar)
        self.menubar = menubar
        self._menus.append(menubar)

        def sub(label):
            m = tk.Menu(
                menubar, tearoff=0, bg=p["surface"], fg=p["fg"],
                activebackground=p["accent"], activeforeground=p["accent_fg"],
                bd=0, relief="flat",
            )
            menubar.add_cascade(label=label, menu=m)
            self._menus.append(m)
            return m

        file_m = sub("File")
        file_m.add_command(label="New                  Ctrl+N", command=self._new_file)
        file_m.add_command(label="Open…                Ctrl+O", command=self._open_file)
        file_m.add_command(label="Save                 Ctrl+S", command=self._save_file)
        file_m.add_command(label="Save As…", command=self._save_file_as)
        file_m.add_separator()
        file_m.add_command(label="Export CSV…", command=self._export_csv)
        file_m.add_separator()
        file_m.add_command(label="Quit", command=self._on_close)

        edit_m = sub("Edit")
        edit_m.add_command(label="Undo        Ctrl+Z", command=self._toolbar_undo)
        edit_m.add_command(label="Redo        Ctrl+Shift+Z", command=self._toolbar_redo)
        edit_m.add_separator()
        edit_m.add_command(label="Cut         Ctrl+X", command=lambda: self._focus_event("<<Cut>>"))
        edit_m.add_command(label="Copy        Ctrl+C", command=lambda: self._focus_event("<<Copy>>"))
        edit_m.add_command(label="Paste       Ctrl+V", command=lambda: self._focus_event("<<Paste>>"))
        edit_m.add_separator()
        edit_m.add_command(label="Select All  Ctrl+A", command=self._select_all)

        view_m = sub("View")
        view_m.add_command(label="Light Theme",
                           command=lambda: self._set_theme("light"))
        view_m.add_command(label="Dark Theme",
                           command=lambda: self._set_theme("dark"))
        view_m.add_separator()
        view_m.add_command(label="Refresh Grid", command=self.refresh_grid)
        view_m.add_command(label="Refresh Outline", command=self._update_outline)

        insert_m = sub("Insert")
        insert_m.add_command(label="Function: SUM",
                             command=lambda: self._insert_function("SUM"))
        insert_m.add_command(label="Function: AVG",
                             command=lambda: self._insert_function("AVG"))
        insert_m.add_command(label="Function: MIN",
                             command=lambda: self._insert_function("MIN"))
        insert_m.add_command(label="Function: MAX",
                             command=lambda: self._insert_function("MAX"))
        insert_m.add_separator()
        insert_m.add_command(label="New Sheet", command=self._add_sheet)

        format_m = sub("Format")
        format_m.add_command(label="Currency   $",
                             command=lambda: self._apply_format("currency"))
        format_m.add_command(label="Percent    %",
                             command=lambda: self._apply_format("percent"))
        format_m.add_command(label="Decimal    0.00",
                             command=lambda: self._apply_format("decimal"))
        format_m.add_separator()
        format_m.add_command(label="Clear Format",
                             command=lambda: self._apply_format(None))

        style_m = sub("Styles")
        style_m.add_command(label="Increase Font",
                            command=lambda: self._change_font(+1))
        style_m.add_command(label="Decrease Font",
                            command=lambda: self._change_font(-1))
        style_m.add_command(label="Reset Font Size",
                            command=self._reset_font)

        sheet_m = sub("Sheet")
        sheet_m.add_command(label="New Sheet", command=self._add_sheet)
        sheet_m.add_command(label="Rename Sheet", command=self._rename_sheet)
        sheet_m.add_command(label="Delete Sheet", command=self._delete_sheet)
        sheet_m.add_separator()
        sheet_m.add_command(label="Sort Column Ascending",
                            command=lambda: self._sort_column(True))
        sheet_m.add_command(label="Sort Column Descending",
                            command=lambda: self._sort_column(False))

        data_m = sub("Data")
        data_m.add_command(label="Sort Ascending",
                           command=lambda: self._sort_column(True))
        data_m.add_command(label="Sort Descending",
                           command=lambda: self._sort_column(False))
        data_m.add_separator()
        data_m.add_command(label="Clear Sheet", command=self._clear_sheet)

        code_m = sub("Code (PY/JS)")
        code_m.add_command(label="Run                    Ctrl+R",
                           command=self._run_code)
        code_m.add_command(label="Toggle Language",
                           command=self._toggle_language)
        code_m.add_command(label="Refresh Outline",
                           command=self._update_outline)
        code_m.add_command(label="Clear Output",
                           command=self._clear_output)

        tools_m = sub("Tools")
        tools_m.add_command(label="Settings…", command=self._open_settings)
        tools_m.add_separator()
        tools_m.add_command(label="Save Settings",
                            command=lambda: save_settings(self.settings))

        help_m = sub("Help")
        help_m.add_command(label="Keyboard Shortcuts", command=self._show_shortcuts)
        help_m.add_command(label="About MiniOffice", command=self._show_about)

    # ── Toolbar ─────────────────────────────────────────────────
    def _build_toolbar(self):
        self.toolbar = ttk.Frame(self.root, style="SurfaceAlt.TFrame")
        self.toolbar.pack(fill="x", padx=0, pady=0)

        def btn(text, cmd, style="Toolbar.TButton", width=None):
            b = ttk.Button(self.toolbar, text=text, command=cmd, style=style)
            if width:
                b.configure(width=width)
            b.pack(side="left", padx=1, pady=3)
            return b

        def sep():
            ttk.Separator(self.toolbar, orient="vertical").pack(
                side="left", fill="y", padx=6, pady=6)

        btn("New",  self._new_file)
        btn("Open", self._open_file)
        btn("Save", self._save_file)
        sep()
        btn("Undo", self._toolbar_undo)
        btn("Redo", self._toolbar_redo)
        sep()
        btn("Σ", lambda: self._insert_function("SUM"), width=3)
        btn("$", lambda: self._apply_format("currency"), width=3)
        btn("%", lambda: self._apply_format("percent"), width=3)
        btn(".00", lambda: self._apply_format("decimal"), width=4)
        sep()
        btn("A→Z", lambda: self._sort_column(True), width=4)
        btn("Z→A", lambda: self._sort_column(False), width=4)
        sep()
        btn("▶ Run", self._run_code, style="Accent.Toolbar.TButton")

    # ── Calc tab ────────────────────────────────────────────────
    def _build_calc_tab(self):
        self.calc_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.calc_frame, text="   Calc   ")

        # Formula bar
        fb = ttk.Frame(self.calc_frame, style="SurfaceAlt.TFrame")
        fb.pack(fill="x")

        self.name_box_var = tk.StringVar(value="A1")
        self.name_box = ttk.Combobox(
            fb, textvariable=self.name_box_var, width=8, style="NameBox.TCombobox")
        self.name_box.pack(side="left", padx=(6, 4), pady=6)
        self.name_box.bind("<Return>", self._on_name_box_enter)

        ttk.Label(fb, text="fx", style="Fx.TLabel").pack(side="left", padx=(2, 6))

        self.formula_var = tk.StringVar()
        self.formula_entry = ttk.Entry(fb, textvariable=self.formula_var)
        self.formula_entry.pack(side="left", fill="x", expand=True,
                                padx=(0, 6), pady=6)
        self.formula_entry.bind("<Return>", self._on_formula_enter)
        self.formula_entry.bind("<KP_Enter>", self._on_formula_enter)

        # Grid
        grid_frame = ttk.Frame(self.calc_frame, style="Surface.TFrame")
        grid_frame.pack(fill="both", expand=True)

        self.grid = ttk.Treeview(
            grid_frame, columns=COLS, show="tree headings",
            selectmode="browse", height=NUM_ROWS)
        self.grid.heading("#0", text="#")
        self.grid.column("#0", width=42, minwidth=42, anchor="center", stretch=False)
        for col in COLS:
            self.grid.heading(col, text=col, anchor="center")
            self.grid.column(col, width=82, minwidth=60, anchor="e", stretch=True)

        vsb = ttk.Scrollbar(grid_frame, orient="vertical", command=self.grid.yview)
        hsb = ttk.Scrollbar(grid_frame, orient="horizontal", command=self.grid.xview)
        self.grid.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.grid.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        grid_frame.rowconfigure(0, weight=1)
        grid_frame.columnconfigure(0, weight=1)

        self.grid.bind("<Button-1>", self._on_grid_click)
        self.grid.bind("<Double-1>", self._on_grid_double_click)
        self.grid.bind("<<TreeviewSelect>>", self._on_grid_select)

        # Sheet tabs
        self.sheet_tab_frame = ttk.Frame(self.calc_frame, style="SurfaceAlt.TFrame")
        self.sheet_tab_frame.pack(fill="x", pady=(2, 0))
        self._refresh_sheet_tabs()

    # ── Code tab ────────────────────────────────────────────────
    def _build_code_tab(self):
        self.code_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.code_frame, text="   Code   ")

        top = ttk.Frame(self.code_frame, style="SurfaceAlt.TFrame")
        top.pack(fill="x")

        ttk.Label(top, text="Language", style="Fx.TLabel").pack(
            side="left", padx=(10, 6), pady=6)

        self.lang_var = tk.StringVar(
            value=self.settings.get("language", "python").capitalize())
        self.lang_combo = ttk.Combobox(
            top, textvariable=self.lang_var, values=["Python", "JavaScript"],
            state="readonly", width=12)
        self.lang_combo.pack(side="left", padx=(0, 12), pady=6)
        self.lang_combo.bind("<<ComboboxSelected>>", self._on_language_change)

        ttk.Button(top, text="▶ Run", style="Accent.TButton",
                   command=self._run_code).pack(side="left", padx=4, pady=6)
        ttk.Button(top, text="Clear Output",
                   command=self._clear_output).pack(side="left", padx=4, pady=6)

        ttk.Label(top, text="Ctrl+R to run   ",
                  style="Fx.TLabel").pack(side="right", padx=10)

        paned = ttk.Panedwindow(self.code_frame, orient="vertical")
        paned.pack(fill="both", expand=True, padx=6, pady=6)

        # Editor pane with outline
        editor_outer = ttk.Frame(paned, style="Surface.TFrame")
        paned.add(editor_outer, weight=3)

        outline_side = ttk.Frame(editor_outer, style="SurfaceAlt.TFrame",
                                 width=200)
        outline_side.pack(side="left", fill="y", padx=(0, 4))
        outline_side.pack_propagate(False)

        ttk.Label(outline_side, text="Outline",
                  style="Header.TLabel").pack(fill="x", padx=8, pady=(8, 4))
        self.outline = ttk.Treeview(outline_side, show="tree", selectmode="browse")
        self.outline.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self.outline.bind("<<TreeviewSelect>>", self._on_outline_select)

        editor_inner = ttk.Frame(editor_outer, style="Surface.TFrame")
        editor_inner.pack(side="left", fill="both", expand=True)

        p = self.palette
        self.code_editor = tk.Text(
            editor_inner, wrap="none", undo=True, font=self.fonts["mono"],
            relief="flat", borderwidth=0, padx=12, pady=10,
            bg=p["code_bg"], fg=p["code_fg"], insertbackground=p["fg"],
            selectbackground=p["selection"], selectforeground=p["selection_fg"],
            insertwidth=2, tabs="    ",
        )
        evsb = ttk.Scrollbar(editor_inner, orient="vertical",
                             command=self.code_editor.yview)
        ehsb = ttk.Scrollbar(editor_inner, orient="horizontal",
                             command=self.code_editor.xview)
        self.code_editor.configure(yscrollcommand=evsb.set,
                                   xscrollcommand=ehsb.set)
        self.code_editor.grid(row=0, column=0, sticky="nsew")
        evsb.grid(row=0, column=1, sticky="ns")
        ehsb.grid(row=1, column=0, sticky="ew")
        editor_inner.rowconfigure(0, weight=1)
        editor_inner.columnconfigure(0, weight=1)

        self.code_editor.bind("<KeyRelease>", self._on_editor_key)
        self.code_editor.bind("<Tab>", self._on_editor_tab)

        # Output pane
        output_outer = ttk.Frame(paned, style="Surface.TFrame")
        paned.add(output_outer, weight=1)

        ttk.Label(output_outer, text="Terminal Output",
                  style="Header.TLabel").pack(fill="x", padx=8, pady=(6, 2))
        self.output_text = tk.Text(
            output_outer, wrap="word", font=self.fonts["mono"], height=8,
            relief="flat", borderwidth=0, padx=12, pady=8,
            bg=p["code_bg"], fg=p["code_fg"], insertbackground=p["fg"],
            selectbackground=p["selection"], selectforeground=p["selection_fg"],
            state="disabled",
        )
        self.output_text.pack(fill="both", expand=True, padx=6, pady=(0, 6))

    # ── Status bar ──────────────────────────────────────────────
    def _build_statusbar(self):
        bar = ttk.Frame(self.root, style="SurfaceAlt.TFrame")
        bar.pack(fill="x", side="bottom")
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(bar, textvariable=self.status_var,
                  style="Status.TLabel").pack(side="left", padx=12, pady=4)
        self.cell_status_var = tk.StringVar(value="A1")
        ttk.Label(bar, textvariable=self.cell_status_var,
                  style="Status.TLabel").pack(side="right", padx=12, pady=4)

    # ─────────────────────────────────────────────────────────────
    # Theming
    # ─────────────────────────────────────────────────────────────
    def _apply_theme(self):
        p = self.palette
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        self.root.configure(background=p["bg"])

        # Base widgets
        style.configure("TFrame", background=p["bg"])
        style.configure("Surface.TFrame", background=p["surface"])
        style.configure("SurfaceAlt.TFrame", background=p["surface_alt"])
        style.configure("TLabel", background=p["bg"], foreground=p["fg"],
                        font=self.fonts["base"])
        style.configure("Surface.TLabel", background=p["surface"], foreground=p["fg"])
        style.configure("Muted.TLabel", background=p["surface_alt"],
                        foreground=p["fg_muted"], font=self.fonts["small"])
        style.configure("Fx.TLabel", background=p["surface_alt"],
                        foreground=p["fg_muted"], font=self.fonts["bold"])
        style.configure("Header.TLabel", background=p["surface_alt"],
                        foreground=p["fg"], font=self.fonts["header"])
        style.configure("Status.TLabel", background=p["surface_alt"],
                        foreground=p["fg_muted"], font=self.fonts["small"])

        # Buttons
        style.configure(
            "TButton", background=p["surface_alt"], foreground=p["fg"],
            bordercolor=p["border"], focuscolor=p["accent"],
            font=self.fonts["base"], padding=(10, 5), relief="flat",
        )
        style.map(
            "TButton",
            background=[("active", p["accent"]), ("pressed", p["accent_hover"])],
            foreground=[("active", p["accent_fg"]), ("pressed", p["accent_fg"])],
        )

        style.configure("Toolbar.TButton", background=p["surface_alt"],
                        foreground=p["fg"], borderwidth=0, relief="flat",
                        padding=(9, 4), font=self.fonts["base"])
        style.map("Toolbar.TButton",
                  background=[("active", p["accent"]), ("pressed", p["accent_hover"])],
                  foreground=[("active", p["accent_fg"]),
                              ("pressed", p["accent_fg"])])

        style.configure("Accent.TButton", background=p["accent"],
                        foreground=p["accent_fg"], font=self.fonts["bold"],
                        padding=(14, 6), borderwidth=0)
        style.map("Accent.TButton",
                  background=[("active", p["accent_hover"])])

        style.configure("Accent.Toolbar.TButton", background=p["accent"],
                        foreground=p["accent_fg"], font=self.fonts["bold"],
                        padding=(10, 4), borderwidth=0)
        style.map("Accent.Toolbar.TButton",
                  background=[("active", p["accent_hover"])])

        style.configure("SheetTab.TButton", background=p["tab_inactive"],
                        foreground=p["fg"], padding=(14, 4),
                        font=self.fonts["base"], borderwidth=0)
        style.map("SheetTab.TButton",
                  background=[("active", p["accent"])],
                  foreground=[("active", p["accent_fg"])])

        style.configure("SheetTabSelected.TButton", background=p["tab_active"],
                        foreground=p["accent"], padding=(14, 4),
                        font=self.fonts["bold"], borderwidth=0)
        style.map("SheetTabSelected.TButton",
                  background=[("active", p["accent"])],
                  foreground=[("active", p["accent_fg"])])

        # Entries
        style.configure("TEntry", fieldbackground=p["surface"],
                        foreground=p["fg"], bordercolor=p["border"],
                        insertcolor=p["fg"],
                        selectbackground=p["selection"],
                        selectforeground=p["selection_fg"],
                        padding=(6, 3))
        style.map("TEntry", bordercolor=[("focus", p["accent"])])

        # Comboboxes
        style.configure("TCombobox", fieldbackground=p["surface"],
                        background=p["surface_alt"], foreground=p["fg"],
                        arrowcolor=p["fg_muted"], bordercolor=p["border"],
                        selectbackground=p["selection"],
                        selectforeground=p["selection_fg"],
                        padding=(6, 3))
        style.map("TCombobox",
                  fieldbackground=[("readonly", p["surface"])],
                  bordercolor=[("focus", p["accent"])])
        style.configure("NameBox.TCombobox", font=self.fonts["mono"])

        # Notebook
        style.configure("TNotebook", background=p["bg"], borderwidth=0,
                        tabmargins=(6, 6, 6, 0))
        style.configure("TNotebook.Tab", background=p["surface_alt"],
                        foreground=p["fg_muted"], padding=(18, 7),
                        font=self.fonts["base"], borderwidth=0)
        style.map(
            "TNotebook.Tab",
            background=[("selected", p["surface"]), ("active", p["accent"])],
            foreground=[("selected", p["accent"]), ("active", p["accent_fg"])],
        )

        # Treeview
        style.configure("Treeview", background=p["surface"],
                        fieldbackground=p["surface"], foreground=p["fg"],
                        rowheight=24, font=self.fonts["base"],
                        bordercolor=p["border"], borderwidth=1)
        style.configure("Treeview.Heading", background=p["grid_header"],
                        foreground=p["fg"], font=self.fonts["bold"],
                        relief="flat", borderwidth=0, padding=(6, 5))
        style.map("Treeview.Heading",
                  background=[("active", p["accent"])],
                  foreground=[("active", p["accent_fg"])])
        style.map("Treeview",
                  background=[("selected", p["selection"])],
                  foreground=[("selected", p["selection_fg"])])

        style.configure("TSeparator", background=p["border"])
        style.configure("TScrollbar", background=p["surface_alt"],
                        troughcolor=p["bg"], bordercolor=p["border"],
                        arrowcolor=p["fg_muted"])

        # Menus
        for m in self._menus:
            try:
                m.configure(bg=p["surface_alt"] if m is self.menubar else p["surface"],
                            fg=p["fg"],
                            activebackground=p["accent"],
                            activeforeground=p["accent_fg"])
            except tk.TclError:
                pass

        # Code editor & output
        if self.code_editor:
            self.code_editor.configure(
                bg=p["code_bg"], fg=p["code_fg"], insertbackground=p["fg"],
                selectbackground=p["selection"],
                selectforeground=p["selection_fg"])
            self.code_editor.tag_configure("kw", foreground=p["kw"])
            self.code_editor.tag_configure("str", foreground=p["str"])
            self.code_editor.tag_configure("com", foreground=p["com"])
            self.code_editor.tag_configure("num", foreground=p["num"])

        if self.output_text:
            self.output_text.configure(
                bg=p["code_bg"], fg=p["code_fg"], insertbackground=p["fg"],
                selectbackground=p["selection"],
                selectforeground=p["selection_fg"])
            self.output_text.tag_configure("err", foreground=p["err"])
            self.output_text.tag_configure("muted", foreground=p["fg_muted"])

        # Re-highlight code
        if self.code_editor:
            text = self.code_editor.get("1.0", "end-1c")
            self._highlight(text, self.lang_var.get().lower())

    def _set_theme(self, theme):
        if theme not in PALETTES:
            return
        self.settings["theme"] = theme
        self.palette = PALETTES[theme]
        save_settings(self.settings)
        self._apply_theme()
        self.status_var.set(f"{theme.capitalize()} theme applied")

    # ─────────────────────────────────────────────────────────────
    # Spreadsheet model helpers
    # ─────────────────────────────────────────────────────────────
    @property
    def _sheet(self):
        return self.sheets[self.current_sheet]

    def get_raw(self, ref):
        return self._sheet["cells"].get(ref, "")

    def set_raw(self, ref, value):
        if value == "":
            self._sheet["cells"].pop(ref, None)
        else:
            self._sheet["cells"][ref] = value

    def get_numeric(self, ref, visiting=None):
        raw = self.get_raw(ref)
        if raw == "" or raw is None:
            return None
        val = self.get_value(ref, visiting)
        if isinstance(val, (int, float)):
            return float(val)
        if isinstance(val, str):
            if val in ("#ERR", "#CIRC"):
                return None
            try:
                return float(val)
            except ValueError:
                return None
        return None

    def get_value(self, ref, visiting=None):
        if visiting is None:
            visiting = set()
        if ref in visiting:
            return "#CIRC"
        raw = self.get_raw(ref)
        if not isinstance(raw, str):
            return raw
        if raw.startswith("="):
            visiting.add(ref)
            try:
                return self.evaluate(raw[1:], visiting)
            except ZeroDivisionError:
                return "#ERR"
            except Exception:
                return "#ERR"
            finally:
                visiting.discard(ref)
        # Try to interpret as number for arithmetic use
        try:
            return float(raw)
        except (ValueError, TypeError):
            return raw

    def evaluate(self, expr, visiting):
        func_re = re.compile(
            r"\b(SUM|AVG|AVERAGE|MIN|MAX|COUNT|ROUND)\s*\(([^()]*)\)", re.I)

        def numeric_vals(args):
            vals = []
            for part in args.split(","):
                part = part.strip()
                if ":" in part:
                    for r in parse_range(part):
                        v = self.get_numeric(r, visiting)
                        if v is not None:
                            vals.append(v)
                elif re.match(r"^[A-Z]+\d+$", part):
                    v = self.get_numeric(part, visiting)
                    if v is not None:
                        vals.append(v)
                else:
                    try:
                        vals.append(float(part))
                    except ValueError:
                        pass
            return vals

        def replace_func(m):
            fn = m.group(1).upper()
            args = m.group(2)
            vals = numeric_vals(args)
            if fn == "SUM":
                return str(sum(vals))
            if fn in ("AVG", "AVERAGE"):
                return str(sum(vals) / len(vals)) if vals else "0"
            if fn == "MIN":
                return str(min(vals)) if vals else "0"
            if fn == "MAX":
                return str(max(vals)) if vals else "0"
            if fn == "COUNT":
                return str(len(vals))
            if fn == "ROUND":
                if len(vals) >= 2:
                    return str(round(vals[0], int(vals[1])))
                return str(round(vals[0])) if vals else "0"
            return "0"

        prev = None
        while prev != expr:
            prev = expr
            expr = func_re.sub(replace_func, expr)

        def replace_cell(m):
            v = self.get_numeric(m.group(0), visiting)
            return repr(v) if v is not None else "0"

        expr = re.sub(r"\b([A-Z]+\d+)\b", replace_cell, expr)

        allowed = {"__builtins__": {}}
        result = eval(expr, allowed, {})
        return result

    # ─────────────────────────────────────────────────────────────
    # Display / formatting
    # ─────────────────────────────────────────────────────────────
    def _format_value(self, val, fmt):
        if val is None:
            return ""
        if isinstance(val, str) and val.startswith("#"):
            return val
        if fmt:
            try:
                num = float(val)
            except (TypeError, ValueError):
                return str(val)
            if fmt == "currency":
                return f"${num:,.2f}"
            if fmt == "percent":
                return f"{num * 100:.2f}%"
            if fmt == "decimal":
                return f"{num:,.2f}"
        if isinstance(val, float):
            if val == int(val):
                return str(int(val))
            return f"{val:g}"
        return str(val)

    def _get_display(self, ref):
        raw = self.get_raw(ref)
        if raw == "":
            return ""
        val = self.get_value(ref)
        fmt = self._sheet["formats"].get(ref)
        return self._format_value(val, fmt)

    # ─────────────────────────────────────────────────────────────
    # Grid refresh
    # ─────────────────────────────────────────────────────────────
    def refresh_grid(self):
        if not self.grid:
            return
        selection = self.grid.selection()
        children = self.grid.get_children()
        for iid in children:
            self.grid.delete(iid)
        for r in ROWS:
            values = [self._get_display(col + str(r)) for col in COLS]
            self.grid.insert("", "end", iid=str(r), text=str(r), values=values)
        if selection:
            valid = [s for s in selection if s in {str(r) for r in ROWS}]
            if valid:
                self.grid.selection_set(valid)
        self._update_name_and_formula()

    def _update_name_and_formula(self):
        self.name_box_var.set(self.current_cell)
        self.formula_var.set(self.get_raw(self.current_cell))
        if hasattr(self, "cell_status_var"):
            self.cell_status_var.set(self.current_cell)

    # ─────────────────────────────────────────────────────────────
    # Grid events
    # ─────────────────────────────────────────────────────────────
    def _on_grid_click(self, event):
        row_id = self.grid.identify_row(event.y)
        col_id = self.grid.identify_column(event.x)
        if not row_id or not col_id or col_id == "#0":
            return
        try:
            idx = int(col_id[1:]) - 1
        except (ValueError, IndexError):
            return
        if 0 <= idx < len(COLS):
            self.current_cell = COLS[idx] + row_id

    def _on_grid_select(self, event):
        sel = self.grid.selection()
        if not sel:
            return
        row_id = sel[0]
        current_row = re.sub(r"[A-Z]+", "", self.current_cell) or "1"
        current_col = re.sub(r"\d+", "", self.current_cell) or "A"
        if current_row != row_id:
            self.current_cell = current_col + row_id
        self._update_name_and_formula()

    def _on_grid_double_click(self, event):
        row_id = self.grid.identify_row(event.y)
        col_id = self.grid.identify_column(event.x)
        if not row_id or not col_id or col_id == "#0":
            return
        try:
            idx = int(col_id[1:]) - 1
        except (ValueError, IndexError):
            return
        if idx < 0 or idx >= len(COLS):
            return
        self.current_cell = COLS[idx] + row_id
        self._start_cell_edit(row_id, col_id, self.current_cell)

    def _start_cell_edit(self, row_id, col_id, ref):
        if self._active_edit:
            self._active_edit.destroy()
            self._active_edit = None
        bbox = self.grid.bbox(row_id, col_id)
        if not bbox:
            return
        x, y, w, h = bbox
        p = self.palette
        entry = tk.Entry(
            self.grid, font=self.fonts["base"],
            bg=p["surface"], fg=p["fg"], insertbackground=p["fg"],
            selectbackground=p["selection"], selectforeground=p["selection_fg"],
            relief="solid", borderwidth=1, highlightthickness=1,
            highlightbackground=p["accent"], highlightcolor=p["accent"],
        )
        entry.insert(0, self.get_raw(ref))
        entry.select_range(0, "end")
        entry.place(x=x, y=y, width=w, height=h)
        entry.focus_set()
        self._active_edit = entry

        def commit(_=None):
            if self._active_edit is not entry:
                return
            self.set_raw(ref, entry.get())
            self._active_edit = None
            entry.destroy()
            self.refresh_grid()

        def cancel(_=None):
            if self._active_edit is entry:
                self._active_edit = None
                entry.destroy()
            elif self._active_edit is not None and self._active_edit is not entry:
                pass

        entry.bind("<Return>", commit)
        entry.bind("<KP_Enter>", commit)
        entry.bind("<FocusOut>", commit)
        entry.bind("<Escape>", lambda e: (entry.destroy(),
                                          setattr(self, "_active_edit", None)))

    # ─────────────────────────────────────────────────────────────
    # Formula / name box
    # ─────────────────────────────────────────────────────────────
    def _on_name_box_enter(self, event=None):
        ref = self.name_box_var.get().strip().upper()
        m = re.match(r"^([A-P])(\d{1,2})$", ref)
        if not m:
            return
        row = int(m.group(2))
        if row < 1 or row > NUM_ROWS:
            return
        self.current_cell = ref
        self.grid.selection_set(str(row))
        self.grid.see(str(row))
        self._update_name_and_formula()

    def _on_formula_enter(self, event=None):
        ref = self.current_cell
        self.set_raw(ref, self.formula_var.get())
        self.refresh_grid()
        self.grid.focus_set()

    # ─────────────────────────────────────────────────────────────
    # Sheet tabs
    # ─────────────────────────────────────────────────────────────
    def _refresh_sheet_tabs(self):
        for child in self.sheet_tab_frame.winfo_children():
            child.destroy()
        for name in self.sheets.keys():
            sel = name == self.current_sheet
            btn = ttk.Button(
                self.sheet_tab_frame, text=f" {name} ",
                style=("SheetTabSelected.TButton" if sel else "SheetTab.TButton"),
                command=lambda n=name: self._switch_sheet(n),
            )
            btn.pack(side="left", padx=(6, 2), pady=4)
        ttk.Button(self.sheet_tab_frame, text="+", width=3,
                   command=self._add_sheet).pack(side="left", padx=(2, 6), pady=4)

    def _switch_sheet(self, name):
        if name not in self.sheets:
            return
        self.current_sheet = name
        self._refresh_sheet_tabs()
        self.refresh_grid()

    def _add_sheet(self):
        i = 2
        while f"Sheet{i}" in self.sheets:
            i += 1
        name = f"Sheet{i}"
        self.sheets[name] = {"cells": {}, "formats": {}}
        self._switch_sheet(name)

    def _rename_sheet(self):
        from tkinter import simpledialog
        new = simpledialog.askstring(
            "Rename Sheet", "New name:",
            initialvalue=self.current_sheet, parent=self.root)
        if not new:
            return
        new = new.strip()
        if not new or new in self.sheets:
            return
        self.sheets[new] = self.sheets.pop(self.current_sheet)
        self.current_sheet = new
        self._refresh_sheet_tabs()

    def _delete_sheet(self):
        if len(self.sheets) <= 1:
            messagebox.showinfo("Delete Sheet", "Cannot delete the last sheet.")
            return
        if not messagebox.askyesno(
                "Delete Sheet", f"Delete sheet '{self.current_sheet}'?"):
            return
        del self.sheets[self.current_sheet]
        self.current_sheet = next(iter(self.sheets))
        self._refresh_sheet_tabs()
        self.refresh_grid()

    # ─────────────────────────────────────────────────────────────
    # Sort / clear / formats
    # ─────────────────────────────────────────────────────────────
    def _sort_column(self, ascending):
        col = re.sub(r"\d+", "", self.current_cell) or "A"
        if col not in COLS:
            return
        cells = self._sheet["cells"]
        fmts = self._sheet["formats"]
        keys = []
        for r in ROWS:
            ref = col + str(r)
            raw = cells.get(ref, "")
            val = self.get_value(ref) if raw != "" else ""
            try:
                sort_key = (0, float(val))
            except (TypeError, ValueError):
                sort_key = (1, str(val))
            keys.append((r, sort_key))
        keys.sort(key=lambda x: x[1], reverse=not ascending)

        new_cells, new_fmts = {}, {}
        for new_idx, (old_row, _) in enumerate(keys):
            new_row = ROWS[new_idx]
            for c in COLS:
                old_ref, new_ref = c + str(old_row), c + str(new_row)
                if old_ref in cells:
                    new_cells[new_ref] = cells[old_ref]
                if old_ref in fmts:
                    new_fmts[new_ref] = fmts[old_ref]
        cells.clear()
        cells.update(new_cells)
        fmts.clear()
        fmts.update(new_fmts)
        self.refresh_grid()
        self.status_var.set(
            f"Sorted column {col} ({'ascending' if ascending else 'descending'})")

    def _clear_sheet(self):
        if not messagebox.askyesno(
                "Clear Sheet", f"Clear all cells in '{self.current_sheet}'?"):
            return
        self._sheet["cells"].clear()
        self._sheet["formats"].clear()
        self.refresh_grid()

    def _apply_format(self, fmt):
        self._sheet["formats"][self.current_cell] = fmt
        if fmt is None:
            self._sheet["formats"].pop(self.current_cell, None)
        self.refresh_grid()

    def _insert_function(self, fn):
        cur = self.formula_var.get()
        if not cur.startswith("="):
            cur = "=" + cur
        self.formula_var.set(cur + f"{fn}(")
        self.formula_entry.focus_set()
        self.formula_entry.icursor("end")

    # ─────────────────────────────────────────────────────────────
    # Code editor events
    # ─────────────────────────────────────────────────────────────
    def _on_tab_changed(self, event=None):
        try:
            idx = self.notebook.index("current")
        except tk.TclError:
            return
        self.settings["workspace"] = "calc" if idx == 0 else "code"
        save_settings(self.settings)

    def _on_editor_key(self, event=None):
        if self._highlight_job:
            self.root.after_cancel(self._highlight_job)
        self._highlight_job = self.root.after(150, self._do_highlight)

        if self._outline_job:
            self.root.after_cancel(self._outline_job)
        self._outline_job = self.root.after(400, self._update_outline)

    def _do_highlight(self):
        self._highlight_job = None
        if not self.code_editor:
            return
        text = self.code_editor.get("1.0", "end-1c")
        self._highlight(text, self.lang_var.get().lower())

    def _highlight(self, text, language):
        if not self.code_editor:
            return
        for tag in ("kw", "str", "com", "num"):
            self.code_editor.tag_remove(tag, "1.0", "end")

        keywords = PY_KEYWORDS if language == "python" else JS_KEYWORDS
        comment_char = "#" if language == "python" else "//"

        # Comments (line-based; simplistic but effective for typical code)
        for line_num, line in enumerate(text.split("\n"), 1):
            in_str = None
            idx = -1
            i = 0
            while i < len(line):
                ch = line[i]
                if in_str:
                    if ch == in_str and (i == 0 or line[i - 1] != "\\"):
                        in_str = None
                else:
                    if ch in ("'", '"'):
                        in_str = ch
                    elif line.startswith(comment_char, i):
                        idx = i
                        break
                i += 1
            if idx >= 0:
                self.code_editor.tag_add(
                    "com", f"{line_num}.{idx}", f"{line_num}.{len(line)}")

        # Strings
        for m in re.finditer(r'"[^"\n]*"|\'[^\'\n]*\'', text):
            start = f"1.0+{m.start()}c"
            if "com" not in self.code_editor.tag_names(start):
                end = f"1.0+{m.end()}c"
                self.code_editor.tag_add("str", start, end)

        # Keywords
        for m in re.finditer(r"\b[A-Za-z_]\w*\b", text):
            if m.group(0) in keywords:
                start = f"1.0+{m.start()}c"
                tags = self.code_editor.tag_names(start)
                if "com" not in tags and "str" not in tags:
                    end = f"1.0+{m.end()}c"
                    self.code_editor.tag_add("kw", start, end)

        # Numbers
        for m in re.finditer(r"\b\d+(?:\.\d+)?\b", text):
            start = f"1.0+{m.start()}c"
            tags = self.code_editor.tag_names(start)
            if "com" not in tags and "str" not in tags:
                end = f"1.0+{m.end()}c"
                self.code_editor.tag_add("num", start, end)

    def _on_editor_tab(self, event=None):
        if self.settings.get("autocomplete", True):
            pos = self.code_editor.index("insert")
            line, col = pos.split(".")
            col = int(col)
            line_text = self.code_editor.get(f"{line}.0", pos)
            m = re.search(r"(\w+)$", line_text)
            if m:
                word = m.group(1)
                lang = self.lang_var.get().lower()
                snippets = PY_SNIPPETS if lang == "python" else JS_SNIPPETS
                if word in snippets:
                    start = f"{line}.{col - len(word)}"
                    self.code_editor.delete(start, pos)
                    self.code_editor.insert(start, snippets[word])
                    return "break"
        # Default: insert spaces
        n = self.settings.get("indent_spaces", 4)
        self.code_editor.insert("insert", " " * n)
        return "break"

    def _on_language_change(self, event=None):
        old = self.settings.get("language", "python")
        self._save_workspace_text(old)
        new = self.lang_var.get().lower()
        self.settings["language"] = new
        save_settings(self.settings)
        self._load_workspace_text()
        self._update_outline()

    def _toggle_language(self):
        new = "javascript" if self.lang_var.get().lower() == "python" else "python"
        self.lang_var.set(new.capitalize())
        self._on_language_change()

    def _load_workspace_text(self):
        lang = self.settings.get("language", "python")
        text = self.settings.get(f"code_{lang}")
        if not isinstance(text, str):
            text = SAMPLE_CODE.get(lang, "")
        self.code_editor.delete("1.0", "end")
        self.code_editor.insert("1.0", text)
        self._do_highlight()
        self._update_outline()

    def _save_workspace_text(self, lang):
        if not self.code_editor:
            return
        text = self.code_editor.get("1.0", "end-1c")
        self.settings[f"code_{lang}"] = text

    # ─────────────────────────────────────────────────────────────
    # Outline
    # ─────────────────────────────────────────────────────────────
    def _update_outline(self):
        self._outline_job = None
        if not self.outline or not self.code_editor:
            return
        for item in self.outline.get_children():
            self.outline.delete(item)
        text = self.code_editor.get("1.0", "end-1c")
        lang = self.lang_var.get().lower()

        if lang == "python":
            pattern = re.compile(r"^(\s*)(def|class)\s+(\w+)", re.M)
            for m in pattern.finditer(text):
                kind = m.group(2)
                name = m.group(3)
                line = text[:m.start()].count("\n") + 1
                self.outline.insert(
                    "", "end", text=f"{kind} {name}",
                    iid=f"L{line}", tags=(kind,))
        else:
            pattern = re.compile(
                r"^(\s*)(?:function\s+(\w+)|(?:const|let|var)\s+(\w+)\s*=\s*"
                r"(?:async\s+)?(?:function|\()|class\s+(\w+))", re.M)
            for m in pattern.finditer(text):
                name = m.group(2) or m.group(3) or m.group(4) or "?"
                line = text[:m.start()].count("\n") + 1
                kind = "class" if m.group(4) else (
                    "fn" if m.group(2) else "var")
                self.outline.insert(
                    "", "end", text=f"{kind} {name}", iid=f"L{line}")

        if not self.outline.get_children():
            self.outline.insert("", "end", text="(no symbols)",
                                iid="__empty__")

    def _on_outline_select(self, event=None):
        sel = self.outline.selection()
        if not sel or sel[0] == "__empty__":
            return
        try:
            line = sel[0][1:]
        except Exception:
            return
        self.code_editor.mark_set("insert", f"{line}.0")
        self.code_editor.see(f"{line}.0")
        self.code_editor.focus_set()

    # ─────────────────────────────────────────────────────────────
    # Code execution
    # ─────────────────────────────────────────────────────────────
    def _run_code(self):
        code = self.code_editor.get("1.0", "end-1c")
        if not code.strip():
            self._append_output("Nothing to run.\n", "muted")
            return
        lang = self.settings.get("language", "python")
        ext = ".py" if lang == "python" else ".js"
        cmd = ["python3"] if lang == "python" else ["node"]

        self._append_output(f"▶ Running {lang}…\n", "muted")
        self.status_var.set(f"Running {lang}…")

        def worker():
            tmp = None
            try:
                with tempfile.NamedTemporaryFile(
                        "w", suffix=ext, delete=False) as f:
                    f.write(code)
                    tmp = f.name
                try:
                    result = subprocess.run(
                        cmd + [tmp], capture_output=True, text=True, timeout=20)
                    stdout, stderr, rc = result.stdout, result.stderr, result.returncode
                except FileNotFoundError:
                    stdout, stderr, rc = "", (
                        f"{cmd[0]} not found. Please install it.\n"), -1
                except subprocess.TimeoutExpired:
                    stdout, stderr, rc = "", "Execution timed out (20s).\n", -1
                self.root.after(
                    0, lambda: self._handle_run_result(stdout, stderr, rc))
            except Exception as e:
                self.root.after(
                    0, lambda: self._append_output(f"Error: {e}\n", "err"))
            finally:
                if tmp:
                    try:
                        os.unlink(tmp)
                    except OSError:
                        pass

        threading.Thread(target=worker, daemon=True).start()

    def _handle_run_result(self, stdout, stderr, rc):
        if stdout:
            self._append_output(stdout)
        if stderr:
            self._append_output(stderr, "err")
        self._append_output(f"\n[Exited with code {rc}]\n\n", "muted")
        self.status_var.set(f"Finished (exit code {rc})")

    def _append_output(self, text, tag=None):
        self.output_text.configure(state="normal")
        if tag:
            self.output_text.insert("end", text, tag)
        else:
            self.output_text.insert("end", text)
        self.output_text.see("end")
        self.output_text.configure(state="disabled")

    def _clear_output(self):
        self.output_text.configure(state="normal")
        self.output_text.delete("1.0", "end")
        self.output_text.configure(state="disabled")

    # ─────────────────────────────────────────────────────────────
    # File operations
    # ─────────────────────────────────────────────────────────────
    def _new_file(self):
        if not messagebox.askyesno(
                "New File", "Clear current spreadsheet?"):
            return
        self.sheets = {DEFAULT_SHEET: {"cells": {}, "formats": {}}}
        self.current_sheet = DEFAULT_SHEET
        self.current_cell = "A1"
        self.current_file = None
        self._refresh_sheet_tabs()
        self.refresh_grid()
        self.status_var.set("New file created")

    def _open_file(self):
        path = filedialog.askopenfilename(
            title="Open MiniOffice file",
            filetypes=[("MiniOffice File", "*.moef"),
                       ("JSON", "*.json"), ("All files", "*.*")])
        if not path:
            return
        try:
            with open(path) as f:
                data = json.load(f)
            sheets = data.get("sheets") or {}
            if not sheets:
                raise ValueError("No sheets in file")
            # Ensure each sheet has the right shape
            cleaned = {}
            for name, sd in sheets.items():
                if isinstance(sd, dict) and "cells" in sd:
                    cleaned[name] = {
                        "cells": sd.get("cells", {}),
                        "formats": sd.get("formats", {}),
                    }
                else:
                    cleaned[name] = {"cells": sd or {}, "formats": {}}
            self.sheets = cleaned
            cur = data.get("current_sheet")
            self.current_sheet = cur if cur in self.sheets else next(iter(self.sheets))
            self.current_file = path
            self._refresh_sheet_tabs()
            self.refresh_grid()
            self.status_var.set(f"Opened {os.path.basename(path)}")
        except Exception as e:
            messagebox.showerror("Open Error", str(e))

    def _save_file(self):
        if self.current_file:
            self._write_file(self.current_file)
        else:
            self._save_file_as()

    def _save_file_as(self):
        path = filedialog.asksaveasfilename(
            title="Save MiniOffice file", defaultextension=".moef",
            filetypes=[("MiniOffice File", "*.moef"), ("All files", "*.*")])
        if path:
            self._write_file(path)

    def _write_file(self, path):
        try:
            with open(path, "w") as f:
                json.dump({
                    "version": APP_VERSION,
                    "sheets": self.sheets,
                    "current_sheet": self.current_sheet,
                }, f, indent=2)
            self.current_file = path
            self.status_var.set(f"Saved {os.path.basename(path)}")
        except Exception as e:
            messagebox.showerror("Save Error", str(e))

    def _export_csv(self):
        path = filedialog.asksaveasfilename(
            title="Export CSV", defaultextension=".csv",
            filetypes=[("CSV", "*.csv"), ("All files", "*.*")])
        if not path:
            return
        try:
            import csv
            with open(path, "w", newline="") as f:
                writer = csv.writer(f)
                for r in ROWS:
                    writer.writerow([self._get_display(c + str(r)) for c in COLS])
            self.status_var.set(f"Exported {os.path.basename(path)}")
        except Exception as e:
            messagebox.showerror("Export Error", str(e))

    # ─────────────────────────────────────────────────────────────
    # Edit / view helpers
    # ─────────────────────────────────────────────────────────────
    def _toolbar_undo(self):
        focus = self.root.focus_get()
        if focus is self.code_editor:
            try:
                self.code_editor.edit_undo()
            except tk.TclError:
                pass
        elif self._active_edit:
            try:
                self._active_edit.edit_undo()
            except tk.TclError:
                pass
        else:
            self.status_var.set("Nothing to undo")

    def _toolbar_redo(self):
        focus = self.root.focus_get()
        if focus is self.code_editor:
            try:
                self.code_editor.edit_redo()
            except tk.TclError:
                pass
        else:
            self.status_var.set("Nothing to redo")

    def _focus_event(self, evt):
        focus = self.root.focus_get()
        if focus:
            try:
                focus.event_generate(evt)
            except tk.TclError:
                pass

    def _select_all(self):
        focus = self.root.focus_get()
        if isinstance(focus, tk.Text):
            focus.tag_add("sel", "1.0", "end-1c")
        elif isinstance(focus, tk.Entry):
            focus.select_range(0, "end")

    def _change_font(self, delta):
        self.settings["font_size"] = max(
            7, min(24, self.settings["font_size"] + delta))
        self._build_fonts()
        self._apply_theme()
        save_settings(self.settings)
        self.status_var.set(f"Font size: {self.settings['font_size']}")

    def _reset_font(self):
        self.settings["font_size"] = DEFAULT_SETTINGS["font_size"]
        self._build_fonts()
        self._apply_theme()
        save_settings(self.settings)

    # ─────────────────────────────────────────────────────────────
    # Settings dialog
    # ─────────────────────────────────────────────────────────────
    def _open_settings(self):
        win = tk.Toplevel(self.root)
        win.title("MiniOffice Settings")
        win.transient(self.root)
        win.grab_set()
        p = self.palette
        win.configure(bg=p["bg"])
        win.geometry("420x460")

        frm = ttk.Frame(win, padding=18)
        frm.pack(fill="both", expand=True)

        row = 0

        def label(text):
            ttk.Label(frm, text=text).grid(
                row=row, column=0, sticky="w", pady=(6, 0), padx=(0, 12))

        def nextrow():
            nonlocal row
            row += 1

        label("Theme")
        theme_var = tk.StringVar(value=self.settings["theme"])
        ttk.Combobox(frm, textvariable=theme_var, values=["light", "dark"],
                     state="readonly", width=18).grid(
            row=row, column=1, sticky="ew", pady=(6, 0))
        nextrow()

        label("UI font family")
        font_var = tk.StringVar(value=self.settings["font_family"])
        ttk.Combobox(
            frm, textvariable=font_var,
            values=["Noto Sans", "DejaVu Sans", "Liberation Sans", "Arial"],
            width=18).grid(row=row, column=1, sticky="ew", pady=(6, 0))
        nextrow()

        label("UI font size")
        font_size_var = tk.IntVar(value=self.settings["font_size"])
        ttk.Spinbox(frm, from_=7, to=24, textvariable=font_size_var,
                    width=8).grid(row=row, column=1, sticky="w", pady=(6, 0))
        nextrow()

        label("Code font family")
        mono_var = tk.StringVar(value=self.settings["mono_font_family"])
        ttk.Combobox(
            frm, textvariable=mono_var,
            values=["DejaVu Sans Mono", "Noto Sans Mono",
                    "Liberation Mono", "Courier New"],
            width=18).grid(row=row, column=1, sticky="ew", pady=(6, 0))
        nextrow()

        label("Code font size")
        mono_size_var = tk.IntVar(value=self.settings["mono_font_size"])
        ttk.Spinbox(frm, from_=7, to=26, textvariable=mono_size_var,
                    width=8).grid(row=row, column=1, sticky="w", pady=(6, 0))
        nextrow()

        label("Indent (spaces)")
        indent_var = tk.IntVar(value=self.settings["indent_spaces"])
        ttk.Spinbox(frm, from_=2, to=8, textvariable=indent_var,
                    width=8).grid(row=row, column=1, sticky="w", pady=(6, 0))
        nextrow()

        label("Autocomplete")
        auto_var = tk.BooleanVar(value=self.settings["autocomplete"])
        ttk.Checkbutton(frm, variable=auto_var).grid(
            row=row, column=1, sticky="w", pady=(6, 0))
        nextrow()

        frm.columnconfigure(1, weight=1)

        def apply_and_close():
            self.settings["theme"] = theme_var.get()
            self.settings["font_family"] = font_var.get()
            self.settings["font_size"] = int(font_size_var.get())
            self.settings["mono_font_family"] = mono_var.get()
            self.settings["mono_font_size"] = int(mono_size_var.get())
            self.settings["indent_spaces"] = int(indent_var.get())
            self.settings["autocomplete"] = bool(auto_var.get())
            save_settings(self.settings)
            self.palette = PALETTES[self.settings["theme"]]
            self._build_fonts()
            self._apply_theme()
            self.status_var.set("Settings saved")
            win.destroy()

        btns = ttk.Frame(frm)
        btns.grid(row=row + 1, column=0, columnspan=2, sticky="e", pady=(18, 0))
        ttk.Button(btns, text="Cancel", command=win.destroy).pack(
            side="right", padx=(6, 0))
        ttk.Button(btns, text="Save", style="Accent.TButton",
                   command=apply_and_close).pack(side="right")

    # ─────────────────────────────────────────────────────────────
    # Misc dialogs
    # ─────────────────────────────────────────────────────────────
    def _show_about(self):
        messagebox.showinfo(
            f"About {APP_NAME}",
            f"{APP_NAME} {APP_VERSION}\n\n"
            "A modern, LibreOffice-inspired productivity suite\n"
            "for Linux ARM64.\n\n"
            "Workspaces:\n"
            "  • Calc — spreadsheet grid with formulas\n"
            "  • Code — Python / JavaScript editor with runner\n\n"
            "Built with Python standard library (tkinter).",
            parent=self.root,
        )

    def _show_shortcuts(self):
        messagebox.showinfo(
            "Keyboard Shortcuts",
            "Global\n"
            "  Ctrl+N     New spreadsheet\n"
            "  Ctrl+O     Open file\n"
            "  Ctrl+S     Save file\n"
            "  Ctrl+R     Run code\n"
            "  Ctrl+1     Calc workspace\n"
            "  Ctrl+2     Code workspace\n\n"
            "Spreadsheet\n"
            "  Double-click cell  Edit cell\n"
            "  Enter              Commit edit\n"
            "  Esc                Cancel edit\n\n"
            "Code editor\n"
            "  Tab        Autocomplete / indent\n"
            "  Ctrl+Z     Undo\n"
            "  Ctrl+Shift+Z  Redo\n\n"
            "Snippets (Python): pr, im, def, cl, if, for, ret, try\n"
            "Snippets (JavaScript): fn, cl, if, for, ret, try, arrow, console",
            parent=self.root,
        )

    # ─────────────────────────────────────────────────────────────
    # Close
    # ─────────────────────────────────────────────────────────────
    def _on_close(self):
        self._save_workspace_text(self.settings.get("language", "python"))
        save_settings(self.settings)
        self.root.destroy()


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────


def main():
    root = tk.Tk()
    # High-DPI aware
    try:
        root.tk.call("tk", "scaling", 1.3)
    except tk.TclError:
        pass
    MiniOfficeApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
