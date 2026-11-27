#!/usr/bin/env python3
import datetime
import json
import os
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog

CONFIG_DIR = os.path.expanduser("~/.config/minioffice")
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")


class MiniOfficeLinux:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("MiniOffice Linux Edition")
        self.root.geometry("920x600")

        self.settings = self.load_settings()
        self.current_file = None
        self.code_mode = self.settings.get("code_mode", False)
        self.lang = self.settings.get("lang", "Python")
        self.font_size = self.settings.get("font_size", 13)
        self.indent_spaces = self.settings.get("indent_spaces", 4)
        self.dark_theme = self.settings.get("dark_theme", False)

        self.build_ui()
        self.apply_theme()
        self.update_status()

    def load_settings(self):
        default = {
            "code_mode": False,
            "lang": "Python",
            "font_size": 13,
            "indent_spaces": 4,
            "dark_theme": False,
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
                json.dump(self.settings, f, indent=2, ensure_ascii=False)
        except Exception as e:
            messagebox.showwarning("تنبيه", f"تعذر حفظ الإعدادات: {e}")

    def build_ui(self):
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="جديد", command=self.new_doc)
        file_menu.add_command(label="فتح ملف...", command=self.open_file)
        file_menu.add_command(label="حفظ", command=self.save_file)
        file_menu.add_command(label="حفظ باسم...", command=self.save_file_as)
        file_menu.add_separator()
        file_menu.add_command(label="خروج", command=self.root.quit)
        menubar.add_cascade(label="ملف", menu=file_menu)

        edit_menu = tk.Menu(menubar, tearoff=0)
        edit_menu.add_command(label="بحث واستبدال...", command=self.find_replace)
        edit_menu.add_command(label="إدراج التاريخ والوقت", command=self.insert_datetime)
        edit_menu.add_command(label="إحصائيات المستند", command=self.show_stats)
        menubar.add_cascade(label="تحرير", menu=edit_menu)

        code_menu = tk.Menu(menubar, tearoff=0)
        code_menu.add_command(label="تبديل وضع المستند / البرمجة", command=self.toggle_mode)
        code_menu.add_command(label="اختيار Python", command=lambda: self.set_lang("Python"))
        code_menu.add_command(label="اختيار JavaScript", command=lambda: self.set_lang("JavaScript"))
        code_menu.add_command(label="إدراج قالب كود", command=self.insert_template)
        menubar.add_cascade(label="البرمجة", menu=code_menu)

        settings_menu = tk.Menu(menubar, tearoff=0)
        settings_menu.add_command(label="تكبير الخط (+2)", command=lambda: self.change_font(2))
        settings_menu.add_command(label="تصغير الخط (-2)", command=lambda: self.change_font(-2))
        settings_menu.add_command(label="تبديل المسافة البادئة (2 / 4)", command=self.toggle_indent)
        settings_menu.add_command(label="تبديل الوضع الليلي / النهاري", command=self.toggle_theme)
        menubar.add_cascade(label="الإعدادات", menu=settings_menu)

        self.root.config(menu=menubar)

        self.toolbar = tk.Frame(self.root, padx=6, pady=4)
        self.toolbar.pack(fill=tk.X)

        tk.Button(self.toolbar, text="جديد", command=self.new_doc).pack(side=tk.LEFT, padx=2)
        tk.Button(self.toolbar, text="فتح", command=self.open_file).pack(side=tk.LEFT, padx=2)
        tk.Button(self.toolbar, text="حفظ", command=self.save_file).pack(side=tk.LEFT, padx=2)
        tk.Button(self.toolbar, text="بحث/استبدال", command=self.find_replace).pack(side=tk.LEFT, padx=6)

        self.mode_btn = tk.Button(self.toolbar, text="", command=self.toggle_mode)
        self.mode_btn.pack(side=tk.LEFT, padx=2)

        self.lang_btn = tk.Button(self.toolbar, text="", command=self.cycle_lang)
        self.lang_btn.pack(side=tk.LEFT, padx=2)

        tk.Button(self.toolbar, text="قالب", command=self.insert_template).pack(side=tk.LEFT, padx=2)
        tk.Button(self.toolbar, text="خط +", command=lambda: self.change_font(2)).pack(side=tk.LEFT, padx=2)
        tk.Button(self.toolbar, text="خط -", command=lambda: self.change_font(-2)).pack(side=tk.LEFT, padx=2)

        self.text = tk.Text(self.root, wrap=tk.WORD, undo=True, padx=14, pady=12)
        self.text.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)
        self.text.bind("<KeyRelease>", lambda _e: self.update_status())
        self.text.bind("<<Modified>>", self._on_modified)

        self.status = tk.Label(self.root, anchor="w", padx=10, pady=5)
        self.status.pack(fill=tk.X)

    def _on_modified(self, _event=None):
        self.text.edit_modified(False)
        self.update_status()

    def apply_theme(self):
        bg = "#121826" if self.dark_theme else "#FFFFFF"
        fg = "#E2E8F0" if self.dark_theme else "#0F172A"
        bar_bg = "#1E293B" if self.dark_theme else "#E9EEF5"

        font_family = "DejaVu Sans Mono" if self.code_mode else "DejaVu Sans"
        self.text.configure(
            bg=bg,
            fg=fg,
            insertbackground=fg,
            font=(font_family, self.font_size),
        )
        self.toolbar.configure(bg=bar_bg)
        self.status.configure(bg=bar_bg, fg=fg)
        self.mode_btn.configure(text=f"وضع: {'برمجة' if self.code_mode else 'مستند'}")
        self.lang_btn.configure(text=f"اللغة: {self.lang}")

        self.settings["code_mode"] = self.code_mode
        self.settings["lang"] = self.lang
        self.settings["font_size"] = self.font_size
        self.settings["indent_spaces"] = self.indent_spaces
        self.settings["dark_theme"] = self.dark_theme
        self.save_settings()

    def toggle_mode(self):
        self.code_mode = not self.code_mode
        self.apply_theme()
        self.update_status()

    def set_lang(self, lang: str):
        self.lang = lang
        self.code_mode = True
        self.apply_theme()
        self.update_status()

    def cycle_lang(self):
        self.set_lang("JavaScript" if self.lang == "Python" else "Python")

    def change_font(self, delta: int):
        self.font_size = max(9, min(36, self.font_size + delta))
        self.apply_theme()

    def toggle_indent(self):
        self.indent_spaces = 2 if self.indent_spaces == 4 else 4
        self.apply_theme()
        messagebox.showinfo("الإعدادات", f"تم ضبط المسافة البادئة إلى {self.indent_spaces} مسافات")

    def toggle_theme(self):
        self.dark_theme = not self.dark_theme
        self.apply_theme()

    def insert_template(self):
        pad = " " * self.indent_spaces
        if self.lang == "Python":
            tpl = f'def main():\n{pad}print("Hello from MiniOffice Python on Linux!")\n\n\nif __name__ == "__main__":\n{pad}main()\n'
        else:
            tpl = f'function main() {{\n{pad}console.log("Hello from MiniOffice JavaScript on Linux!");\n}}\n\nmain();\n'
        self.text.insert(tk.INSERT, tpl)
        self.update_status()

    def insert_datetime(self):
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        self.text.insert(tk.INSERT, now)
        self.update_status()

    def find_replace(self):
        target = simpledialog.askstring("بحث واستبدال", "ابحث عن:")
        if not target:
            return
        replacement = simpledialog.askstring("بحث واستبدال", "استبدل بـ:")
        if replacement is None:
            return
        content = self.text.get("1.0", tk.END)
        count = content.count(target)
        updated = content.replace(target, replacement)
        self.text.delete("1.0", tk.END)
        self.text.insert("1.0", updated)
        self.update_status()
        messagebox.showinfo("النتيجة", f"تم استبدال {count} موضع")

    def show_stats(self):
        content = self.text.get("1.0", "end-1c")
        words = len([w for w in content.split() if w.strip()])
        lines = len(content.splitlines()) if content else 0
        chars = len(content)
        messagebox.showinfo("إحصائيات", f"الأسطر: {lines}\nالكلمات: {words}\nالأحرف: {chars}")

    def new_doc(self):
        self.text.delete("1.0", tk.END)
        self.current_file = None
        self.update_status()

    def open_file(self):
        path = filedialog.askopenfilename(
            filetypes=[("All Supported", "*.txt *.py *.js *.html *.md"), ("All Files", "*.*")]
        )
        if not path:
            return
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            data = f.read()
        self.text.delete("1.0", tk.END)
        self.text.insert("1.0", data)
        self.current_file = path
        if path.endswith(".py"):
            self.set_lang("Python")
        elif path.endswith(".js"):
            self.set_lang("JavaScript")
        self.update_status()

    def save_file(self):
        if not self.current_file:
            self.save_file_as()
            return
        with open(self.current_file, "w", encoding="utf-8") as f:
            f.write(self.text.get("1.0", "end-1c"))
        messagebox.showinfo("حفظ", "تم حفظ الملف بنجاح")

    def save_file_as(self):
        default_ext = ".py" if (self.code_mode and self.lang == "Python") else (
            ".js" if self.code_mode else ".txt"
        )
        path = filedialog.asksaveasfilename(defaultextension=default_ext)
        if not path:
            return
        self.current_file = path
        self.save_file()

    def update_status(self):
        content = self.text.get("1.0", "end-1c")
        words = len([w for w in content.split() if w.strip()])
        lines = len(content.splitlines()) if content else 0
        mode = f"برمجة ({self.lang})" if self.code_mode else "مستند"
        name = os.path.basename(self.current_file) if self.current_file else "بدون عنوان"
        self.status.config(
            text=f"الملف: {name} | الوضع: {mode} | الأسطر: {lines} | الكلمات: {words} | الأحرف: {len(content)}"
        )


def main():
    root = tk.Tk()
    MiniOfficeLinux(root)
    root.mainloop()


if __name__ == "__main__":
    main()
