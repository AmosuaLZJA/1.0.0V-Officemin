use eframe::egui;
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::fs;
use std::path::PathBuf;
use std::process::Command;

const COLS: usize = 16; // A..P
const ROWS: usize = 30; // 1..30

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
enum ActiveSection {
    Launcher,
    VsMini,
    MiniCalc,
    MiniWriter,
    Settings,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
struct ExtensionItem {
    id: String,
    name: String,
    description: String,
    enabled: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
struct AppSettings {
    first_run_done: bool,
    dark_theme: bool,
    font_size: f32,
    indent_spaces: usize,
    language: String, // "Python" or "JavaScript"
    extensions: Vec<ExtensionItem>,
}

impl Default for AppSettings {
    fn default() -> Self {
        Self {
            first_run_done: false,
            dark_theme: true,
            font_size: 14.0,
            indent_spaces: 4,
            language: "Python".to_string(),
            extensions: vec![
                ExtensionItem {
                    id: "py_snippets".to_string(),
                    name: "Python Quick Snippets".to_string(),
                    description: "Insert function, class, and main templates with one click.".to_string(),
                    enabled: true,
                },
                ExtensionItem {
                    id: "js_snippets".to_string(),
                    name: "JavaScript Quick Snippets".to_string(),
                    description: "Insert function, async block, and console helpers.".to_string(),
                    enabled: true,
                },
                ExtensionItem {
                    id: "calc_formulas".to_string(),
                    name: "Calc Formula Helper".to_string(),
                    description: "Quick formula insertion for SUM and AVG ranges.".to_string(),
                    enabled: true,
                },
            ],
        }
    }
}

fn config_dir() -> PathBuf {
    let home = std::env::var("HOME").unwrap_or_else(|_| ".".to_string());
    PathBuf::from(home).join(".config").join("minioffice")
}

fn settings_path() -> PathBuf {
    config_dir().join("settings.json")
}

fn workspace_dir() -> PathBuf {
    let home = std::env::var("HOME").unwrap_or_else(|_| ".".to_string());
    PathBuf::from(home).join("MiniOfficeWorkspace")
}

fn load_or_init_settings() -> (AppSettings, String) {
    let mut status_msg = String::new();
    let cfg_dir = config_dir();
    let ws_dir = workspace_dir();

    let mut settings = if let Ok(raw) = fs::read_to_string(settings_path()) {
        serde_json::from_str::<AppSettings>(&raw).unwrap_or_default()
    } else {
        AppSettings::default()
    };

    if !settings.first_run_done {
        let _ = fs::create_dir_all(&cfg_dir);
        let _ = fs::create_dir_all(ws_dir.join("code"));
        let _ = fs::create_dir_all(ws_dir.join("calc"));
        let _ = fs::create_dir_all(ws_dir.join("docs"));
        let _ = fs::create_dir_all(cfg_dir.join("extensions"));

        let welcome_txt = ws_dir.join("docs").join("welcome.txt");
        if !welcome_txt.exists() {
            let _ = fs::write(
                &welcome_txt,
                "Welcome to Mini Writer!\nWrite notes, documents, and plain .txt files here.\n",
            );
        }

        let sample_py = ws_dir.join("code").join("hello.py");
        if !sample_py.exists() {
            let _ = fs::write(
                &sample_py,
                "def main():\n    print(\"Hello from VSMini on Linux ARM64!\")\n\nif __name__ == \"__main__\":\n    main()\n",
            );
        }

        settings.first_run_done = true;
        save_settings(&settings);
        status_msg = "First run setup completed: created MiniOfficeWorkspace & default files.".to_string();
    }

    (settings, status_msg)
}

fn save_settings(settings: &AppSettings) {
    let _ = fs::create_dir_all(config_dir());
    if let Ok(json) = serde_json::to_string_pretty(settings) {
        let _ = fs::write(settings_path(), json);
    }
}

fn col_name(col: usize) -> String {
    let mut n = col + 1;
    let mut s = String::new();
    while n > 0 {
        let rem = (n - 1) % 26;
        s.insert(0, (b'A' + rem as u8) as char);
        n = (n - 1) / 26;
    }
    s
}

fn parse_cell_ref(cell: &str) -> Option<(usize, usize)> {
    let trimmed = cell.trim().to_uppercase();
    let letters: String = trimmed.chars().take_while(|c| c.is_ascii_alphabetic()).collect();
    let digits: String = trimmed.chars().skip_while(|c| c.is_ascii_alphabetic()).collect();
    if letters.is_empty() || digits.is_empty() {
        return None;
    }
    let mut col: usize = 0;
    for ch in letters.chars() {
        col = col * 26 + ((ch as u8 - b'A') as usize + 1);
    }
    let row: usize = digits.parse::<usize>().ok()?.checked_sub(1)?;
    if col == 0 || row >= ROWS || col - 1 >= COLS {
        return None;
    }
    Some((row, col - 1))
}

struct MiniOfficeRustApp {
    section: ActiveSection,
    settings: AppSettings,
    status: String,

