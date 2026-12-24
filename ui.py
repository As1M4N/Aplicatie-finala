"""Tema Midnight Navy și componentele animate."""
from PySide6.QtCore import Qt, QObject, QEvent, QTimer, QVariantAnimation, QPropertyAnimation, QRectF, QPoint
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import *

BG, PANEL, HOVER, LINE = "#0B1120", "#131C31", "#1F2A47", "#26334D"
AMBER, CORAL, GREEN, TEXT, MUTED = "#F59E0B", "#F97316", "#10B981", "#F8FAFC", "#94A3B8"

STYLE = f"""
QWidget{{background:{BG};color:{TEXT};font:10pt 'Segoe UI'}}
QLabel{{background:transparent}}
QFrame#card QLabel{{background:transparent}}
QLineEdit,QComboBox,QDateEdit,QPlainTextEdit{{background:{PANEL};border:1px solid {LINE};border-radius:9px;padding:7px;selection-background-color:{CORAL}}}
QComboBox QAbstractItemView,QMenu,QCalendarWidget QWidget{{background:{PANEL};color:{TEXT};selection-background-color:{HOVER}}}
QMenu{{border:1px solid {LINE};padding:6px}} QMenu::item{{padding:8px 22px;border-radius:6px}} QMenu::item:selected{{background:{HOVER};color:{AMBER}}}
QTableWidget{{background:{PANEL};border:1px solid {LINE};border-radius:12px;gridline-color:{LINE};selection-background-color:#33406B;selection-color:{TEXT}}}
QHeaderView,QHeaderView::section{{background:{PANEL};color:{MUTED}}}
QHeaderView::section{{border:0;border-bottom:1px solid {LINE};padding:10px;font-weight:600}}
QScrollBar:vertical{{background:{BG};width:10px}} QScrollBar::handle:vertical{{background:{LINE};border-radius:5px;min-height:30px}}
QScrollBar::add-line,QScrollBar::sub-line{{height:0;width:0}}
"""

def mix(a, b, t):
    a, b = QColor(a), QColor(b)
    return QColor(*(round(x + (y - x) * t) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3]))).name()

def animate(owner, start, end, fn, ms=180):
    a = QVariantAnimation(owner); a.setStartValue(float(start)); a.setEndValue(float(end)); a.setDuration(ms)
    a.valueChanged.connect(fn); a.start()
    return a

class Button(QPushButton):
    KINDS = {"main": (AMBER, CORAL, BG), "save": (GREEN, "#34D399", BG),
             "normal": (PANEL, HOVER, TEXT), "danger": (PANEL, "#4A2230", "#FDA4AF")}
    def __init__(self, text, kind="normal"):
        super().__init__(text); self.kind = kind; self.t = 0; self.anim = None
        self.setCursor(Qt.PointingHandCursor); self.paint_style()
        self.pressed.connect(self.paint_style); self.released.connect(self.paint_style)
    def paint_style(self, t=None):
        if t is not None: self.t = t
        a, b, fg = self.KINDS[self.kind]; bg = mix(a, b, self.t); pad = "9px 15px 7px 17px"
        if self.isDown(): bg = mix(bg, BG, .25)
        else: pad = "8px 16px"
        self.setStyleSheet(f"QPushButton{{background:{bg};color:{fg};border:1px solid {mix(LINE, AMBER, self.t)};"
                           f"border-radius:10px;padding:{pad};font-weight:600}}")
    def fade_to(self, end):
        if self.anim: self.anim.stop()
        self.anim = animate(self, self.t, end, self.paint_style)
    def enterEvent(self, e): self.fade_to(1); super().enterEvent(e)
    def leaveEvent(self, e): self.fade_to(0); super().leaveEvent(e)

class Card(QFrame):
    def __init__(self, accent=AMBER):
        super().__init__(); self.accent = accent; self.t = 0; self.anim = None
        self.setObjectName("card"); self.setCursor(Qt.PointingHandCursor); self.paint_style(0)
    def paint_style(self, t):
        self.t = t
        self.setStyleSheet(f"QFrame#card{{background:{mix(PANEL, HOVER, t)};border:1px solid {mix(LINE, self.accent, t)};"
                           f"border-left:3px solid {self.accent};border-radius:14px}}")
    def fade_to(self, end):
        if self.anim: self.anim.stop()
        self.anim = animate(self, self.t, end, self.paint_style)
    def enterEvent(self, e): self.fade_to(1)
    def leaveEvent(self, e): self.fade_to(0)

class Levels(QObject):
    """Valori între 0 și 1 care se apropie treptat de o țintă."""
    def __init__(self, owner, redraw):
        super().__init__(owner); self.v = {}; self.target = None; self.redraw = redraw
        self.timer = QTimer(self); self.timer.timeout.connect(self.step)
    def hover(self, key):
        if key != self.target:
            self.target = key
            if key is not None: self.v.setdefault(key, 0)
            self.timer.start(16)
    def step(self):
        busy = False
        for k, x in list(self.v.items()):
            goal = 1 if k == self.target else 0
            x = min(goal, x + .12) if goal > x else max(goal, x - .1)
            self.v[k] = x; busy |= x != goal
        self.redraw()
        if not busy: self.timer.stop()

