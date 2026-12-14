"""Shared, palette-aware presentation for the desktop settings window."""

def apply_appearance(window):
    window.resize(1120, 780)
    window.setMinimumSize(900, 560)
    window.scrollArea.setMinimumWidth(246)
    window.scrollArea.setMaximumWidth(246)
    window.body.setFrameShape(window.body.Shape.NoFrame)
    window.scrollArea.setFrameShape(window.scrollArea.Shape.NoFrame)
    window.device_name_view.setMaximumHeight(80)
    window.device_name_view.setWordWrap(True)
    window.device_name_view.setMinimumHeight(44)
    window.setStyleSheet("""
        QMainWindow { background: palette(window); }
        #side_panel_content, #tabs_list_content { background: palette(base); }
        QGroupBox {
            background: palette(base); border: 1px solid palette(midlight);
            border-radius: 12px; margin-top: 16px; padding: 20px 14px 14px;
            font-weight: 600;
        }
        QGroupBox::title { subcontrol-origin: margin; left: 18px; padding: 0 6px; }
        QPushButton, QComboBox { padding: 8px 12px; border-radius: 7px; }
        QPushButton { border: 1px solid palette(midlight); background: palette(button); }
        QPushButton:hover { border-color: palette(highlight); }
        QPushButton:checked, QPushButton[primary="true"] {
            background: palette(highlight); color: palette(highlighted-text);
            border-color: palette(highlight);
        }
        QPushButton:disabled { color: palette(mid); }
        QComboBox { border: 1px solid palette(midlight); background: palette(base); }
        QLineEdit, QDoubleSpinBox { padding: 5px; }
        QLabel[role="heading"] { font-size: 26px; font-weight: 700; }
        QLabel[role="subtitle"] { color: palette(text); padding-bottom: 8px; }
        QLabel[role="status"] {
            background: palette(alternate-base); border-radius: 8px; padding: 12px;
        }
        QSlider::groove:vertical { width: 5px; background: palette(midlight); border-radius: 2px; }
        QSlider::handle:vertical {
            height: 15px; margin: 0 -6px; border-radius: 7px;
            background: palette(highlight); border: 2px solid palette(base);
        }
        QSlider::sub-page:vertical { background: palette(midlight); border-radius: 2px; }
        QSlider::add-page:vertical { background: palette(highlight); border-radius: 2px; }
    """)
    window.body_content.setStyleSheet("")

