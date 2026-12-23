import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core.ansi_parser import ANSIParser
from PySide6.QtWidgets import QApplication,QWidget,QVBoxLayout,QMainWindow,QPlainTextEdit
from PySide6.QtCore import QTimer,Qt,QRectF
from app.core.session import TerminalSession
from PySide6.QtGui import QPainter,QTextCursor,QFontDatabase,QTextCharFormat,QColor,QFontMetricsF


_BRIGHT_ANSI_COLORS = {
    "brightblack": "#7f7f7f",
    "brightred": "#ff0000",
    "brightgreen": "#00ff00",
    "brightbrown": "#ffff00",
    "brightblue": "#5c5cff",
    "brightmagenta": "#ff00ff",
    "brightcyan": "#00ffff",
    "brightwhite": "#ffffff",
}


def _terminal_color(color):
    color = _BRIGHT_ANSI_COLORS.get(color, color)
    if len(color) == 6 and all(
        character in "0123456789abcdefABCDEF"
        for character in color
    ):
        color = f"#{color}"
    return QColor(color)


class TerminalWidget(QPlainTextEdit):
    def __init__(self, session,ansi_parser,refresh_callback, resize_callback, parent=None):
        super().__init__(parent)
        self.session = session
        self.ansi_parser = ansi_parser
        self.refresh_callback = refresh_callback
        self.resize_callback = resize_callback
        self.last_terminal_size = None
        self.terminal_cursor = (0, 0)
        self._wheel_remainder = 0
        self._styled_lines = None

        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        font.setPointSize(17)
        self.setFont(font)
        self.document().setDocumentMargin(0)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFocus()
        self.setCursorWidth(0)
        self.setReadOnly(True)

    def resizeEvent(self, event):
        super().resizeEvent(event)

        metrics = QFontMetricsF(self.font())
        cell_width = metrics.horizontalAdvance("M")
        cell_height = self.cursorRect().height()
        if cell_height <= 0:
            cell_height = metrics.lineSpacing()
        if cell_width <= 0 or cell_height <= 0:
            return

        columns = int(self.viewport().width() // cell_width)
        rows = int(self.viewport().height() // cell_height)
        if columns <= 0 or rows <= 0:
            return

        size = (columns, rows)
        if size != self.last_terminal_size:
            self.last_terminal_size = size
            self.resize_callback(columns, rows)

    #single click control
    def mousePressEvent(self, event):
        super().mousePressEvent(event)


    def mouseDoubleClickEvent(self, event):
        super().mouseDoubleClickEvent(event)

    def set_terminal_cursor(self, x, y):
        self.terminal_cursor = (x, y)
        self.viewport().update()

    def paintEvent(self, event):
        super().paintEvent(event)

        if self.ansi_parser.screen.cursor.hidden:
            return

        cursor_rect = self._terminal_cursor_rect()
        if cursor_rect is None:
            return
        if not QRectF(self.viewport().rect()).intersects(cursor_rect):
            return

        painter = QPainter(self.viewport())
        painter.fillRect(cursor_rect, Qt.GlobalColor.white)

    def _terminal_cursor_rect(self):
        x, y = self.terminal_cursor
        y = self.ansi_parser.get_cursor_display_row(y)
        if y is None:
            return None

        block = self.document().findBlockByNumber(y)
        if not block.isValid():
            return None

        x = min(max(x, 0), self.ansi_parser.screen.columns - 1)
        line_cursor = QTextCursor(block)
        line_cursor.setPosition(block.position() + x)
        cursor_rect = self.cursorRect(line_cursor)
        if cursor_rect.height() <= 0:
            return None
        return QRectF(
            cursor_rect.x(),
            cursor_rect.y(),
            2,
            cursor_rect.height()
        )

    def set_styled_lines(self, styled_lines):
        if self._styled_lines == styled_lines:
            return

        old_cursor = self.textCursor()
        anchor = old_cursor.anchor()
        position = old_cursor.position()
        vertical_scroll = self.verticalScrollBar().value()
        horizontal_scroll = self.horizontalScrollBar().value()

        cursor = QTextCursor(self.document())
        cursor.movePosition(QTextCursor.MoveOperation.Start)
        cursor.beginEditBlock()
        cursor.select(QTextCursor.SelectionType.Document)
        cursor.removeSelectedText()

        for y, line in enumerate(styled_lines):
            for cell in line:
                fmt = QTextCharFormat()

                if cell["fg"] != "default":
                    fmt.setForeground(_terminal_color(cell["fg"]))

                if cell["bg"] != "default":
                    fmt.setBackground(_terminal_color(cell["bg"]))

                fmt.setFontWeight(700 if cell["bold"] else 400)
                fmt.setFontItalic(cell["italics"])
                fmt.setFontUnderline(cell["underscore"])

                if cell["reverse"]:
                    fg = cell["fg"]
                    bg = cell["bg"]

                    if fg != "default":
                        fmt.setBackground(_terminal_color(fg))

                    if bg != "default":
                        fmt.setForeground(_terminal_color(bg))

                cursor.insertText(cell["char"], fmt)

            if y < len(styled_lines) - 1:
                cursor.insertBlock()

        cursor.endEditBlock()
        last_position = self.document().characterCount() - 1
        cursor = QTextCursor(self.document())
        cursor.setPosition(min(anchor, last_position))
        cursor.setPosition(
            min(position, last_position),
            QTextCursor.MoveMode.KeepAnchor
        )
        self.setTextCursor(cursor)
        self.verticalScrollBar().setValue(vertical_scroll)
        self.horizontalScrollBar().setValue(horizontal_scroll)
        self._styled_lines = [
            [cell.copy() for cell in line]
            for line in styled_lines
        ]
        self.viewport().update()
        
    #right click control
    def contextMenuEvent(self, event):
        event.accept()

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta:
            self._wheel_remainder += delta
            steps = int(self._wheel_remainder / 120)
            self._wheel_remainder -= steps * 120
            if steps and self.ansi_parser.mouse_tracking_enabled:
                column, row = self._terminal_cell_at(
                    event.position().toPoint()
                )
                direction = 1 if steps > 0 else -1
                for _ in range(abs(steps)):
                    self.session.write(
                        self.ansi_parser.mouse_wheel_sequence(
                            direction,
                            column,
                            row
                        )
                    )
            elif steps and not self.ansi_parser.screen.alternate_screen_active:
                lines = abs(steps) * 3
                if steps > 0:
                    self.ansi_parser.scroll_up(lines)
                else:
                    self.ansi_parser.scroll_down(lines)
                self.refresh_callback()

        event.accept()

    def _terminal_cell_at(self, position):
        metrics = QFontMetricsF(self.font())
        cell_width = metrics.horizontalAdvance("M")
        cell_height = self.cursorRect().height() or metrics.lineSpacing()
        if cell_width <= 0 or cell_height <= 0:
            return 1, 1

        position = self.viewport().mapFrom(self, position)
        column = int(position.x() / cell_width) + 1
        row = int(position.y() / cell_height) + 1
        return (
            min(max(column, 1), self.ansi_parser.screen.columns),
            min(max(row, 1), self.ansi_parser.screen.lines),
        )

    def keyPressEvent(self, event):
        key = event.key()
        text = event.text()
        modifiers = event.modifiers()

        # Arrow keys use SS3 sequences while application-cursor mode is active.
        arrow_keys = {
            Qt.Key.Key_Up: "A",
            Qt.Key.Key_Down: "B",
            Qt.Key.Key_Right: "C",
            Qt.Key.Key_Left: "D",
        }
        if key in arrow_keys:
            final = arrow_keys[key]
            sequence = (
                f"\x1bO{final}"
                if self.ansi_parser.application_cursor_keys
                else f"\x1b[{final}"
            )
            self.session.write(sequence.encode("ascii"))
            event.accept()
            return

        #special keys 
        special_keys = {
            Qt.Key.Key_Return: b"\r",
            Qt.Key.Key_Enter: b"\r",
            Qt.Key.Key_Backspace: b"\x7f",
            Qt.Key.Key_Tab: b"\t",
            Qt.Key.Key_Escape: b"\x1b"
        }
        if key in special_keys:
            self.session.write(special_keys[key])
            event.accept()
            return

        # Ctrl+Shift+C copy method
        if (
            modifiers
            == Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier and key == Qt.Key.Key_C
        ):
            self.copy()
            event.accept()
            return

        #Ctrl+Shift+V paste method
        if(
            modifiers == Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier and key == Qt.Key.Key_V
        ):
            clipboard = QApplication.clipboard()
            text = clipboard.text()

            if text:
                self.session.write(text.encode("utf-8"))

            event.accept()
            return

        #Ctrl+C function
        if(modifiers == Qt.KeyboardModifier.ControlModifier and key == Qt.Key.Key_C):
            self.session.write(b"\x03")
            event.accept()
            return

        # Enter
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.session.write(b"\n")
            event.accept()
            return

        # Backspace
        if key == Qt.Key.Key_Backspace:
            self.session.write(b"\x7f")
            event.accept()
            return

        if text:
            self.session.write(
                text.encode("utf-8")
            )
            event.accept()
            return

        event.ignore()

    
class MainTerminalWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        # Terminal backend
        self.session = TerminalSession()
        self.session.start()

        self.ansi_parser = ANSIParser(columns=80, rows=24)

        self.initUI()
        self.textarea()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.read_terminal_output)
        self.timer.start(50)

    def update_terminal_cursor(self, x, y):
        self.termainlediting.set_terminal_cursor(x, y)

    def initUI(self):
        self.setWindowTitle("D-CATT")

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        self.vertical_layout = QVBoxLayout(central_widget)

        self.setStyleSheet("""
            QMainWindow {
                background-color: black;
            }

            QPlainTextEdit {
                background-color: black;
                border: none;
                font-size: 17px;
                color: white;
            }
        """)

    def textarea(self):
        self.termainlediting = TerminalWidget(
        self.session,
        self.ansi_parser,
        self.render_terminal,
        self.resize_terminal,
        self
    )

        self.vertical_layout.addWidget(
        self.termainlediting
    )

        self.termainlediting.setFocus()

    def render_terminal(self):
        styled_lines = self.ansi_parser.get_styled_display()
        self.termainlediting.set_styled_lines(styled_lines)
        self.update_terminal_cursor(
        self.ansi_parser.screen.cursor.x,
        self.ansi_parser.screen.cursor.y
        )

    def resize_terminal(self, columns, rows):
        self.ansi_parser.resize(columns, rows)
        self.session.resize(rows, columns)

    def keyPressEvent(self, event):
        text = event.text()

        if text:
            self.session.write(text.encode())

        elif event.key()== Qt.Key.Key_Return:
            self.session.write(b"\n")

        elif event.key() == Qt.Key.Key_Backspace:
            self.session.write(b"\x7f")

        event.accept()

    def read_terminal_output(self):
        output = []
        for _ in range(64):
            data = self.session.read(timeout=0)
            if data is None:
                break
            if data == b"":
                self.timer.stop()
                break
            output.append(data)

        if output:
            self.ansi_parser.feed(b"".join(output))
            self.render_terminal()

    def closeEvent(self, event):
        self.timer.stop()
        self.session.close()

        event.accept()


if __name__ == "__main__":
    from runpy import run_path

    run_path(
        str(Path(__file__).resolve().parents[2] / "main.py"),
        run_name="__main__",
    )