class TabBar(QTabBar):
    def __init__(self):
        super().__init__(); self.setMouseTracking(True); self.setExpanding(False); self.setUsesScrollButtons(True)
        self.setFocusPolicy(Qt.ClickFocus); self.setCursor(Qt.PointingHandCursor); self.levels = Levels(self, self.update)
    def tabSizeHint(self, i):
        return self.fontMetrics().size(0, self.tabText(i)).grownBy(self.margins())
    def margins(self):
        from PySide6.QtCore import QMargins
        return QMargins(22, 12, 22, 12)
    def mouseMoveEvent(self, e):
        i = self.tabAt(e.position().toPoint()); self.levels.hover(i if i >= 0 else None); super().mouseMoveEvent(e)
    def leaveEvent(self, e): self.levels.hover(None)
    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        for i in range(self.count()):
            r = self.tabRect(i).adjusted(2, 2, -2, -2); on = i == self.currentIndex()
            p.setPen(Qt.NoPen); p.setBrush(QColor(HOVER if on else mix(PANEL, HOVER, self.levels.v.get(i, 0))))
            p.drawRoundedRect(QRectF(r), 10, 10)
            if on: p.setBrush(QColor(AMBER)); p.drawRoundedRect(r.x()+10, r.bottom()-3, r.width()-20, 3, 1, 1)
            p.setPen(QColor(AMBER if on else mix(MUTED, TEXT, self.levels.v.get(i, 0))))
            p.drawText(r, Qt.AlignCenter, self.tabText(i))

class RowPaint(QStyledItemDelegate):
    def __init__(self, table): super().__init__(table); self.table = table
    def paint(self, p, option, index):
        super().paint(p, option, index)
        pid = index.data(Qt.UserRole); t = self.table.levels.v.get(pid, 0)
        if t: p.fillRect(option.rect, QColor(249, 115, 22, int(40*t)))
        color, a = self.table.flashes.get(pid, (GREEN, 0))
        if a > 0: c = QColor(color); c.setAlphaF(a*.45); p.fillRect(option.rect, c)

class Table(QTableWidget):
    def __init__(self, *a):
        super().__init__(*a); self.flashes = {}; self.levels = Levels(self, self.viewport().update)
        self.setMouseTracking(True); self.viewport().setCursor(Qt.PointingHandCursor); self.setItemDelegate(RowPaint(self))
    def mouseMoveEvent(self, e):
        it = self.itemAt(e.position().toPoint()); self.levels.hover(it.data(Qt.UserRole) if it else None); super().mouseMoveEvent(e)
    def leaveEvent(self, e): self.levels.hover(None); super().leaveEvent(e)
    def flash(self, pid, color=GREEN):
        def step(a): self.flashes[pid] = (color, a); self.viewport().update()
        animate(self, 1, 0, step, 900)

class Effects(QObject):
    """Contur luminos pe câmpul activ și apariție lină a ferestrelor."""
    def eventFilter(self, w, e):
        kind = e.type()
        if kind in (QEvent.FocusIn, QEvent.FocusOut) and isinstance(w, (QLineEdit, QComboBox, QDateEdit, QPlainTextEdit)):
            name = next(c.__name__ for c in (QLineEdit, QComboBox, QDateEdit, QPlainTextEdit) if isinstance(w, c))
            def step(t, w=w, name=name): w.setStyleSheet(f"{name}{{border:1px solid {mix(LINE, AMBER, t)}}}")
            on = kind == QEvent.FocusIn
            animate(w, not on, on, step)
        elif kind == QEvent.Show and isinstance(w, QDialog):
            a = QPropertyAnimation(w, b"windowOpacity", w); a.setDuration(220); a.setStartValue(0.0); a.setEndValue(1.0); a.start()
        return False

def toast(window, text, color=GREEN):
    old = getattr(window, "_toast", None)
    if old: old.hide()
    t = window._toast = QLabel(text, window)
    t.setStyleSheet(f"background:{HOVER};color:{TEXT};border:1px solid {color};border-left:5px solid {color};border-radius:10px;padding:14px 20px")
    t.adjustSize(); t.move(window.width()-t.width()-24, window.height()-t.height()-24)
    effect = QGraphicsOpacityEffect(t); t.setGraphicsEffect(effect); t.show(); t.raise_()
    def step(v, e=effect): e.setOpacity(min(1.0, v))
    a = animate(t, 0, 1, step, 220)
    def leave(t=t):
        out = animate(t, 1, 0, step, 400); out.finished.connect(t.hide)
    QTimer.singleShot(2400, t, leave)