    // VSMini state
    code_buffer: String,
    code_output: String,
    code_file_path: Option<PathBuf>,

    // Mini Calc state
    sheets: HashMap<String, HashMap<(usize, usize), String>>,
    sheet_order: Vec<String>,
    active_sheet: String,
    selected_cell: (usize, usize),
    formula_input: String,

    // Mini Writer state
    writer_buffer: String,
    writer_file_path: Option<PathBuf>,
}

impl MiniOfficeRustApp {
    fn new(cc: &eframe::CreationContext<'_>) -> Self {
        let (settings, init_msg) = load_or_init_settings();
        let mut sheets = HashMap::new();
        sheets.insert("Sheet1".to_string(), HashMap::new());

        let sample_code = fs::read_to_string(workspace_dir().join("code").join("hello.py"))
            .unwrap_or_else(|_| "print(\"Hello from MiniOffice Rust!\")\n".to_string());
        let sample_doc = fs::read_to_string(workspace_dir().join("docs").join("welcome.txt"))
            .unwrap_or_default();

        let mut app = Self {
            section: ActiveSection::Launcher,
            settings,
            status: if init_msg.is_empty() {
                "Ready".to_string()
            } else {
                init_msg
            },
            code_buffer: sample_code,
            code_output: String::new(),
            code_file_path: None,
            sheets,
            sheet_order: vec!["Sheet1".to_string()],
            active_sheet: "Sheet1".to_string(),
            selected_cell: (0, 0),
            formula_input: String::new(),
            writer_buffer: sample_doc,
            writer_file_path: None,
        };
        app.apply_visual_style(&cc.egui_ctx);
        app
    }

    fn apply_visual_style(&self, ctx: &egui::Context) {
        let mut visuals = if self.settings.dark_theme {
            egui::Visuals::dark()
        } else {
            egui::Visuals::light()
        };
        visuals.window_rounding = egui::Rounding::same(8.0);
        visuals.widgets.noninteractive.rounding = egui::Rounding::same(6.0);
        visuals.widgets.inactive.rounding = egui::Rounding::same(6.0);
        visuals.widgets.hovered.rounding = egui::Rounding::same(6.0);
        visuals.widgets.active.rounding = egui::Rounding::same(6.0);
        ctx.set_visuals(visuals);

        let mut style = (*ctx.style()).clone();
        style.text_styles.insert(
            egui::TextStyle::Body,
            egui::FontId::new(self.settings.font_size, egui::FontFamily::Proportional),
        );
        style.text_styles.insert(
            egui::TextStyle::Button,
            egui::FontId::new(self.settings.font_size, egui::FontFamily::Proportional),
        );
        style.text_styles.insert(
            egui::TextStyle::Heading,
            egui::FontId::new(self.settings.font_size + 5.0, egui::FontFamily::Proportional),
        );
        style.text_styles.insert(
            egui::TextStyle::Monospace,
            egui::FontId::new(self.settings.font_size, egui::FontFamily::Monospace),
        );
        ctx.set_style(style);
    }

    fn eval_cell(&self, r: usize, c: usize, depth: usize) -> String {
        if depth > 12 {
            return "#ERR".to_string();
        }
        let raw = self
            .sheets
            .get(&self.active_sheet)
            .and_then(|m| m.get(&(r, c)))
            .cloned()
            .unwrap_or_default();

        if !raw.starts_with('=') {
            return raw;
        }
        let expr = raw[1..].trim();
        let upper = expr.to_uppercase();

        if upper.starts_with("SUM(") && expr.ends_with(')') {
            let inner = &expr[4..expr.len() - 1];
            let sum = self.eval_range_sum(inner, depth + 1);
            return format!("{sum}");
        }
        if upper.starts_with("AVG(") && expr.ends_with(')') {
            let inner = &expr[4..expr.len() - 1];
            let (sum, count) = self.eval_range_sum_count(inner, depth + 1);
            if count == 0 {
                return "0".to_string();
            }
            return format!("{:.2}", sum / count as f64);
        }

        raw
    }

