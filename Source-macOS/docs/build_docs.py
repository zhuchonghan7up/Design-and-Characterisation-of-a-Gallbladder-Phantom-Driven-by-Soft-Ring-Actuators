"""Convert the Markdown documents to HTML that opens with a double-click; documentation only, not part of the app UI."""
import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QTextDocument, QFont


def main():
    app = QApplication([])
    root = Path(__file__).resolve().parents[1]
    for path in root.glob('*.md'):
        doc = QTextDocument()
        doc.setDefaultFont(QFont('Arial',13))
        doc.setMarkdown(path.read_text(encoding='utf-8'))
        markup = doc.toHtml()
        style = '''<style>
body{max-width:1000px;margin:40px auto;padding:0 28px 70px;color:#24312f;background:#fafbf9;line-height:1.85;font-family:"Segoe UI","Microsoft YaHei",-apple-system,"PingFang SC",Arial,sans-serif!important}
p,li{font-size:16px!important;line-height:1.85!important}h1{font-size:32px;margin:28px 0}h2{font-size:25px;margin-top:40px;border-bottom:1px solid #d7dfdb;padding-bottom:8px}h3{font-size:20px;margin-top:28px}table{width:100%;border-collapse:collapse;background:white;margin:18px 0}td,th{border:1px solid #d9e1de;padding:8px;vertical-align:top}pre{padding:16px;background:#edf1ef;border-radius:6px;overflow-x:auto;line-height:1.5}a{color:#396e79}nav{padding:14px;background:#e9eeec;border-radius:8px;font-size:15px}.note{color:#647a72;font-size:14px}
</style>'''
        markup = markup.replace('</head>',style+'</head>')
        start=markup.index('>',markup.index('<body'))+1
        nav='<nav><a href="README.html">Start</a> · <a href="User_Guide.html">User guide</a> · <a href="Learning_Guide.html">Learning guide</a> · <a href="Release_Notes.html">Release notes</a> · <a href="Verification.html">Verification</a></nav>'
        markup=markup[:start]+nav+markup[start:]
        path.with_suffix('.html').write_text(markup, encoding='utf-8')
        print(path.with_suffix('.html').name)


if __name__=='__main__':main()
