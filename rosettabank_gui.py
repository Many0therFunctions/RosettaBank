#!/usr/bin/env python3
"""
RosettaBank GUI — PySide6 frontend for the brain wallet derivation.
Run: python rosettabank_gui.py
"""

import hashlib
import sys

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QFormLayout, QLabel, QLineEdit, QComboBox, QSpinBox, QPushButton,
    QPlainTextEdit, QMessageBox, QGroupBox, QSizePolicy
)
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtCore import Qt, QTimer

from rosettabank import derive_all, ALLOWED_ALGOS

# ---------------------------------------------------------------------------
# Color palette — change these to retheme the entire app
# ---------------------------------------------------------------------------

PALETTE = {
    "bg":          "#1c2333",  # deep navy (blazer)
    "surface":     "#242e42",  # slightly lighter panel
    "accent":      "#a8c8e8",  # pastel blue (tie/ribbon)
    "accent_dark": "#7a9cb8",  # pressed/hover accent
    "text":        "#f0ece4",  # warm cream white
    "text_dim":    "#8899aa",  # muted blue-gray
    "border":      "#2e3a50",  # subtle border
    "input_bg":    "#1a2030",  # input field background
    "output_bg":   "#141a28",  # output panel background
    "output_text": "#e8e4d8",  # soft cream (not neon green)
    "btn_bg":      "#a8c8e8",  # button background (pastel blue)
    "btn_text":    "#1c2333",  # button text (dark navy on light)
    "btn_hover":   "#b8d4e8",  # button hover
    "btn_pressed": "#8ab0d0",  # button pressed
}


def build_qss(p: dict) -> str:
    """Generate the Qt stylesheet from the palette dict."""
    return f"""
QMainWindow, QWidget {{
    background-color: {p["bg"]};
    color: {p["text"]};
    font-size: 14px;
}}

QGroupBox {{
    border: 1px solid {p["border"]};
    border-radius: 8px;
    margin-top: 14px;
    padding-top: 18px;
    font-weight: bold;
    font-size: 13px;
    color: {p["text_dim"]};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 14px;
    padding: 0 6px;
}}

QLabel {{
    color: {p["text"]};
}}

QLineEdit, QSpinBox, QComboBox {{
    background-color: {p["input_bg"]};
    border: 1px solid {p["border"]};
    border-radius: 6px;
    padding: 9px 14px;
    color: {p["text"]};
    font-size: 14px;
    selection-background-color: {p["accent_dark"]};
}}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{
    border: 1px solid {p["accent"]};
}}
QComboBox::drop-down {{
    border: none;
    width: 30px;
}}
QComboBox QAbstractItemView {{
    background-color: {p["surface"]};
    color: {p["text"]};
    selection-background-color: {p["accent_dark"]};
    border: 1px solid {p["border"]};
}}

QPushButton {{
    background-color: {p["btn_bg"]};
    color: {p["btn_text"]};
    border: none;
    border-radius: 6px;
    padding: 12px 24px;
    font-size: 15px;
    font-weight: bold;
}}
QPushButton:hover {{
    background-color: {p["btn_hover"]};
}}
QPushButton:pressed {{
    background-color: {p["btn_pressed"]};
}}

QPushButton#copyBtn {{
    background-color: transparent;
    color: {p["text_dim"]};
    border: 1px solid {p["border"]};
    padding: 5px 14px;
    font-size: 12px;
    font-weight: normal;
    border-radius: 4px;
}}
QPushButton#copyBtn:hover {{
    color: {p["accent"]};
    border-color: {p["accent"]};
}}

QPlainTextEdit {{
    background-color: {p["output_bg"]};
    color: {p["output_text"]};
    border: 1px solid {p["border"]};
    border-radius: 6px;
    font-family: "JetBrains Mono", "Fira Code", "Cascadia Code", "DejaVu Sans Mono", monospace;
    font-size: 13px;
    padding: 10px;
}}
"""


# ---------------------------------------------------------------------------
# Algorithms
# ---------------------------------------------------------------------------

def get_algorithms() -> list[str]:
    algos = []
    for name in sorted(hashlib.algorithms_available):
        try:
            hashlib.new(name, b"test")
            algos.append(name)
        except (ValueError, TypeError):
            pass
    return algos


# ---------------------------------------------------------------------------
# Output panel widget
# ---------------------------------------------------------------------------

class OutputPanel(QWidget):
    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # Title row
        title_row = QHBoxLayout()
        label = QLabel(title)
        label.setStyleSheet(f"font-weight: bold; color: {PALETTE['text_dim']}; font-size: 13px;")
        title_row.addWidget(label)
        title_row.addStretch()

        self.copy_btn = QPushButton("Copy")
        self.copy_btn.setObjectName("copyBtn")
        self.copy_btn.setCursor(Qt.PointingHandCursor)
        self.copy_btn.clicked.connect(self._copy)
        title_row.addWidget(self.copy_btn)
        layout.addLayout(title_row)

        # Text area
        self.text_edit = QPlainTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setMinimumHeight(90)
        self.text_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.text_edit.setPlaceholderText("—")
        layout.addWidget(self.text_edit)

    def set_text(self, text: str):
        self.text_edit.setPlainText(text)

    def _copy(self):
        text = self.text_edit.toPlainText().strip()
        QApplication.clipboard().setText(text)
        self.copy_btn.setText("✓ Copied")
        QTimer.singleShot(1500, lambda: self.copy_btn.setText("Copy"))


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------

class RosettaBankWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("RosettaBank")
        self.setMinimumSize(720, 640)
        self.resize(820, 720)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setSpacing(16)
        main_layout.setContentsMargins(24, 24, 24, 24)

        # --- Header ---
        header = QLabel("RosettaBank")
        header.setStyleSheet(f"font-size: 26px; font-weight: bold; color: {PALETTE['accent']};")
        header.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(header)

        subtitle = QLabel("One passphrase. Every chain. Just your mind.")
        subtitle.setStyleSheet(f"color: {PALETTE['text_dim']}; font-size: 12px;")
        subtitle.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(subtitle)

        # --- Input group ---
        input_group = QGroupBox("Secrets  —  memorize all three, write none down")
        form = QFormLayout(input_group)
        form.setSpacing(14)
        form.setLabelAlignment(Qt.AlignRight)

        # Passphrase row (with show/hide)
        pp_row = QHBoxLayout()
        self.passphrase_edit = QLineEdit()
        self.passphrase_edit.setEchoMode(QLineEdit.Password)
        self.passphrase_edit.setPlaceholderText("Your passphrase (any language, make it long…)")
        pp_row.addWidget(self.passphrase_edit, stretch=1)

        self.show_btn = QPushButton("Show")
        self.show_btn.setFixedWidth(52)
        self.show_btn.setStyleSheet(
            f"padding: 9px; background-color: {PALETTE['surface']}; "
            f"color: {PALETTE['text_dim']}; border: 1px solid {PALETTE['border']}; "
            f"border-radius: 6px; font-size: 12px;"
        )
        self.show_btn.clicked.connect(self._toggle_show)
        pp_row.addWidget(self.show_btn)

        pp_container = QWidget()
        pp_container.setLayout(pp_row)
        form.addRow("Passphrase:", pp_container)

        # Algorithm
        self.algo_combo = QComboBox()
        self.algo_combo.addItems(ALLOWED_ALGOS)
        self.algo_combo.setCurrentText("sha512")
        form.addRow("Algorithm:", self.algo_combo)

        # Iterations
        self.iter_spin = QSpinBox()
        self.iter_spin.setRange(1, 99_999_999)
        self.iter_spin.setValue(10000)
        form.addRow("Iterations:", self.iter_spin)

        main_layout.addWidget(input_group, 0)

        # --- Generate button ---
        self.gen_btn = QPushButton("Derive Seed Phrases")
        self.gen_btn.setCursor(Qt.PointingHandCursor)
        self.gen_btn.setMinimumHeight(48)
        self.gen_btn.clicked.connect(self._generate)
        main_layout.addWidget(self.gen_btn, 0)

        # --- Output group (absorbs all extra space on resize) ---
        out_group = QGroupBox("Derived Seed Phrases")
        out_layout = QVBoxLayout(out_group)
        out_layout.setSpacing(12)

        self.out_bip39_24 = OutputPanel("Bitcoin / Ethereum / Solana  ·  24-word BIP-39")
        self.out_bip39_12 = OutputPanel("Compact Backup  ·  12-word BIP-39")
        self.out_monero = OutputPanel("Monero  ·  25-word mnemonic")

        out_layout.addWidget(self.out_bip39_24, 1)
        out_layout.addWidget(self.out_bip39_12, 1)
        out_layout.addWidget(self.out_monero, 1)

        main_layout.addWidget(out_group, 1)

    def _toggle_show(self):
        if self.passphrase_edit.echoMode() == QLineEdit.Password:
            self.passphrase_edit.setEchoMode(QLineEdit.Normal)
            self.show_btn.setText("Hide")
        else:
            self.passphrase_edit.setEchoMode(QLineEdit.Password)
            self.show_btn.setText("Show")

    def _generate(self):
        passphrase = self.passphrase_edit.text().strip()
        if not passphrase:
            QMessageBox.warning(self, "RosettaBank", "Enter a passphrase.")
            return

        algo = self.algo_combo.currentText()
        iterations = self.iter_spin.value()

        try:
            results = derive_all(passphrase, algo, iterations)
        except Exception as e:
            QMessageBox.critical(self, "RosettaBank", f"Derivation failed:\n{e}")
            return

        self.out_bip39_24.set_text(results["bip39_24"])
        self.out_bip39_12.set_text(results["bip39_12"])
        self.out_monero.set_text(results["monero_25"])

        # Show root hash in status bar for verification
        self.statusBar().showMessage(
            f"Root: {results['root_hash_hex'][:32]}…  ({algo}, {iterations} rounds)", 8000
        )


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(build_qss(PALETTE))

    # Use a good monospace font if available
    mono_fonts = ["JetBrains Mono", "Fira Code", "Cascadia Code", "DejaVu Sans Mono"]
    available = QFontDatabase().families()
    for f in mono_fonts:
        if f in available:
            app.setFont(QFont(f, 11))
            break

    window = RosettaBankWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