    fn eval_range_sum_count(&self, spec: &str, depth: usize) -> (f64, usize) {
        let mut total = 0.0;
        let mut count = 0usize;
        for part in spec.split(',') {
            let p = part.trim();
            if let Some((a, b)) = p.split_once(':') {
                if let (Some((r1, c1)), Some((r2, c2))) = (parse_cell_ref(a), parse_cell_ref(b)) {
                    for rr in r1.min(r2)..=r1.max(r2) {
                        for cc in c1.min(c2)..=c1.max(c2) {
                            let v = self.eval_cell(rr, cc, depth);
                            if let Ok(num) = v.parse::<f64>() {
                                total += num;
                                count += 1;
                            }
                        }
                    }
                }
            } else if let Some((rr, cc)) = parse_cell_ref(p) {
                if let Ok(num) = self.eval_cell(rr, cc, depth).parse::<f64>() {
                    total += num;
                    count += 1;
                }
            } else if let Ok(num) = p.parse::<f64>() {
                total += num;
                count += 1;
            }
        }
        (total, count)
    }

    fn eval_range_sum(&self, spec: &str, depth: usize) -> f64 {
        self.eval_range_sum_count(spec, depth).0
    }

    fn run_code(&mut self) {
        let lang = self.settings.language.as_str();
        let (cmd, ext) = if lang == "JavaScript" {
            ("node", "js")
        } else {
            ("python3", "py")
        };

        let tmp_file = config_dir().join(format!("run_temp.{ext}"));
        let _ = fs::create_dir_all(config_dir());
        if let Err(e) = fs::write(&tmp_file, &self.code_buffer) {
            self.code_output = format!("Failed to write temp script: {e}");
            return;
        }

        match Command::new(cmd).arg(&tmp_file).output() {
            Ok(out) => {
                let stdout = String::from_utf8_lossy(&out.stdout);
                let stderr = String::from_utf8_lossy(&out.stderr);
                self.code_output = format!(
                    "$ {cmd} {}\n{}{}",
                    tmp_file.display(),
                    stdout,
                    if stderr.is_empty() {
                        String::new()
                    } else {
                        format!("\n[stderr]\n{stderr}")
                    }
                );
                self.status = format!("Executed ({lang}) — exit code {:?}", out.status.code());
            }
            Err(e) => {
                self.code_output = format!("Failed to run '{cmd}': {e}");
                self.status = format!("Runner error: {cmd} not found");
            }
        }
    }

    fn insert_snippet(&mut self, snippet: &str) {
        let pad = " ".repeat(self.settings.indent_spaces);
        let formatted = snippet.replace("{INDENT}", &pad);
        self.code_buffer.push_str(&formatted);
    }

    fn draw_top_bar(&mut self, ui: &mut egui::Ui, ctx: &egui::Context) {
        ui.horizontal(|ui| {
            ui.heading("MiniOffice");
            ui.separator();

            let sections = [
                (ActiveSection::Launcher, "Home"),
                (ActiveSection::VsMini, "VSMini"),
                (ActiveSection::MiniCalc, "Mini Calc"),
                (ActiveSection::MiniWriter, "Mini Writer"),
                (ActiveSection::Settings, "Settings"),
            ];
            for (sec, label) in sections {
                let selected = self.section == sec;
                if ui.selectable_label(selected, label).clicked() {
                    self.section = sec;
                    self.status = format!("Switched to {label}");
                }
            }

            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                let theme_label = if self.settings.dark_theme {
                    "Light Theme"
                } else {
                    "Dark Theme"
                };
                if ui.button(theme_label).clicked() {
                    self.settings.dark_theme = !self.settings.dark_theme;
                    save_settings(&self.settings);
                    self.apply_visual_style(ctx);
                }
            });
        });
    }

