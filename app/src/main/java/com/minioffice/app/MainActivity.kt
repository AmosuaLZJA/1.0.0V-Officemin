package com.minioffice.app

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.net.Uri
import android.os.Bundle
import android.provider.OpenableColumns
import android.text.Editable
import android.text.Html
import android.text.Layout
import android.text.Spannable
import android.text.SpannableStringBuilder
import android.text.Spanned
import android.text.TextWatcher
import android.text.style.AbsoluteSizeSpan
import android.text.style.AlignmentSpan
import android.text.style.BackgroundColorSpan
import android.text.style.ForegroundColorSpan
import android.text.style.StyleSpan
import android.text.style.UnderlineSpan
import android.util.TypedValue
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.ImageButton
import android.widget.LinearLayout
import android.widget.PopupMenu
import android.widget.TextView
import android.widget.Toast
import androidx.activity.addCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

class MainActivity : AppCompatActivity() {

    private lateinit var editor: EditText
    private lateinit var statusText: TextView
    private lateinit var titleText: TextView
    private lateinit var sidePanel: View
    private lateinit var modeToggleBtn: Button
    private lateinit var langToggleBtn: Button
    private lateinit var indentBtn: Button

    private val prefs by lazy { getSharedPreferences("minioffice_prefs", Context.MODE_PRIVATE) }

    private var currentUri: Uri? = null
    private var docName = "مستند بدون عنوان"
    private var modified = false
    private var baseSize = 16f
    private var isCodeMode = false
    private var codeLang = "Python" // "Python" or "JavaScript"
    private var indentSpaces = 4
    private var showSidePanel = true
    private var showStatusBar = true

    private val undoStack = ArrayDeque<CharSequence>()
    private val redoStack = ArrayDeque<CharSequence>()
    private var lastSnapshot: CharSequence = SpannableStringBuilder("")
    private var restoring = false

    private val createLauncher =
        registerForActivityResult(ActivityResultContracts.CreateDocument("text/plain")) { uri ->
            uri?.let { writeTo(it) }
        }
    private val openLauncher =
        registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
            uri?.let { readFrom(it) }
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        editor = findViewById(R.id.editorEditText)
        statusText = findViewById(R.id.statusText)
        titleText = findViewById(R.id.titleText)
        sidePanel = findViewById(R.id.sidePanel)
        modeToggleBtn = findViewById(R.id.modeToggleButton)
        langToggleBtn = findViewById(R.id.langToggleButton)
        indentBtn = findViewById(R.id.indentButton)

        loadSettings()
        applyEditorModeAndStyle()

        findViewById<ImageButton>(R.id.settingsButton).setOnClickListener {
            openFullSettingsDialog()
        }

        modeToggleBtn.setOnClickListener {
            isCodeMode = !isCodeMode
            prefs.edit().putBoolean("code_mode", isCodeMode).apply()
            applyEditorModeAndStyle()
            updateUi()
        }

        langToggleBtn.setOnClickListener {
            codeLang = if (codeLang == "Python") "JavaScript" else "Python"
            prefs.edit().putString("code_lang", codeLang).apply()
            updateCodeControls()
            updateUi()
        }

        indentBtn.setOnClickListener {
            insertText(" ".repeat(indentSpaces))
        }

        findViewById<Button>(R.id.insertSnippetButton).setOnClickListener {
            insertCodeTemplate()
        }

