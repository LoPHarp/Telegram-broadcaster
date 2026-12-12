"""Makes the Telegram markup readable in the editor: **bold** looks bold, markers are dimmed,
the braces and bars of {a|b} substitutions are coloured."""
import re

from PySide6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat

_RULES = [
    (re.compile(r"(\*\*)(.+?)(\*\*)"), "bold"),
    (re.compile(r"(__)(.+?)(__)"), "italic"),
    (re.compile(r"(\[)([^\]]+)(\]\([^)\s]+\))"), "link"),
]


class MarkupHighlighter(QSyntaxHighlighter):
    def __init__(self, doc):
        super().__init__(doc)
        self.marker = QTextCharFormat()
        self.marker.setForeground(QColor("#6C6D72"))
        self.bold = QTextCharFormat()
        self.bold.setFontWeight(QFont.Weight.Bold)
        self.italic = QTextCharFormat()
        self.italic.setFontItalic(True)
        self.link = QTextCharFormat()
        self.link.setForeground(QColor("#3FA9F5"))
        self.spin = QTextCharFormat()
        self.spin.setForeground(QColor("#D9B45A"))
        self.spin.setFontWeight(QFont.Weight.Bold)

    def highlightBlock(self, text):
        def u(i):  # Python index → UTF-16 offset used by Qt (emoji take two units)
            return len(text[:i].encode("utf-16-le")) // 2

        for rx, kind in _RULES:
            for m in rx.finditer(text):
                for g, fmt in ((1, self.marker), (2, getattr(self, kind)), (3, self.marker)):
                    self.setFormat(u(m.start(g)), u(m.end(g)) - u(m.start(g)), fmt)
        for i in _spin_marks(text):
            self.setFormat(u(i), u(i + 1) - u(i), self.spin)


def _spin_marks(text: str) -> list[int]:
    """Positions of «{», «|», «}» that belong to substitutions (a group needs a closing brace and a bar)."""
    out, stack = [], []  # stack of (open index, [bar indexes])
    for i, c in enumerate(text):
        if c == "{":
            stack.append((i, []))
        elif c == "|" and stack:
            stack[-1][1].append(i)
        elif c == "}" and stack:
            start, bars = stack.pop()
            if bars:
                out += [start, *bars, i]
    return out