    fn draw_launcher(&mut self, ui: &mut egui::Ui) {
        ui.add_space(12.0);
        ui.heading("MiniOffice Workspace Launcher");
        ui.label("Choose an application module or configure workspace settings.");
        ui.add_space(14.0);

        ui.columns(2, |cols| {
            cols[0].group(|ui| {
                ui.heading("VSMini (Code + Extensions)");
                ui.label("Write Python and JavaScript code, run scripts, and manage extensions.");
                ui.add_space(8.0);
                if ui.button("Open VSMini").clicked() {
                    self.section = ActiveSection::VsMini;
                }
            });

            cols[1].group(|ui| {
                ui.heading("Mini Calc (Spreadsheets)");
                ui.label("Spreadsheet grid (A..P × 1..30) with SUM, AVG, and multi-sheet tabs.");
                ui.add_space(8.0);
                if ui.button("Open Mini Calc").clicked() {
                    self.section = ActiveSection::MiniCalc;
                }
            });
        });

        ui.add_space(10.0);

        ui.columns(2, |cols| {
            cols[0].group(|ui| {
                ui.heading("Mini Writer (Documents & .txt)");
                ui.label("Create, open, and save documents and .txt notes with live word counts.");
                ui.add_space(8.0);
                if ui.button("Open Mini Writer").clicked() {
                    self.section = ActiveSection::MiniWriter;
                }
            });

            cols[1].group(|ui| {
                ui.heading("Settings & Extensions");
                ui.label("Customize theme, font size, indentation, and toggle installed extensions.");
                ui.add_space(8.0);
                if ui.button("Open Settings").clicked() {
                    self.section = ActiveSection::Settings;
                }
            });
        });
    }

    fn draw_vsmini(&mut self, ui: &mut egui::Ui) {
        ui.horizontal(|ui| {
            ui.label("Language:");
            egui::ComboBox::from_id_source("vsmini_lang")
                .selected_text(&self.settings.language)
                .show_ui(ui, |ui| {
                    ui.selectable_value(&mut self.settings.language, "Python".to_string(), "Python");
                    ui.selectable_value(
                        &mut self.settings.language,
                        "JavaScript".to_string(),
                        "JavaScript",
                    );
                });

            if ui.button("Run Code").clicked() {
                self.run_code();
            }
            if ui.button("Open File").clicked() {
                if let Some(path) = rfd::FileDialog::new().pick_file() {
                    if let Ok(content) = fs::read_to_string(&path) {
                        self.code_buffer = content;
                        self.code_file_path = Some(path.clone());
                        self.status = format!("Opened {}", path.display());
                    }
                }
            }
            if ui.button("Save File").clicked() {
                let target = self.code_file_path.clone().or_else(|| {
                    let ext = if self.settings.language == "JavaScript" {
                        "js"
                    } else {
                        "py"
                    };
                    rfd::FileDialog::new().add_filter("Code", &[ext]).save_file()
                });
                if let Some(path) = target {
                    if fs::write(&path, &self.code_buffer).is_ok() {
                        self.code_file_path = Some(path.clone());
                        self.status = format!("Saved {}", path.display());
                    }
                }
            }
        });

        ui.separator();

        // Quick snippets bar based on enabled extensions
        let py_ext = self
            .settings
            .extensions
            .iter()
            .any(|e| e.id == "py_snippets" && e.enabled);
        let js_ext = self
            .settings
            .extensions
            .iter()
            .any(|e| e.id == "js_snippets" && e.enabled);

        ui.horizontal_wrapped(|ui| {
            ui.label("Snippets:");
            if self.settings.language == "Python" && py_ext {
                if ui.button("print").clicked() {
                    self.insert_snippet("\nprint(\"\")");
                }
                if ui.button("def").clicked() {
                    self.insert_snippet("\ndef func_name():\n{INDENT}pass\n");
                }
                if ui.button("class").clicked() {
                    self.insert_snippet("\nclass MyClass:\n{INDENT}def __init__(self):\n{INDENT}{INDENT}pass\n");
                }
            } else if self.settings.language == "JavaScript" && js_ext {
                if ui.button("console.log").clicked() {
                    self.insert_snippet("\nconsole.log(\"\");");
                }
                if ui.button("function").clicked() {
                    self.insert_snippet("\nfunction runApp() {\n{INDENT}\n}\n");
                }
                if ui.button("async").clicked() {
                    self.insert_snippet("\nasync function fetchData() {\n{INDENT}\n}\n");
                }
            }
        });

        ui.separator();

        ui.columns(2, |cols| {
            cols[0].label("Editor");
            egui::ScrollArea::both().id_source("code_editor_scroll").show(&mut cols[0], |ui| {
                ui.add(
                    egui::TextEdit::multiline(&mut self.code_buffer)
                        .font(egui::TextStyle::Monospace)
                        .desired_rows(22)
                        .desired_width(f32::INFINITY),
                );
            });

            cols[1].horizontal(|ui| {
                cols[1].label("Terminal / Output");
                if cols[1].button("Clear").clicked() {
                    self.code_output.clear();
                }
            });
            egui::ScrollArea::both().id_source("code_output_scroll").show(&mut cols[1], |ui| {
                ui.add(
                    egui::TextEdit::multiline(&mut self.code_output)
                        .font(egui::TextStyle::Monospace)
                        .desired_rows(22)
                        .desired_width(f32::INFINITY)
                        .interactive(false),
                );
            });
        });
    }

