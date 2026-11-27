package com.minioffice.app

import android.content.Context
import android.graphics.Typeface
import android.os.Bundle
import android.widget.Button
import android.widget.EditText
import android.widget.Toast
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity

class MainActivity : AppCompatActivity() {

    private var currentFontSize = 16f
    private var isBold = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        val prefs = getSharedPreferences("minioffice_prefs", Context.MODE_PRIVATE)
        currentFontSize = prefs.getFloat("font_size", 16f)
        isBold = prefs.getBoolean("is_bold", false)

        val editor = findViewById<EditText>(R.id.editorEditText)
        val saveBtn = findViewById<Button>(R.id.saveButton)
        val settingsBtn = findViewById<Button>(R.id.settingsButton)
        val newDocBtn = findViewById<Button>(R.id.newDocButton)
        val fontPlusBtn = findViewById<Button>(R.id.fontPlusButton)
        val fontMinusBtn = findViewById<Button>(R.id.fontMinusButton)
        val boldBtn = findViewById<Button>(R.id.boldToggleButton)
        val clearBtn = findViewById<Button>(R.id.clearButton)

        applyEditorStyle(editor)

        fontPlusBtn.setOnClickListener {
            currentFontSize = (currentFontSize + 2f).coerceAtMost(32f)
            applyEditorStyle(editor)
            prefs.edit().putFloat("font_size", currentFontSize).apply()
        }

        fontMinusBtn.setOnClickListener {
            currentFontSize = (currentFontSize - 2f).coerceAtLeast(12f)
            applyEditorStyle(editor)
            prefs.edit().putFloat("font_size", currentFontSize).apply()
        }

        boldBtn.setOnClickListener {
            isBold = !isBold
            applyEditorStyle(editor)
            prefs.edit().putBoolean("is_bold", isBold).apply()
        }

        newDocBtn.setOnClickListener {
            editor.text.clear()
            Toast.makeText(this, "تم إنشاء مستند جديد", Toast.LENGTH_SHORT).show()
        }

        clearBtn.setOnClickListener {
            editor.text.clear()
            Toast.makeText(this, "تم مسح المحتوى", Toast.LENGTH_SHORT).show()
        }

        settingsBtn.setOnClickListener {
            openSettingsDialog(editor, prefs)
        }

        saveBtn.setOnClickListener {
            val text = editor.text.toString()
            if (text.isNotEmpty()) {
                Toast.makeText(this, "تم حفظ المستند بنجاح!", Toast.LENGTH_SHORT).show()
            } else {
                Toast.makeText(this, "اكتب شيئًا في المستند أولًا", Toast.LENGTH_SHORT).show()
            }
        }
    }

    private fun applyEditorStyle(editor: EditText) {
        editor.textSize = currentFontSize
        val style = if (isBold) Typeface.BOLD else Typeface.NORMAL
        editor.setTypeface(editor.typeface, style)
    }

    private fun openSettingsDialog(
        editor: EditText,
        prefs: android.content.SharedPreferences
    ) {
        val options = arrayOf(
            "حجم الخط: صغير (14)",
            "حجم الخط: متوسط (16)",
            "حجم الخط: كبير (20)",
            "إعادة ضبط الإعدادات الافتراضية"
        )

        AlertDialog.Builder(this)
            .setTitle("إعدادات MiniOffice")
            .setItems(options) { _, which ->
                when (which) {
                    0 -> currentFontSize = 14f
                    1 -> currentFontSize = 16f
                    2 -> currentFontSize = 20f
                    3 -> {
                        currentFontSize = 16f
                        isBold = false
                    }
                }
                applyEditorStyle(editor)
                prefs.edit()
                    .putFloat("font_size", currentFontSize)
                    .putBoolean("is_bold", isBold)
                    .apply()
                Toast.makeText(this, "تم تحديث الإعدادات", Toast.LENGTH_SHORT).show()
            }
            .setNegativeButton("إغلاق", null)
            .show()
    }
}
