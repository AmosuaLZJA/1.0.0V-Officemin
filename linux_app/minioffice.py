#!/usr/bin/env python3
import datetime
import json
import os
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, simpledialog

CONFIG_DIR = os.path.expanduser("~/.config/minioffice")
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")

COLS = 16
ROWS = 30


class MiniOfficeCalcLinux:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("MiniOffice Calc - Linux Edition")
        self.root.geometry("1040x660")

        self.settings = self.load_settings()
        self.current_file = None
        self.workspace_mode = self.settings.get("workspace_mode", "calc")  # "calc" or "code"
        self.lang = self.settings.get("lang", "Python")
        self.font_family = self.settings.get("font_family", "Liberation Sans")
        self.font_size = self.settings.get("font_size", 11)
        self.indent_spaces = self.settings.get("indent_spaces", 4)
        self.dark_theme = self.settings.get("dark_theme", False)
        self.show_grid_headers = self.settings.get("show_grid_headers", True)

        self.sheets = {"Sheet1": {}}
        self.sheet_order = ["Sheet1"]
        self.active_sheet = "Sheet1"
        self.selected_cell = (0, 0)  # (row, col)
        self.cell_entries = {}

        self.build_menubar()
        self.build_toolbars()
        self.build_formula_bar()
        self.build_main_workspace()
        self.build_sheet_bar()
        self.build_status_bar()

        self.apply_theme()
        self.refresh_grid()
        self.update_status()

    def load_settings(self):
        default = {
            "workspace_mode": "calc",
            "lang": "Python",
            "font_family": "Liberation Sans",
            "font_size": 11,
            "indent_spaces": 4,
            "dark_theme": False,
            "show_grid_headers": True,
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
                    inside = expr[4:-1].strip()
                    total = self._eval_range_sum(inside, visited)
                    val_str = f"{total:g}"
                elif expr.upper().startswith("AVG(") and expr.endswith(")"):
                    inside = expr[4:-1].strip()
                    vals = self._eval_range_values(inside, visited)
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
                            if (rr, cc) != (visited_last := list(visited)[-1]):
                                try:
                                    nums.append(float(self.eval_cell_display(rr, cc, set(visited))))
                                except ValueError:
                                    pass
            else:
                coord = self._parse_cell_coord(part)
                if coord:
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
    #  Menu Bar (LibreOffice style in English)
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

        insert_menu = tk.Menu(menubar, tearoff=0)
        insert_menu.add_command(label="Insert Date", command=lambda: self.insert_into_active(datetime.date.today().isoformat()))
        insert_menu.add_command(label="Insert Date & Time", command=self.insert_datetime)
        insert_menu.add_command(label="Insert SUM Formula", command=lambda: self.set_active_value("=SUM(A1:A5)"))
        menubar.add_cascade(label="Insert", menu=insert_menu)

        format_menu = tk.Menu(menubar, tearoff=0)
        format_menu.add_command(label="Bold", command=self.toggle_bold)
        format_menu.add_command(label="Italic", command=self.toggle_italic)
        format_menu.add_command(label="Underline", command=self.toggle_underline)
        format_menu.add_separator()
        format_menu.add_command(label="Align Left", command=lambda: self.set_align("w"))
        format_menu.add_command(label="Align Center", command=lambda: self.set_align("center"))
        format_menu.add_command(label="Align Right", command=lambda: self.set_align("e"))
        format_menu.add_separator()
        format_menu.add_command(label="Format as Currency ($)", command=lambda: self.set_num_fmt("currency"))
        format_menu.add_command(label="Format as Percent (%)", command=lambda: self.set_num_fmt("percent"))
        format_menu.add_command(label="Add Decimal (.00)", command=lambda: self.set_num_fmt("dec_add"))
        format_menu.add_command(label="Delete Decimal", command=lambda: self.set_num_fmt("dec_del"))
        menubar.add_cascade(label="Format", menu=format_menu)

        styles_menu = tk.Menu(menubar, tearoff=0)
        styles_menu.add_command(label="Header Style (Bold + Highlight)", command=self.apply_header_style)
        styles_menu.add_command(label="Reset Cell Style", command=self.reset_cell_style)
        menubar.add_cascade(label="Styles", menu=styles_menu)

        sheet_menu = tk.Menu(menubar, tearoff=0)
        sheet_menu.add_command(label="Add Sheet", command=self.add_sheet)
        sheet_menu.add_command(label="Rename Active Sheet", command=self.rename_sheet)
        menubar.add_cascade(label="Sheet", menu=sheet_menu)

        data_menu = tk.Menu(menubar, tearoff=0)
        data_menu.add_command(label="Sort Column A-Z", command=lambda: self.sort_selected_col(False))
        data_menu.add_command(label="Sort Column Z-A", command=lambda: self.sort_selected_col(True))
        menubar.add_cascade(label="Data", menu=data_menu)

        code_menu = tk.Menu(menubar, tearoff=0)
        code_menu.add_command(label="Switch to Code Editor", command=lambda: self.set_workspace_mode("code"))
        code_menu.add_command(label="Switch to Calc Sheet", command=lambda: self.set_workspace_mode("calc"))
        code_menu.add_command(label="Language: Python", command=lambda: self.set_lang("Python"))
        code_menu.add_command(label="Language: JavaScript", command=lambda: self.set_lang("JavaScript"))
        code_menu.add_command(label="Insert Code Template", command=self.insert_code_template)
        code_menu.add_command(label="Insert Indent", command=self.insert_indent)
        menubar.add_cascade(label="Code (PY/JS)", menu=code_menu)

        tools_menu = tk.Menu(menubar, tearoff=0)
        tools_menu.add_command(label="Preferences / Settings...", command=self.open_settings_dialog)
        tools_menu.add_command(label="Sheet Summary Stats", command=self.show_stats)
        menubar.add_cascade(label="Tools", menu=tools_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="About MiniOffice", command=self.show_about)
        menubar.add_cascade(label="Help", menu=help_menu)

        self.root.config(menu=menubar)

    # =====================================================
    #  Two Toolbars (Standard + Formatting)
    # =====================================================

    def build_toolbars(self):
        self.toolbar_top = tk.Frame(self.root, padx=4, pady=2)
        self.toolbar_top.pack(fill=tk.X)

        top_items = [
            ("New", self.new_file),
            ("Open", self.open_file),
            ("Save", self.save_file),
            ("|", None),
            ("Find", self.find_replace),
            ("Del", self.clear_cell),
            ("|", None),
            ("A+", lambda: self.change_font(1)),
            ("A-", lambda: self.change_font(-1)),
            ("|", None),
            ("Calc/Code", self.toggle_workspace_mode),
            ("PY/JS", self.cycle_lang),
            ("Template", self.insert_code_template),
            ("Indent", self.insert_indent),
            ("|", None),
            ("Settings", self.open_settings_dialog),
        ]
        for label, cmd in top_items:
            if label == "|":
                tk.Label(self.toolbar_top, text="|", fg="#94A3B8").pack(side=tk.LEFT, padx=3)
            else:
                tk.Button(self.toolbar_top, text=label, command=cmd, font=("Liberation Sans", 9), padx=5, pady=1).pack(
                    side=tk.LEFT, padx=1
                )

        self.toolbar_fmt = tk.Frame(self.root, padx=4, pady=2)
        self.toolbar_fmt.pack(fill=tk.X)

        self.font_var = tk.StringVar(value=self.font_family)
        font_menu = tk.OptionMenu(
            self.toolbar_fmt,
            self.font_var,
            "Liberation Sans",
            "DejaVu Sans",
            "DejaVu Sans Mono",
            command=self._on_font_family_change,
        )
        font_menu.config(font=("Liberation Sans", 9), pady=0)
        font_menu.pack(side=tk.LEFT, padx=2)

        self.size_var = tk.StringVar(value=str(self.font_size))
        size_menu = tk.OptionMenu(
            self.toolbar_fmt,
            self.size_var,
            "9", "10", "11", "12", "14", "16", "18", "22",
            command=self._on_font_size_change,
        )
        size_menu.config(font=("Liberation Sans", 9), pady=0)
        size_menu.pack(side=tk.LEFT, padx=2)

        fmt_items = [
            ("B", self.toggle_bold, ("Liberation Sans", 9, "bold")),
            ("I", self.toggle_italic, ("Liberation Sans", 9, "italic")),
            ("U", self.toggle_underline, ("Liberation Sans", 9, "underline")),
            ("|", None, None),
            ("FG", self.pick_fg_color, ("Liberation Sans", 9, "bold")),
            ("BG", self.pick_bg_color, ("Liberation Sans", 9, "bold")),
            ("|", None, None),
            ("Left", lambda: self.set_align("w"), ("Liberation Sans", 9)),
            ("Center", lambda: self.set_align("center"), ("Liberation Sans", 9)),
            ("Right", lambda: self.set_align("e"), ("Liberation Sans", 9)),
            ("|", None, None),
            ("$", lambda: self.set_num_fmt("currency"), ("Liberation Sans", 9, "bold")),
            ("%", lambda: self.set_num_fmt("percent"), ("Liberation Sans", 9, "bold")),
            (".00", lambda: self.set_num_fmt("dec_add"), ("Liberation Sans", 9)),
            (".0", lambda: self.set_num_fmt("dec_del"), ("Liberation Sans", 9)),
            ("|", None, None),
            ("A-Z", lambda: self.sort_selected_col(False), ("Liberation Sans", 9)),
            ("Z-A", lambda: self.sort_selected_col(True), ("Liberation Sans", 9)),
            ("Reset", self.reset_cell_style, ("Liberation Sans", 9)),
        ]
        for label, cmd, fnt in fmt_items:
            if label == "|":
                tk.Label(self.toolbar_fmt, text="|", fg="#94A3B8").pack(side=tk.LEFT, padx=3)
            else:
                tk.Button(self.toolbar_fmt, text=label, command=cmd, font=fnt, padx=5, pady=1).pack(
                    side=tk.LEFT, padx=1
                )

    # =====================================================
    #  Formula / Name Bar
    # =====================================================

    def build_formula_bar(self):
        self.formula_bar = tk.Frame(self.root, padx=4, pady=3)
        self.formula_bar.pack(fill=tk.X)

        self.name_box = tk.Entry(self.formula_bar, width=8, justify="center", font=("Liberation Sans", 10, "bold"))
        self.name_box.pack(side=tk.LEFT, padx=(0, 6))
        self.name_box.insert(0, "A1")
        self.name_box.bind("<Return>", self._on_name_box_enter)

        tk.Label(self.formula_bar, text="fx", font=("Liberation Sans", 10, "italic")).pack(side=tk.LEFT, padx=(0, 4))

        self.formula_entry = tk.Entry(self.formula_bar, font=("Liberation Sans", 10))
        self.formula_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.formula_entry.bind("<Return>", self._on_formula_enter)

    # =====================================================
    #  Main Workspace: Spreadsheet Grid + Code Mode (PY/JS)
    # =====================================================

    def build_main_workspace(self):
        self.workspace_container = tk.Frame(self.root)
        self.workspace_container.pack(fill=tk.BOTH, expand=True)

        # --- Calc Grid Frame ---
        self.calc_frame = tk.Frame(self.workspace_container)
        self.calc_frame.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(self.calc_frame, highlightthickness=0)
        v_scroll = tk.Scrollbar(self.calc_frame, orient=tk.VERTICAL, command=canvas.yview)
        h_scroll = tk.Scrollbar(self.calc_frame, orient=tk.HORIZONTAL, command=canvas.xview)
        canvas.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)

        v_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        h_scroll.pack(side=tk.BOTTOM, fill=tk.X)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        grid_inner = tk.Frame(canvas)
        canvas.create_window((0, 0), window=grid_inner, anchor="nw")
        grid_inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))

        # Top-left corner
        tk.Label(grid_inner, text="", width=5, relief=tk.RIDGE, bg="#E2E8F0").grid(row=0, column=0)

        # Column headers A..P
        for c in range(COLS):
            tk.Label(
                grid_inner,
                text=self.col_label(c),
                width=12,
                relief=tk.RIDGE,
                bg="#E2E8F0",
                fg="#0F172A",
                font=("Liberation Sans", 9, "bold"),
            ).grid(row=0, column=c + 1, sticky="nsew")

        # Rows 1..30
        for r in range(ROWS):
            tk.Label(
                grid_inner,
                text=str(r + 1),
                width=5,
                relief=tk.RIDGE,
                bg="#E2E8F0",
                fg="#0F172A",
                font=("Liberation Sans", 9, "bold"),
            ).grid(row=r + 1, column=0, sticky="nsew")

            for c in range(COLS):
                ent = tk.Entry(grid_inner, width=12, relief=tk.RIDGE, borderwidth=1)
                ent.grid(row=r + 1, column=c + 1, sticky="nsew")
                ent.bind("<FocusIn>", lambda _e, rr=r, cc=c: self.select_cell(rr, cc))
                ent.bind("<Return>", lambda _e, rr=r, cc=c: self._on_cell_return(rr, cc))
                self.cell_entries[(r, c)] = ent

        # --- Code Editor Frame (Python & JavaScript) ---
        self.code_frame = tk.Frame(self.workspace_container, padx=8, pady=6)

        code_header = tk.Frame(self.code_frame)
        code_header.pack(fill=tk.X, pady=(0, 4))

        self.code_lang_label = tk.Label(
            code_header,
            text=f"Code Mode — Language: {self.lang}",
            font=("Liberation Sans", 10, "bold"),
        )
        self.code_lang_label.pack(side=tk.LEFT)

        tk.Button(code_header, text="Switch to Python", command=lambda: self.set_lang("Python")).pack(side=tk.LEFT, padx=4)
        tk.Button(code_header, text="Switch to JavaScript", command=lambda: self.set_lang("JavaScript")).pack(side=tk.LEFT, padx=2)
        tk.Button(code_header, text="Insert Template", command=self.insert_code_template).pack(side=tk.LEFT, padx=2)
        tk.Button(code_header, text="Back to Calc", command=lambda: self.set_workspace_mode("calc")).pack(side=tk.RIGHT)

        self.code_text = tk.Text(self.code_frame, undo=True, wrap=tk.NONE, padx=12, pady=10)
        self.code_text.pack(fill=tk.BOTH, expand=True)
        self.code_text.bind("<KeyRelease>", lambda _e: self.update_status())

    # =====================================================
    #  Sheet Tabs + Status Bar
    # =====================================================

    def build_sheet_bar(self):
        self.sheet_bar = tk.Frame(self.root, padx=6, pady=2)
        self.sheet_bar.pack(fill=tk.X)
        self.rebuild_sheet_tabs()

    def rebuild_sheet_tabs(self):
        for w in self.sheet_bar.winfo_children():
            w.destroy()

        tk.Button(self.sheet_bar, text="+", width=3, command=self.add_sheet).pack(side=tk.LEFT, padx=(0, 6))
        for s_name in self.sheet_order:
            is_act = s_name == self.active_sheet
            btn = tk.Button(
                self.sheet_bar,
                text=s_name,
                relief=tk.SUNKEN if is_act else tk.RAISED,
                bg="#CBD5E1" if is_act else "#F1F5F9",
                fg="#0F172A",
                font=("Liberation Sans", 9, "bold" if is_act else "normal"),
                command=lambda name=s_name: self.switch_sheet(name),
            )
            btn.pack(side=tk.LEFT, padx=2)

    def build_status_bar(self):
        self.status_bar = tk.Label(self.root, anchor="w", padx=10, pady=4, font=("Liberation Sans", 9))
        self.status_bar.pack(fill=tk.X)

    # =====================================================
    #  Theme, Modes & Settings
    # =====================================================

    def apply_theme(self):
        bg = "#121826" if self.dark_theme else "#FFFFFF"
        fg = "#E2E8F0" if self.dark_theme else "#0F172A"
        bar_bg = "#1E293B" if self.dark_theme else "#E9EEF5"

        for fr in (self.toolbar_top, self.toolbar_fmt, self.formula_bar, self.sheet_bar):
            fr.configure(bg=bar_bg)
        self.status_bar.configure(bg=bar_bg, fg=fg)

        self.code_text.configure(
            bg=bg,
            fg=fg,
            insertbackground=fg,
            font=("DejaVu Sans Mono", self.font_size + 1),
        )

        if self.workspace_mode == "code":
            self.calc_frame.pack_forget()
            self.formula_bar.pack_forget()
            self.sheet_bar.pack_forget()
            self.code_frame.pack(fill=tk.BOTH, expand=True)
        else:
            self.code_frame.pack_forget()
            if not self.formula_bar.winfo_manager():
                self.formula_bar.pack(fill=tk.X, before=self.workspace_container)
            if not self.sheet_bar.winfo_manager():
                self.sheet_bar.pack(fill=tk.X, after=self.workspace_container)
            self.calc_frame.pack(fill=tk.BOTH, expand=True)

        self.code_lang_label.configure(text=f"Code Mode — Language: {self.lang}")
        self.refresh_grid()

        self.settings["workspace_mode"] = self.workspace_mode
        self.settings["lang"] = self.lang
        self.settings["font_family"] = self.font_family
        self.settings["font_size"] = self.font_size
        self.settings["indent_spaces"] = self.indent_spaces
        self.settings["dark_theme"] = self.dark_theme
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
        self.font_size = max(8, min(28, self.font_size + delta))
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

    def insert_indent(self):
        pad = " " * self.indent_spaces
        if self.workspace_mode == "code":
            self.code_text.insert(tk.INSERT, pad)
        else:
            self.insert_into_active(pad)

    def insert_code_template(self):
        self.set_workspace_mode("code")
        pad = " " * self.indent_spaces
        if self.lang == "Python":
            tpl = (
                f"def main():\n"
                f"{pad}print('Hello from MiniOffice Calc on Linux (Python)!')\n\n\n"
                f"if __name__ == '__main__':\n"
                f"{pad}main()\n"
            )
        else:
            tpl = (
                f"function main() {{\n"
                f"{pad}console.log('Hello from MiniOffice Calc on Linux (JavaScript)!');\n"
                f"}}\n\n"
                f"main();\n"
            )
        self.code_text.insert(tk.INSERT, tpl)
        self.update_status()

    def open_settings_dialog(self):
        win = tk.Toplevel(self.root)
        win.title("MiniOffice Preferences")
        win.geometry("380x320")
        win.transient(self.root)

        tk.Label(win, text="Preferences", font=("Liberation Sans", 12, "bold")).pack(pady=8)

        tk.Button(win, text=f"Workspace: {self.workspace_mode.upper()} (Toggle)", width=34, command=lambda: [self.toggle_workspace_mode(), win.destroy()]).pack(pady=3)
        tk.Button(win, text=f"Code Language: {self.lang} (Switch PY/JS)", width=34, command=lambda: [self.cycle_lang(), win.destroy()]).pack(pady=3)
        tk.Button(win, text=f"Theme: {'Dark' if self.dark_theme else 'Light'} (Toggle)", width=34, command=lambda: [self.toggle_theme(), win.destroy()]).pack(pady=3)
        tk.Button(win, text=f"Font Size: {self.font_size}pt (+1)", width=34, command=lambda: [self.change_font(1), win.destroy()]).pack(pady=3)
        tk.Button(win, text=f"Font Size: {self.font_size}pt (-1)", width=34, command=lambda: [self.change_font(-1), win.destroy()]).pack(pady=3)
        tk.Button(
            win,
            text=f"Code Indent: {self.indent_spaces} spaces (Toggle 2/4)",
            width=34,
            command=lambda: [setattr(self, "indent_spaces", 2 if self.indent_spaces == 4 else 4), self.apply_theme(), win.destroy()],
        ).pack(pady=3)

        tk.Button(win, text="Close", width=16, command=win.destroy).pack(pady=10)

    # =====================================================
    #  Cell Selection, Formatting & Data Operations
    # =====================================================

    def select_cell(self, r: int, c: int):
        self.selected_cell = (r, c)
        ref = self.cell_ref(r, c)
        self.name_box.delete(0, tk.END)
        self.name_box.insert(0, ref)

        meta = self.get_cell_meta(r, c)
        self.formula_entry.delete(0, tk.END)
        self.formula_entry.insert(0, str(meta.get("value", "")))
        self.update_status()

    def _on_cell_return(self, r: int, c: int):
        ent = self.cell_entries[(r, c)]
        meta = self.get_cell_meta(r, c)
        meta["value"] = ent.get()
        self.refresh_grid()
        next_r = min(ROWS - 1, r + 1)
        self.cell_entries[(next_r, c)].focus_set()
        self.select_cell(next_r, c)

    def _on_formula_enter(self, _event=None):
        r, c = self.selected_cell
        meta = self.get_cell_meta(r, c)
        meta["value"] = self.formula_entry.get()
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
        color = colorchooser.askcolor(title="Select Font Color")[1]
        if color:
            r, c = self.selected_cell
            self.get_cell_meta(r, c)["fg"] = color
            self.refresh_grid()

    def pick_bg_color(self):
        color = colorchooser.askcolor(title="Select Background Color")[1]
        if color:
            r, c = self.selected_cell
            self.get_cell_meta(r, c)["bg"] = color
            self.refresh_grid()

    def apply_header_style(self):
        r, c = self.selected_cell
        m = self.get_cell_meta(r, c)
        m["bold"] = True
        m["bg"] = "#DBEAFE"
        m["fg"] = "#1E3A8A"
        self.refresh_grid()

    def reset_cell_style(self):
        r, c = self.selected_cell
        m = self.get_cell_meta(r, c)
        m["bold"] = False
        m["italic"] = False
        m["underline"] = False
        m["fg"] = None
        m["bg"] = None
        m["align"] = "w"
        m["num_fmt"] = "general"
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
        default_fg = "#E2E8F0" if self.dark_theme else "#0F172A"
        sel_bg = "#1D4ED8" if self.dark_theme else "#DBEAFE"

        for (r, c), ent in self.cell_entries.items():
            meta = self.get_cell_meta(r, c)
            display_txt = self.eval_cell_display(r, c)

            ent.delete(0, tk.END)
            ent.insert(0, display_txt)

            styles = []
            if meta.get("bold"):
                styles.append("bold")
            if meta.get("italic"):
                styles.append("italic")
            if meta.get("underline"):
                styles.append("underline")
            font_tuple = (self.font_family, self.font_size, " ".join(styles)) if styles else (self.font_family, self.font_size)

            is_sel = (r, c) == self.selected_cell
            cell_bg = meta.get("bg") or (sel_bg if is_sel else default_bg)
            cell_fg = meta.get("fg") or default_fg

            align_map = {"w": "left", "center": "center", "e": "right"}
            ent.configure(
                font=font_tuple,
                bg=cell_bg,
                fg=cell_fg,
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

    def rename_sheet(self):
        new_name = simpledialog.askstring("Rename Sheet", "Enter new sheet name:", initialvalue=self.active_sheet)
        if not new_name or new_name in self.sheets:
            return
        old = self.active_sheet
        self.sheets[new_name] = self.sheets.pop(old)
        self.sheet_order = [new_name if x == old else x for x in self.sheet_order]
        self.active_sheet = new_name
        self.rebuild_sheet_tabs()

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
            words = len(txt.split())
            messagebox.showinfo("Code Statistics", f"Language: {self.lang}\nLines: {lines}\nWords: {words}\nChars: {len(txt)}")
        else:
            non_empty = sum(1 for m in self.sheets[self.active_sheet].values() if str(m.get("value", "")).strip())
            messagebox.showinfo("Sheet Statistics", f"Sheet: {self.active_sheet}\nPopulated Cells: {non_empty}\nTotal Sheets: {len(self.sheet_order)}")

    def new_file(self):
        self.current_file = None
        if self.workspace_mode == "code":
            self.code_text.delete("1.0", tk.END)
        else:
            self.sheets = {"Sheet1": {}}
            self.sheet_order = ["Sheet1"]
            self.active_sheet = "Sheet1"
            self.rebuild_sheet_tabs()
            self.refresh_grid()
        self.update_status()

    def open_file(self):
        path = filedialog.askopenfilename(
            filetypes=[("MiniOffice / JSON / PY / JS / CSV", "*.mcalc *.json *.py *.js *.csv *.txt"), ("All Files", "*.*")]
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
        elif path.endswith(".js"):
            self.set_lang("JavaScript")
            self.code_text.delete("1.0", tk.END)
            self.code_text.insert("1.0", raw)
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

        self.update_status()

    def save_file(self):
        if not self.current_file:
            self.save_file_as()
            return
        if self.workspace_mode == "code":
            payload = self.code_text.get("1.0", "end-1c")
        else:
            serialized_sheets = {}
            for s_name, cells in self.sheets.items():
                serialized_sheets[s_name] = {f"{r},{c}": m for (r, c), m in cells.items()}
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

    def show_about(self):
        messagebox.showinfo(
            "About MiniOffice Calc",
            "MiniOffice Calc (ARM64 Linux Edition)\nSpreadsheet + Python & JavaScript Code Workspace.",
        )

    def update_status(self):
        fname = os.path.basename(self.current_file) if self.current_file else "Untitled"
        if self.workspace_mode == "code":
            txt = self.code_text.get("1.0", "end-1c")
            lines = len(txt.splitlines()) if txt else 0
            self.status_bar.config(text=f"File: {fname}   |   Mode: Code ({self.lang})   |   Lines: {lines}")
        else:
            ref = self.cell_ref(*self.selected_cell)
            self.status_bar.config(
                text=f"File: {fname}   |   Sheet: {self.active_sheet}   |   Cell: {ref}   |   Font: {self.font_family} {self.font_size}pt"
            )


def main():
    root = tk.Tk()
    MiniOfficeCalcLinux(root)
    root.mainloop()


if __name__ == "__main__":
    main()