    fn draw_mini_calc(&mut self, ui: &mut egui::Ui) {
        let (sr, sc) = self.selected_cell;
        let ref_label = format!("{}{}", col_name(sc), sr + 1);

        ui.horizontal(|ui| {
            ui.label(format!("Cell: {ref_label}"));
            ui.label("fx:");
            let resp = ui.text_edit_singleline(&mut self.formula_input);
            if resp.lost_focus() && ui.input(|i| i.key_pressed(egui::Key::Enter)) {
                let sheet_map = self.sheets.entry(self.active_sheet.clone()).or_default();
                if self.formula_input.trim().is_empty() {
                    sheet_map.remove(&(sr, sc));
                } else {
                    sheet_map.insert((sr, sc), self.formula_input.clone());
                }
                self.status = format!("Updated {ref_label}");
            }

            let calc_helper = self
                .settings
                .extensions
                .iter()
                .any(|e| e.id == "calc_formulas" && e.enabled);
            if calc_helper {
                if ui.button("=SUM(A1:A5)").clicked() {
                    self.formula_input = "=SUM(A1:A5)".to_string();
                }
                if ui.button("=AVG(A1:A5)").clicked() {
                    self.formula_input = "=AVG(A1:A5)".to_string();
                }
            }
        });

        ui.separator();

        egui::ScrollArea::both().id_source("calc_grid_scroll").show(ui, |ui| {
            egui::Grid::new("minicalc_grid")
                .striped(true)
                .min_col_width(72.0)
                .show(ui, |ui| {
                    ui.label("#");
                    for c in 0..COLS {
                        ui.strong(col_name(c));
                    }
                    ui.end_row();

                    for r in 0..ROWS {
                        ui.strong(format!("{}", r + 1));
                        for c in 0..COLS {
                            let display_val = self.eval_cell(r, c, 0);
                            let is_selected = self.selected_cell == (r, c);
                            let btn = ui.selectable_label(is_selected, display_val);
                            if btn.clicked() {
                                self.selected_cell = (r, c);
                                self.formula_input = self
                                    .sheets
                                    .get(&self.active_sheet)
                                    .and_then(|m| m.get(&(r, c)))
                                    .cloned()
                                    .unwrap_or_default();
                            }
                            if btn.double_clicked() {
                                self.selected_cell = (r, c);
                                self.formula_input = self
                                    .sheets
                                    .get(&self.active_sheet)
                                    .and_then(|m| m.get(&(r, c)))
                                    .cloned()
                                    .unwrap_or_default();
                            }
                        }
                        ui.end_row();
                    }
                });
        });

        ui.separator();

        ui.horizontal(|ui| {
            for name in self.sheet_order.clone() {
                let active = name == self.active_sheet;
                if ui.selectable_label(active, &name).clicked() {
                    self.active_sheet = name;
                }
            }
            if ui.button("+ Sheet").clicked() {
                let next_name = format!("Sheet{}", self.sheet_order.len() + 1);
                self.sheets.insert(next_name.clone(), HashMap::new());
                self.sheet_order.push(next_name.clone());
                self.active_sheet = next_name;
            }
        });
    }

