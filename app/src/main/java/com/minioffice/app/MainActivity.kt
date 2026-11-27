package com.minioffice.app

import android.os.Bundle
import android.widget.Button
import android.widget.EditText
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity

class MainActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        val editor = findViewById<EditText>(R.id.editorEditText)
        val saveBtn = findViewById<Button>(R.id.saveButton)

        saveBtn.setOnClickListener {
            val text = editor.text.toString()
            if (text.isNotEmpty()) {
                Toast.makeText(this, "تم حفظ النص بنجاح!", Toast.LENGTH_SHORT).show()
            } else {
                Toast.makeText(this, "يرجى كتابة نص أولاً", Toast.LENGTH_SHORT).show()
            }
        }
    }
}
