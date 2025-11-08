# app/ui_theme.py
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QPixmap
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel

# Цветове (можеш да ги пипнеш по вкус)
ACCENT = "#7C4DFF"
CARD_BG = "#151922"
BORDER = "#222735"
TEXT = "#E8EAF0"
SUBTLE = "#9AA3B2"
SUCCESS = "#351c57"
HOVER = "#7943d1"

class HeaderBar(QWidget):
    """Simple header with logo (png/svg) and brand text."""
    def __init__(self, title: str, logo_path: str | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName("header")

        h = QHBoxLayout(self)
        h.setContentsMargins(14, 10, 14, 10)
        h.setSpacing(10)

        # Logo (supports .svg and raster)
        if logo_path:
            if logo_path.lower().endswith(".svg"):
                svg = QSvgWidget(logo_path)
                svg.setFixedSize(24, 24)
                h.addWidget(svg, 0, Qt.AlignmentFlag.AlignVCenter)
            else:
                px = QPixmap(logo_path)
                if not px.isNull():
                    px = px.scaled(24, 24, Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
                    lbl = QLabel()
                    lbl.setObjectName("logo")
                    lbl.setPixmap(px)
                    h.addWidget(lbl, 0, Qt.AlignmentFlag.AlignVCenter)

        title_lbl = QLabel(title)
        title_lbl.setObjectName("brand")
        h.addWidget(title_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
        h.addStretch(1)


def apply_theme(app, *, font_size: int = 10) -> None:
    """Minimal dark style for the entire UI."""
    qss = f"""
    QWidget {{
        background: {CARD_BG};
        color: {TEXT};
        font-size: {font_size + 2}px;
    }}
    QLineEdit, QTextEdit, QTextBrowser {{
        background: #0E121B;
        border: 1px solid {BORDER};
        border-radius: 12px;
        padding: 10px 12px;
        color: {TEXT};
        selection-background-color: {ACCENT};
    }}
    QLineEdit:focus, QTextEdit:focus, QTextBrowser:focus {{
        border: 1px solid {ACCENT};
        background: #111727;
    }}
    QLineEdit[invalid="true"], QTextEdit[invalid="true"] {{
        border: 1px solid #EF4444;
        background-color: rgba(239,68,68,.08);
    }}
    QLabel[role="error"] {{
        color: #F87171;
        font-size: {max(10, font_size)}px;
        margin-top: 4px;
    }}
    QPushButton {{
        border-radius: 12px;
        padding: 10px 16px;
        font-weight: 700;
        border: 1px solid {BORDER};
        background: #0B1A13;
        color: {TEXT};
    }}
    QPushButton:hover {{ background: #21283A; }}
    QPushButton#primary {{ background: {SUCCESS}; color: {TEXT}; }}
    QPushButton#success {{ background: {SUCCESS}; color: {TEXT}; }}
    QPushButton#danger  {{ background: #EF4444; border-color:#EF4444; color:{TEXT}; }}
    QPushButton#orange  {{ background: {SUCCESS}; color:{TEXT}; }}
    QPushButton#orange:hover {{ background:{HOVER}; }}

    QGroupBox {{
        background: {CARD_BG};
        border: 1px solid {BORDER};
        border-radius: 16px;
        margin-top: 22px;
        padding: 16px 16px 14px 16px;
    }}
    QGroupBox::title {{
        color: {TEXT};
        subcontrol-origin: margin;
        subcontrol-position: top left;
        left: 12px;
        bottom: -12px;
        padding: 2px 8px;
        background: transparent;
        border-radius: 12px;
        font-weight: 900;
        letter-spacing: .2px;
    }}
    QProgressBar {{
        background:#0E121B;
        border:1px solid {BORDER};
        border-radius: 12px;
        height: 18px; color:{TEXT};
        text-align: center;
    }}
    QProgressBar::chunk {{ background:{ACCENT}; border-radius: 12px; }}

    /* Header bar */
    #header {{
        background: #0f172a;
        border: 1px solid #334155;
        border-radius: 12px;
        margin-bottom: 10px;
    }}
    #header #brand {{ font-size: 18px; font-weight: 700; letter-spacing: .3px; }}
    """

    app.setStyle("Fusion")
    f = QFont()
    f.setPointSize(font_size)
    app.setFont(f)
    app.setStyleSheet(qss)