    fn draw_mini_writer(&mut self, ui: &mut egui::Ui) {
        ui.horizontal(|ui| {
            if ui.button("New").clicked() {
                self.writer_buffer.clear();
                self.writer_file_path = None;
                self.status = "New document created".to_string();
            }
            if ui.button("Open .txt").clicked() {
                if let Some(path) = rfd::FileDialog::new()
                    .add_filter("Text / Markdown", &["txt", "md"])
                    .pick_file()
                {
                    if let Ok(txt) = fs::read_to_string(&path) {
                        self.writer_buffer = txt;
                        self.writer_file_path = Some(path.clone());
                        self.status = format!("Opened {}", path.display());
                    }
                }
            }
            if ui.button("Save .txt").clicked() {
                let path = self.writer_file_path.clone().or_else(|| {
                    rfd::FileDialog::new()
                        .add_filter("Text File", &["txt"])
                        .set_file_name("document.txt")
                        .save_file()
                });
                if let Some(p) = path {
                    if fs::write(&p, &self.writer_buffer).is_ok() {
                        self.writer_file_path = Some(p.clone());
                        self.status = format!("Saved {}", p.display());
                    }
                }
            }
        });

        ui.separator();

        egui::ScrollArea::vertical().id_source("writer_scroll").show(ui, |ui| {
            ui.add(
                egui::TextEdit::multiline(&mut self.writer_buffer)
                    .desired_rows(24)
                    .desired_width(f32::INFINITY),
            );
        });

        ui.separator();

        let words = self.writer_buffer.split_whitespace().count();
        let lines = self.writer_buffer.lines().count();
        let chars = self.writer_buffer.chars().count();
        ui.label(format!("Lines: {lines}  |  Words: {words}  |  Characters: {chars}"));
    }

    fn draw_settings(&mut self, ui: &mut egui::Ui, ctx: &egui::Context) {
        ui.heading("MiniOffice Settings & Extensions");
        ui.add_space(10.0);

        let mut changed = false;

        ui.horizontal(|ui| {
            ui.label("Dark Theme:");
            if ui.checkbox(&mut self.settings.dark_theme, "Enabled").changed() {
                changed = true;
            }
        });

        ui.horizontal(|ui| {
            ui.label("Font Size:");
            if ui
                .add(egui::Slider::new(&mut self.settings.font_size, 11.0..=24.0).suffix(" px"))
                .changed()
            {
                changed = true;
            }
        });

        ui.horizontal(|ui| {
            ui.label("Indent Spaces:");
            if ui
                .add(egui::Slider::new(&mut self.settings.indent_spaces, 2..=8))
                .changed()
            {
                changed = true;
            }
        });

        ui.add_space(12.0);
        ui.heading("Extensions");
        ui.label("Enable or disable helper extensions for VSMini and Mini Calc.");
        ui.add_space(6.0);

        for ext in &mut self.settings.extensions {
            ui.group(|ui| {
                ui.horizontal(|ui| {
                    if ui.checkbox(&mut ext.enabled, &ext.name).changed() {
                        changed = true;
                    }
                });
                ui.label(&ext.description);
            });
        }

        if changed {
            save_settings(&self.settings);
            self.apply_visual_style(ctx);
            self.status = "Settings saved".to_string();
        }
    }
}

impl eframe::App for MiniOfficeRustApp {
    fn update(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {
        egui::TopBottomPanel::top("top_bar").show(ctx, |ui| {
            self.draw_top_bar(ui, ctx);
        });

        egui::TopBottomPanel::bottom("status_bar").show(ctx, |ui| {
            ui.horizontal(|ui| {
                ui.label(&self.status);
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    ui.label("MiniOffice Rust ARM64");
                });
            });
        });

        egui::CentralPanel::default().show(ctx, |ui| match self.section {
            ActiveSection::Launcher => self.draw_launcher(ui),
            ActiveSection::VsMini => self.draw_vsmini(ui),
            ActiveSection::MiniCalc => self.draw_mini_calc(ui),
            ActiveSection::MiniWriter => self.draw_mini_writer(ui),
            ActiveSection::Settings => self.draw_settings(ui, ctx),
        });
    }
}

fn main() -> eframe::Result<()> {
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_inner_size([1160.0, 760.0])
            .with_title("MiniOffice — Rust Desktop Suite"),
        ..Default::default()
    };

    eframe::run_native(
        "MiniOffice",
        options,
        Box::new(|cc| Ok(Box::new(MiniOfficeRustApp::new(cc)))),
    )
}