        editor.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun afterTextChanged(s: Editable?) = commit()
        })

        buildMenuBar()
        buildToolbars()
        buildSidePanel()

        onBackPressedDispatcher.addCallback(this) {
            if (modified) confirmDiscard { finish() } else finish()
        }
        updateUi()
    }

    private fun loadSettings() {
        baseSize = prefs.getFloat("font_size", 16f)
        isCodeMode = prefs.getBoolean("code_mode", false)
        codeLang = prefs.getString("code_lang", "Python") ?: "Python"
        indentSpaces = prefs.getInt("indent_spaces", 4)
        showSidePanel = prefs.getBoolean("show_side_panel", true)
        showStatusBar = prefs.getBoolean("show_status_bar", true)
        docName = prefs.getString("default_doc_name", "مستند بدون عنوان") ?: "مستند بدون عنوان"
    }

    private fun applyEditorModeAndStyle() {
        editor.textSize = baseSize
        editor.typeface = if (isCodeMode) Typeface.MONOSPACE else Typeface.DEFAULT
        sidePanel.visibility = if (showSidePanel) View.VISIBLE else View.GONE
        statusText.visibility = if (showStatusBar) View.VISIBLE else View.GONE
        updateCodeControls()
    }

    private fun updateCodeControls() {
        modeToggleBtn.text = if (isCodeMode) "وضع: برمجة" else "وضع: مستند"
        langToggleBtn.text = "اللغة: $codeLang"
        indentBtn.text = "مسافة ($indentSpaces)"
    }

    private fun insertCodeTemplate() {
        val snippet = if (codeLang == "Python") {
            "def main():\n" + " ".repeat(indentSpaces) + "print(\"Hello from MiniOffice Python!\")\n\n\nif __name__ == \"__main__\":\n" + " ".repeat(indentSpaces) + "main()\n"
        } else {
            "function main() {\n" + " ".repeat(indentSpaces) + "console.log(\"Hello from MiniOffice JavaScript!\");\n}\n\nmain();\n"
        }
        insertText(snippet)
        toast("تم إدراج قالب $codeLang")
    }

    private fun openFullSettingsDialog() {
        val options = arrayOf(
            "الوضع الحالي: ${if (isCodeMode) "برمجة" else "مستند"} (تبديل)",
            "لغة البرمجة: $codeLang (تبديل Python / JavaScript)",
            "حجم الخط: $baseSize sp (تكبير +2)",
            "حجم الخط: $baseSize sp (تصغير -2)",
            "مسافات الإزاحة (Indent): $indentSpaces مسافات (تبديل 2 / 4)",
            "اللوحة الجانبية: ${if (showSidePanel) "ظاهرة" else "مخفية"} (تبديل)",
            "شريط الحالة: ${if (showStatusBar) "ظاهر" else "مخفي"} (تبديل)",
            "إعادة ضبط جميع الإعدادات"
        )

        AlertDialog.Builder(this)
            .setTitle("إعدادات MiniOffice الكاملة")
            .setItems(options) { _, which ->
                when (which) {
                    0 -> isCodeMode = !isCodeMode
                    1 -> codeLang = if (codeLang == "Python") "JavaScript" else "Python"
                    2 -> baseSize = (baseSize + 2f).coerceAtMost(48f)
                    3 -> baseSize = (baseSize - 2f).coerceAtLeast(10f)
                    4 -> indentSpaces = if (indentSpaces == 4) 2 else 4
                    5 -> showSidePanel = !showSidePanel
                    6 -> showStatusBar = !showStatusBar
                    7 -> {
                        baseSize = 16f
                        isCodeMode = false
                        codeLang = "Python"
                        indentSpaces = 4
                        showSidePanel = true
                        showStatusBar = true
                    }
                }
                prefs.edit()
                    .putFloat("font_size", baseSize)
                    .putBoolean("code_mode", isCodeMode)
                    .putString("code_lang", codeLang)
                    .putInt("indent_spaces", indentSpaces)
                    .putBoolean("show_side_panel", showSidePanel)
                    .putBoolean("show_status_bar", showStatusBar)
                    .apply()
                applyEditorModeAndStyle()
                updateUi()
                toast("تم حفظ الإعدادات")
            }
            .setNegativeButton("إغلاق", null)
            .show()
    }

    // =====================================================
    //  بناء الواجهة: القوائم + الأدوات + اللوحة الجانبية
    // =====================================================

    private fun buildMenuBar() {
        val bar = findViewById<LinearLayout>(R.id.menuBar)
        val menus = linkedMapOf(
            "ملف" to listOf(
                "جديد" to { confirmDiscard { newDocument() } },
                "فتح..." to { confirmDiscard { openLauncher.launch(arrayOf("text/plain", "text/html", "application/javascript", "text/x-python")) } },
                "حفظ" to { save() },
                "حفظ باسم..." to { createLauncher.launch(defaultFileName()) },
                "خروج" to { if (modified) confirmDiscard { finish() } else finish() }
            ),
            "تحرير" to listOf(
                "تراجع" to { undo() },
                "إعادة" to { redo() },
                "قص" to { clip(android.R.id.cut) },
                "نسخ" to { clip(android.R.id.copy) },
                "لصق" to { clip(android.R.id.paste) },
                "تحديد الكل" to { editor.selectAll() },
                "بحث واستبدال..." to { findReplaceDialog() }
            ),
            "البرمجة" to listOf(
                "تبديل وضع المستند / البرمجة" to {
                    isCodeMode = !isCodeMode
                    prefs.edit().putBoolean("code_mode", isCodeMode).apply()
                    applyEditorModeAndStyle()
                    updateUi()
                },
                "اختيار لغة Python" to {
                    codeLang = "Python"
                    isCodeMode = true
                    prefs.edit().putString("code_lang", codeLang).putBoolean("code_mode", true).apply()
                    applyEditorModeAndStyle()
                    updateUi()
                },
                "اختيار لغة JavaScript" to {
                    codeLang = "JavaScript"
                    isCodeMode = true
                    prefs.edit().putString("code_lang", codeLang).putBoolean("code_mode", true).apply()
                    applyEditorModeAndStyle()
                    updateUi()
                },
                "إدراج قالب الكود" to { insertCodeTemplate() },
                "إدراج مسافة بادئة" to { insertText(" ".repeat(indentSpaces)) }
            ),
            "عرض" to listOf(
                "إظهار/إخفاء اللوحة الجانبية" to { toggleSidePanel() },
                "تكبير الخط الافتراضي" to { changeBaseSize(2f) },
                "تصغير الخط الافتراضي" to { changeBaseSize(-2f) }
            ),
            "إدراج" to listOf(
                "التاريخ" to { insertText(SimpleDateFormat("yyyy/MM/dd", Locale.getDefault()).format(Date())) },
                "التاريخ والوقت" to { insertText(SimpleDateFormat("yyyy/MM/dd HH:mm", Locale.getDefault()).format(Date())) },
                "خط فاصل" to { insertText("\n────────────────\n") },
                "قائمة نقطية" to { listify(false) },
                "قائمة مرقمة" to { listify(true) }
            ),
            "تنسيق" to listOf(
                "عريض" to { toggleStyle(Typeface.BOLD) },
                "مائل" to { toggleStyle(Typeface.ITALIC) },
                "تسطير" to { toggleUnderline() },
                "لون الخط..." to { pickColor(false) },
                "لون التمييز..." to { pickColor(true) },
                "مسح التنسيق" to { clearFormatting() }
            ),
            "أدوات" to listOf(
                "الإعدادات الكاملة" to { openFullSettingsDialog() },
                "إحصائيات المستند" to { statsDialog() }
            )
        )

        menus.forEach { (title, items) ->
            val tv = TextView(this).apply {
                text = title
                textSize = 14f
                setTextColor(Color.parseColor("#1E293B"))
                setPadding(dp(14), dp(10), dp(14), dp(10))
                selectableBackground()
                setOnClickListener { v ->
                    PopupMenu(this@MainActivity, v).apply {
                        items.forEachIndexed { i, item -> menu.add(0, i, i, item.first) }
                        setOnMenuItemClickListener { mi -> items[mi.itemId].second(); true }
                        show()
                    }
                }
            }
            bar.addView(tv)
        }
    }

    private fun buildToolbars() {
        val file = findViewById<LinearLayout>(R.id.toolbarFile)
        iconTool(file, R.drawable.ic_new, "جديد") { confirmDiscard { newDocument() } }
        iconTool(file, R.drawable.ic_open, "فتح") { confirmDiscard { openLauncher.launch(arrayOf("text/plain", "text/html")) } }
        iconTool(file, R.drawable.ic_save, "حفظ") { save() }
        separator(file)
        textTool(file, "قص") { clip(android.R.id.cut) }
        textTool(file, "نسخ") { clip(android.R.id.copy) }
        textTool(file, "لصق") { clip(android.R.id.paste) }
        separator(file)
        iconTool(file, R.drawable.ic_undo, "تراجع") { undo() }
        iconTool(file, R.drawable.ic_redo, "إعادة") { redo() }
        separator(file)
        iconTool(file, R.drawable.ic_search, "بحث") { findReplaceDialog() }
        iconTool(file, R.drawable.ic_code, "اللوحة الجانبية") { toggleSidePanel() }

        val fmt = findViewById<LinearLayout>(R.id.toolbarFormat)
        textTool(fmt, "B", Typeface.BOLD) { toggleStyle(Typeface.BOLD) }
        textTool(fmt, "I", Typeface.ITALIC) { toggleStyle(Typeface.ITALIC) }
        textTool(fmt, "U") { toggleUnderline() }
        separator(fmt)
        textTool(fmt, "A-") { changeSize(-2f) }
        textTool(fmt, "A+") { changeSize(2f) }
        textTool(fmt, "خط") { pickColor(false) }
        textTool(fmt, "تمييز") { pickColor(true) }
        separator(fmt)
        textTool(fmt, "بداية") { align(Layout.Alignment.ALIGN_NORMAL) }
        textTool(fmt, "وسط") { align(Layout.Alignment.ALIGN_CENTER) }
        textTool(fmt, "نهاية") { align(Layout.Alignment.ALIGN_OPPOSITE) }
        separator(fmt)
        textTool(fmt, "نقاط") { listify(false) }
        textTool(fmt, "أرقام") { listify(true) }
        iconTool(fmt, R.drawable.ic_clear_fmt, "مسح التنسيق") { clearFormatting() }
    }

    private fun buildSidePanel() {
        val list = findViewById<LinearLayout>(R.id.sidePanelList)
        val items = listOf(
            "محاذاة للبداية" to { align(Layout.Alignment.ALIGN_NORMAL) },
            "محاذاة للوسط" to { align(Layout.Alignment.ALIGN_CENTER) },
            "محاذاة للنهاية" to { align(Layout.Alignment.ALIGN_OPPOSITE) },
            "قائمة نقطية" to { listify(false) },
            "قائمة مرقمة" to { listify(true) },
            "لون الخط" to { pickColor(false) },
            "لون التمييز" to { pickColor(true) },
            "قالب Python / JS" to { insertCodeTemplate() },
            "بحث واستبدال" to { findReplaceDialog() },
            "تحديد الكل" to { editor.selectAll() },
            "إدراج التاريخ" to {
                insertText(SimpleDateFormat("yyyy/MM/dd", Locale.getDefault()).format(Date()))
            },
            "إدراج خط فاصل" to { insertText("\n────────────────\n") },
            "مسح التنسيق" to { clearFormatting() },
            "إحصائيات المستند" to { statsDialog() }
        )
        items.forEach { (label, action) ->
            val row = TextView(this).apply {
                text = label
                textSize = 13f
                setTextColor(Color.parseColor("#1E293B"))
                setPadding(dp(12), dp(11), dp(12), dp(11))
                layoutParams = ViewGroup.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT
                )
                selectableBackground()
                setOnClickListener { action() }
            }
            list.addView(row)
        }
    }

    private fun iconTool(parent: LinearLayout, resId: Int, desc: String, action: () -> Unit) {
        val b = ImageButton(this, null, android.R.attr.borderlessButtonStyle).apply {
            setImageResource(resId)
            contentDescription = desc
            setOnClickListener { action() }
            layoutParams = LinearLayout.LayoutParams(dp(40), dp(40))
        }
        parent.addView(b)
    }

    private fun textTool(parent: LinearLayout, label: String, style: Int = Typeface.NORMAL, action: () -> Unit) {
        val b = Button(this, null, android.R.attr.borderlessButtonStyle).apply {
            text = label
            textSize = 13f
            minWidth = 0
            minimumWidth = 0
            setPadding(dp(8), 0, dp(8), 0)
            setTextColor(Color.parseColor("#0F172A"))
            setTypeface(typeface, style)
            setOnClickListener { action() }
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, dp(40)
            )
        }
        parent.addView(b)
    }

    private fun separator(parent: LinearLayout) {
        parent.addView(View(this).apply {
            setBackgroundColor(Color.parseColor("#B8C2D0"))
            layoutParams = LinearLayout.LayoutParams(dp(1), dp(24)).apply {
                setMargins(dp(4), 0, dp(4), 0)
            }
        })
    }

    private fun View.selectableBackground() {
        val out = TypedValue()
        theme.resolveAttribute(android.R.attr.selectableItemBackground, out, true)
        setBackgroundResource(out.resourceId)
    }

    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()

    private fun toggleSidePanel() {
        showSidePanel = !showSidePanel
        prefs.edit().putBoolean("show_side_panel", showSidePanel).apply()
        sidePanel.visibility = if (showSidePanel) View.VISIBLE else View.GONE
    }

    // =====================================================
    //  التنسيق والتحرير
    // =====================================================

    private fun selection(): Pair<Int, Int>? {
        val s = minOf(editor.selectionStart, editor.selectionEnd)
        val e = maxOf(editor.selectionStart, editor.selectionEnd)
        if (s < 0 || s == e) {
            toast("حدد النص أولًا")
            return null
        }
        return s to e
    }

    private fun toggleStyle(style: Int) {
        val (s, e) = selection() ?: return
        val t = editor.text
        val existing = t.getSpans(s, e, StyleSpan::class.java).filter { it.style == style }
        if (existing.isNotEmpty()) existing.forEach { t.removeSpan(it) }
        else t.setSpan(StyleSpan(style), s, e, Spannable.SPAN_EXCLUSIVE_EXCLUSIVE)
        commit()
    }

    private fun toggleUnderline() {
        val (s, e) = selection() ?: return
        val t = editor.text
        val existing = t.getSpans(s, e, UnderlineSpan::class.java)
        if (existing.isNotEmpty()) existing.forEach { t.removeSpan(it) }
        else t.setSpan(UnderlineSpan(), s, e, Spannable.SPAN_EXCLUSIVE_EXCLUSIVE)
        commit()
    }

    private fun changeBaseSize(delta: Float) {
        baseSize = (baseSize + delta).coerceIn(10f, 48f)
        editor.textSize = baseSize
        prefs.edit().putFloat("font_size", baseSize).apply()
    }

    private fun changeSize(delta: Float) {
        if (editor.selectionStart == editor.selectionEnd) {
            changeBaseSize(delta)
            return
        }
        val (s, e) = selection() ?: return
        val t = editor.text
        val old = t.getSpans(s, e, AbsoluteSizeSpan::class.java)
        val current = old.firstOrNull()?.size?.toFloat() ?: baseSize
        old.forEach { t.removeSpan(it) }
        val newSize = (current + delta).coerceIn(10f, 48f).toInt()
        t.setSpan(AbsoluteSizeSpan(newSize, true), s, e, Spannable.SPAN_EXCLUSIVE_EXCLUSIVE)
        commit()
    }

    private fun pickColor(background: Boolean) {
        val (s, e) = selection() ?: return
        val names = if (background)
            arrayOf("أصفر", "أخضر فاتح", "وردي", "سماوي", "بدون تمييز")
        else
            arrayOf("أسود", "أحمر", "أزرق", "أخضر", "برتقالي", "بنفسجي")
        val colors = if (background)
            intArrayOf(0xFFFFF176.toInt(), 0xFFC5E1A5.toInt(), 0xFFF8BBD0.toInt(), 0xFFB3E5FC.toInt(), 0)
        else
            intArrayOf(0xFF000000.toInt(), 0xFFD32F2F.toInt(), 0xFF1976D2.toInt(),
                0xFF388E3C.toInt(), 0xFFF57C00.toInt(), 0xFF7B1FA2.toInt())

        AlertDialog.Builder(this)
            .setTitle(if (background) "لون التمييز" else "لون الخط")
            .setItems(names) { _, which ->
                val t = editor.text
                if (background) {
                    t.getSpans(s, e, BackgroundColorSpan::class.java).forEach { t.removeSpan(it) }
                    if (colors[which] != 0)
                        t.setSpan(BackgroundColorSpan(colors[which]), s, e, Spannable.SPAN_EXCLUSIVE_EXCLUSIVE)
                } else {
                    t.getSpans(s, e, ForegroundColorSpan::class.java).forEach { t.removeSpan(it) }
                    t.setSpan(ForegroundColorSpan(colors[which]), s, e, Spannable.SPAN_EXCLUSIVE_EXCLUSIVE)
                }
                commit()
            }
            .show()
    }

    private fun clearFormatting() {
        val all = editor.selectionStart == editor.selectionEnd
        val s = if (all) 0 else minOf(editor.selectionStart, editor.selectionEnd)
        val e = if (all) editor.text.length else maxOf(editor.selectionStart, editor.selectionEnd)
        val t = editor.text
        t.getSpans(s, e, StyleSpan::class.java).forEach { t.removeSpan(it) }
        t.getSpans(s, e, UnderlineSpan::class.java).forEach { t.removeSpan(it) }
        t.getSpans(s, e, AbsoluteSizeSpan::class.java).forEach { t.removeSpan(it) }
        t.getSpans(s, e, ForegroundColorSpan::class.java).forEach { t.removeSpan(it) }
        t.getSpans(s, e, BackgroundColorSpan::class.java).forEach { t.removeSpan(it) }
        commit()
    }

    private fun align(alignment: Layout.Alignment) {
        val t = editor.text
        val s = minOf(editor.selectionStart, editor.selectionEnd).coerceAtLeast(0)
        val e = maxOf(editor.selectionStart, editor.selectionEnd).coerceAtLeast(0)
        val start = if (s == 0) 0 else t.lastIndexOf('\n', s - 1) + 1
        var end = t.indexOf('\n', e)
        if (end == -1) end = t.length
        if (start >= end) return
        t.getSpans(start, end, AlignmentSpan::class.java).forEach { t.removeSpan(it) }
        t.setSpan(AlignmentSpan.Standard(alignment), start, end, Spanned.SPAN_PARAGRAPH)
        commit()
    }

    private fun listify(numbered: Boolean) {
        val t = editor.text
        val s = minOf(editor.selectionStart, editor.selectionEnd).coerceAtLeast(0)
        val e = maxOf(editor.selectionStart, editor.selectionEnd).coerceAtLeast(0)
        val start = if (s == 0) 0 else t.lastIndexOf('\n', s - 1) + 1
        var end = t.indexOf('\n', e)
        if (end == -1) end = t.length
        val lines = t.subSequence(start, end).toString().split("\n")
        val offsets = mutableListOf(start)
        var idx = start
        lines.dropLast(1).forEach { idx += it.length + 1; offsets.add(idx) }
        offsets.indices.reversed().forEach {
            t.insert(offsets[it], if (numbered) "${it + 1}. " else "• ")
        }
    }

    private fun insertText(text: String) {
        val pos = editor.selectionStart.coerceAtLeast(0)
        editor.text.insert(pos, text)
    }

    private fun clip(id: Int) {
        editor.requestFocus()
        editor.onTextContextMenuItem(id)
    }

    // =====================================================
    //  بحث واستبدال + إحصائيات
    // =====================================================

    private fun findReplaceDialog() {
        val box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(10), dp(20), 0)
        }
        val findEt = EditText(this).apply { hint = "ابحث عن" }
        val replEt = EditText(this).apply { hint = "استبدل بـ" }
        box.addView(findEt)
        box.addView(replEt)

        val dialog = AlertDialog.Builder(this)
            .setTitle("بحث واستبدال")
            .setView(box)
            .setPositiveButton("بحث التالي", null)
            .setNeutralButton("استبدال الكل", null)
            .setNegativeButton("إغلاق", null)
            .create()
        dialog.show()

        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
            val q = findEt.text.toString()
            if (q.isEmpty()) return@setOnClickListener
            val text = editor.text.toString()
            var i = text.indexOf(q, editor.selectionEnd.coerceAtLeast(0), ignoreCase = true)
            if (i == -1) i = text.indexOf(q, 0, ignoreCase = true)
            if (i == -1) toast("لم يتم العثور على النص")
            else {
                editor.requestFocus()
                editor.setSelection(i, i + q.length)
            }
        }
        dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener {
            val q = findEt.text.toString()
            if (q.isEmpty()) return@setOnClickListener
            val r = replEt.text.toString()
            val t = editor.text
            val positions = mutableListOf<Int>()
            var i = t.toString().indexOf(q, 0, ignoreCase = true)
            while (i != -1) {
                positions.add(i)
                i = t.toString().indexOf(q, i + q.length, ignoreCase = true)
            }
            positions.reversed().forEach { t.replace(it, it + q.length, r) }
            toast("تم استبدال ${positions.size} نتيجة")
        }
    }

    private fun statsDialog() {
        val text = editor.text.toString()
        val words = text.trim().split(Regex("\\s+")).count { it.isNotEmpty() }
        val lines = if (text.isEmpty()) 0 else text.split("\n").size
        AlertDialog.Builder(this)
            .setTitle("إحصائيات المستند")
            .setMessage(
                "الوضع: ${if (isCodeMode) "برمجة ($codeLang)" else "مستند"}\n" +
                    "الكلمات: $words\nالأحرف (مع المسافات): ${text.length}\n" +
                    "الأحرف (بدون مسافات): ${text.count { !it.isWhitespace() }}\nالأسطر: $lines"
            )
            .setPositiveButton("حسنًا", null)
            .show()
    }

    // =====================================================
    //  تراجع / إعادة + إدارة الملفات والحالة
    // =====================================================

    private fun commit() {
        if (restoring) return
        undoStack.addLast(SpannableStringBuilder(lastSnapshot))
        if (undoStack.size > 100) undoStack.removeFirst()
        redoStack.clear()
        lastSnapshot = SpannableStringBuilder(editor.text)
        modified = true
        updateUi()
    }

    private fun undo() {
        if (undoStack.isEmpty()) {
            toast("لا يوجد ما يمكن التراجع عنه")
            return
        }
        restoring = true
        redoStack.addLast(SpannableStringBuilder(editor.text))
        val prev = undoStack.removeLast()
        editor.setText(prev)
        editor.setSelection(editor.text.length)
        lastSnapshot = SpannableStringBuilder(prev)
        restoring = false
        modified = true
        updateUi()
    }

    private fun redo() {
        if (redoStack.isEmpty()) {
            toast("لا يوجد ما يمكن إعادته")
            return
        }
        restoring = true
        undoStack.addLast(SpannableStringBuilder(editor.text))
        val next = redoStack.removeLast()
        editor.setText(next)
        editor.setSelection(editor.text.length)
        lastSnapshot = SpannableStringBuilder(next)
        restoring = false
        modified = true
        updateUi()
    }

    private fun newDocument() {
        restoring = true
        editor.setText("")
        restoring = false
        currentUri = null
        docName = prefs.getString("default_doc_name", "مستند بدون عنوان") ?: "مستند بدون عنوان"
        undoStack.clear()
        redoStack.clear()
        lastSnapshot = SpannableStringBuilder("")
        modified = false
        updateUi()
    }

    private fun confirmDiscard(onConfirmed: () -> Unit) {
        if (!modified) {
            onConfirmed()
            return
        }
        AlertDialog.Builder(this)
            .setTitle("تغييرات غير محفوظة")
            .setMessage("هل تريد تجاهل التغييرات غير المحفوظة؟")
            .setPositiveButton("تجاهل") { _, _ -> onConfirmed() }
            .setNegativeButton("إلغاء", null)
            .show()
    }

    private fun defaultFileName(): String {
        return if (isCodeMode) {
            if (codeLang == "Python") "$docName.py" else "$docName.js"
        } else {
            "$docName.html"
        }
    }

    private fun save() {
        val uri = currentUri
        if (uri != null) writeTo(uri)
        else createLauncher.launch(defaultFileName())
    }

    private fun writeTo(uri: Uri) {
        try {
            val content = if (isCodeMode) {
                editor.text.toString()
            } else {
                Html.toHtml(editor.text, Html.TO_HTML_PARAGRAPH_LINES_CONSECUTIVE)
            }
            contentResolver.openOutputStream(uri, "wt")?.use { out ->
                out.write(content.toByteArray(Charsets.UTF_8))
                out.flush()
            }
            currentUri = uri
            docName = queryDisplayName(uri) ?: docName
            modified = false
            updateUi()
            toast("تم الحفظ بنجاح")
        } catch (e: Exception) {
            toast("تعذر الحفظ: ${e.message}")
        }
    }

    private fun readFrom(uri: Uri) {
        try {
            val raw = contentResolver.openInputStream(uri)?.use { input ->
                input.bufferedReader(Charsets.UTF_8).readText()
            } ?: ""
            val name = queryDisplayName(uri) ?: "مستند"
            val lowerName = name.lowercase(Locale.ROOT)
            if (lowerName.endsWith(".py")) {
                isCodeMode = true
                codeLang = "Python"
            } else if (lowerName.endsWith(".js")) {
                isCodeMode = true
                codeLang = "JavaScript"
            }
            applyEditorModeAndStyle()

            val spanned = if (!isCodeMode && raw.contains("<")) {
                Html.fromHtml(raw, Html.FROM_HTML_MODE_COMPACT)
            } else {
                SpannableStringBuilder(raw)
            }
            restoring = true
            editor.setText(spanned)
            restoring = false
            currentUri = uri
            docName = name.substringBeforeLast(".")
            undoStack.clear()
            redoStack.clear()
            lastSnapshot = SpannableStringBuilder(editor.text)
            modified = false
            updateUi()
            toast("تم فتح الملف")
        } catch (e: Exception) {
            toast("تعذر فتح الملف: ${e.message}")
        }
    }

    private fun queryDisplayName(uri: Uri): String? {
        contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
            if (c.moveToFirst()) {
                val idx = c.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                if (idx >= 0) return c.getString(idx)
            }
        }
        return null
    }

    private fun updateUi() {
        titleText.text = if (modified) "$docName *" else docName
        val text = editor.text.toString()
        val words = if (text.isBlank()) 0 else text.trim().split(Regex("\\s+")).size
        val modeLabel = if (isCodeMode) "برمجة ($codeLang)" else "مستند"
        statusText.text = "$modeLabel   |   الكلمات: $words   |   الأحرف: ${text.length}"
    }

    private fun toast(msg: String) {
        Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()
    }
}
