"""Lesson 2: colours and fonts live here. Everything is set through the Python/Qt API; there is no CSS."""
from functools import lru_cache
from PySide6.QtGui import QColor, QPalette, QFont

BG = '#f7f7f8'
PANEL = '#f2f3f4'
INK = '#24272a'
MUTED = '#85868d'
ACCENT = '#737ba4'
COLORS = ['#60679b', '#ae8c61', '#698c91', '#a17b96']
CHART_COLORS = ['#c56769', '#63937a', '#668dbb', '#a87eaf']
# Arial for Latin text; Chinese falls back to Microsoft YaHei on Windows, then PingFang on the Mac.
FAMILIES = ['Arial', 'Microsoft YaHei UI', 'Microsoft YaHei', 'PingFang SC']


@lru_cache(maxsize=None)
def font(size, bold=False):
    """Font size in pixels. The UI was designed on the Mac (1 pt = 1 px there); on Windows 1 pt ≈ 1.33 px,
    so point sizes would enlarge the text and overflow the label cards. Pixel sizes keep both platforms
    identical, while Qt still handles system scaling. Results are cached (do not modify the returned
    object), so it is safe to call repeatedly from paintEvent."""
    f = QFont()
    f.setFamilies(FAMILIES)
    f.setPixelSize(size)
    f.setBold(bold)
    return f


def apply_theme(app):
    app.setStyle('Fusion')
    app.setFont(font(12))
    palette = QPalette()
    for role, color in [(QPalette.Window, BG), (QPalette.WindowText, INK),
                        (QPalette.Base, '#ffffff'), (QPalette.Text, INK),
                        (QPalette.Button, '#ffffff'), (QPalette.ButtonText, '#45464a'),
                        (QPalette.Highlight, ACCENT), (QPalette.HighlightedText, '#ffffff')]:
        palette.setColor(role, QColor(color))
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor('#aaaaaf'))
    palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor('#aaaaaf'))
    app.setPalette(palette)


def text_color(widget, color):
    p = widget.palette()
    p.setColor(QPalette.WindowText, QColor(color))
    widget.setPalette(p)
