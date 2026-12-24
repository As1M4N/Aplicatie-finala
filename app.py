import sys, os, datetime as dt, tempfile
from PySide6.QtCore import Qt, QDate, QSize, QPropertyAnimation, QTimer
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor
from PySide6.QtWidgets import *
from core import Store, to_bani, lei, profit, potential
from ui import *

def button(text, fn, kind=False):
    b = Button(text, "main" if kind is True else kind or "normal"); b.clicked.connect(lambda *_: fn())
    return b

def fade(w, prop=b"windowOpacity", target=None):
    a = QPropertyAnimation(target or w, prop, w); a.setDuration(180); a.setStartValue(0.0); a.setEndValue(1.0); a.start()
    return a

class Chart(QWidget):
    data = []
    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        if not self.data:
            p.setPen(QColor(MUTED)); p.drawText(self.rect(), Qt.AlignCenter, "Graficul apare după prima vânzare."); return
        top = max(max(abs(v) for _, v in self.data), 1); n = len(self.data)
        w = self.width() / n; mid = self.height() / 2
        for i, (label, v) in enumerate(self.data):
            h = abs(v) / top * (mid - 22)
            p.setPen(Qt.NoPen); p.setBrush(QColor(AMBER if v >= 0 else CORAL))
            p.drawRoundedRect(int(i*w+w*.2), int(mid-h if v >= 0 else mid), int(w*.6), max(int(h), 2), 4, 4)
            p.setPen(QColor(MUTED))
            p.drawText(int(i*w), self.height()-18, int(w), 18, Qt.AlignCenter, label)
            p.drawText(int(i*w), 0, int(w), 18, Qt.AlignCenter, f"{v/100:.0f}")

class ProductDialog(QDialog):
    def __init__(self, parent, store, p=None):
        super().__init__(parent); self.setWindowTitle("Produs"); self.setMinimumWidth(420)
        p = p or {}; self.photo = p.get("photo", "")
        f = QFormLayout(self)
        self.name = QLineEdit(p.get("name", ""))
        self.buy = QLineEdit(f"{p.get('buy',0)/100:.2f}"); self.sell = QLineEdit(f"{p.get('sell',0)/100:.2f}")
        self.bought = self.date(p.get("bought")); self.sold_on = self.date(p.get("sold_on"))
        self.status = QComboBox(); self.status.addItems(["În stoc", "Vândut"]); self.status.setCurrentIndex(p.get("sold", 0))
        self.status.currentIndexChanged.connect(lambda i: self.sold_on.setEnabled(i == 1)); self.sold_on.setEnabled(bool(p.get("sold")))
        self.notes = QPlainTextEdit(p.get("notes", "")); self.notes.setMaximumHeight(70)
        self.pic = button("Alege fotografia" if not self.photo else "Schimbă fotografia", self.pick)
        for label, w in [("Nume produs", self.name), ("Fotografie", self.pic), ("Preț achiziție (lei)", self.buy),
                ("Preț vânzare / estimat", self.sell), ("Data achiziției", self.bought), ("Status", self.status),
                ("Data vânzării", self.sold_on), ("Note", self.notes)]:
            f.addRow(label, w)
        f.addRow(button("Renunță", self.reject), button("Salvează", self.accept, "save"))
    def date(self, value):
        d = QDateEdit(QDate.fromString(value, Qt.ISODate) if value else QDate.currentDate())
        d.setCalendarPopup(True); d.setDisplayFormat("dd.MM.yyyy"); return d
    def pick(self):
        path, _ = QFileDialog.getOpenFileName(self, "Fotografie", "", "Imagini (*.png *.jpg *.jpeg *.webp *.bmp)")
        if path: self.photo = path; self.pic.setText(os.path.basename(path))
    def values(self):
        return dict(name=self.name.text().strip(), photo=self.photo, buy=to_bani(self.buy.text()),
            sell=to_bani(self.sell.text()), bought=self.bought.date().toString(Qt.ISODate),
            sold_on=self.sold_on.date().toString(Qt.ISODate), sold=self.status.currentIndex(),
            notes=self.notes.toPlainText())
    def accept(self):
        try:
            if not self.values()["name"]: raise ValueError
        except (ValueError, ArithmeticError):
            QMessageBox.warning(self, "Verifică datele", "Completează numele și sume valide, de ex. 125,50."); return
        super().accept()

class Main(QMainWindow):
    def __init__(self, store):
        super().__init__(); self.s = store; self.setWindowTitle("Inventar"); self.resize(1100, 760)
        root = QWidget(); self.setCentralWidget(root); v = QVBoxLayout(root); v.setContentsMargins(24,20,24,20); v.setSpacing(14)
        head = QHBoxLayout(); title = QLabel("◆  Inventar"); title.setStyleSheet(f"font-size:20pt;font-weight:700;color:{AMBER}")
        self.summary = QLabel(); self.summary.setStyleSheet(f"color:{MUTED}")
        head.addWidget(title); head.addStretch(); head.addWidget(self.summary); v.addLayout(head)
        top = QHBoxLayout(); self.tabs = TabBar()
        top.addWidget(self.tabs, 1); top.addWidget(button("+ Comandă", self.new_order, True))
        menu = QMenu(self)
        for text, fn in [("Redenumește comanda", self.rename), ("Duplică comanda", self.duplicate),
                ("Șterge comanda", self.delete_order), ("Export CSV (Excel)", self.export),
                ("Backup manual", self.backup), ("Restaurează backup", self.restore)]:
            menu.addAction(text).triggered.connect(lambda _=False, f=fn: f())
        m = Button("⚙  Setări"); m.setMenu(menu); top.addWidget(m); v.addLayout(top)

        self.page = QWidget(); v.addWidget(self.page, 1); pv = QVBoxLayout(self.page)
        pv.setContentsMargins(0,0,0,0); pv.setSpacing(14); grid = QGridLayout(); grid.setSpacing(12); self.cards = {}
        titles = [("count","Total produse"),("sold","Vândute"),("unsold","Nevândute"),("invest","Investiție"),("revenue","Încasări"),
                  ("profit","Profit realizat"),("transport","Transport"),("other","Alte cheltuieli"),("net","Profit net"),("potential","Profit potențial")]
        for i, (k, t) in enumerate(titles):
            card = Card(GREEN if k in ("sold","revenue","profit","net") else CORAL if k in ("unsold","transport","other") else AMBER)
            c = QVBoxLayout(card); c.setContentsMargins(16,14,16,14); head = QLabel(t.upper()); head.setStyleSheet(f"color:{MUTED};font-size:8pt;font-weight:700"); c.addWidget(head)
            self.cards[k] = QLabel(); c.addWidget(self.cards[k]); grid.addWidget(card, i//5, i%5)
        pv.addLayout(grid)
        self.chart = Chart(); self.chart.setMinimumHeight(220); pv.addWidget(self.chart)

        self.orderbox = QWidget(); o = QVBoxLayout(self.orderbox); o.setContentsMargins(0,0,0,0)
        bar = QHBoxLayout(); self.search = QLineEdit(); self.search.setPlaceholderText("🔍  Caută după nume…"); self.search.setClearButtonEnabled(True)
        self.filter = QComboBox(); self.filter.addItems(["Toate", "În stoc", "Vândute"])
        self.sort = QComboBox(); self.sort.addItems(["Cele mai noi", "Preț achiziție", "Preț vânzare", "Profit", "Data vânzării"])
        self.search.textChanged.connect(self.fill)
        for c in (self.filter, self.sort): c.currentIndexChanged.connect(self.fill)
        bar.addWidget(self.search, 1); bar.addWidget(self.filter); bar.addWidget(self.sort)
        bar.addWidget(button("+ Adaugă produs", self.edit_new, True)); o.addLayout(bar)
        self.table = Table(0, 7); self.table.setShowGrid(False)
        self.table.setHorizontalHeaderLabels(["Foto","Nume produs","Preț achiziție","Preț vânzare","Status","Data vânzării","Profit"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers); self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.verticalHeader().hide(); self.table.verticalHeader().setDefaultSectionSize(56); self.table.setIconSize(QSize(48,48))
        self.table.cellDoubleClicked.connect(lambda *_: self.edit()); o.addWidget(self.table, 1)
        acts = QHBoxLayout()
        for t, fn in [("Editează", self.edit), ("Marchează vândut", self.mark_sold), ("Șterge", self.delete)]:
            acts.addWidget(button(t, fn, "danger" if t == "Șterge" else "save" if "vândut" in t else "normal"))
        acts.addStretch(); acts.addWidget(QLabel("Cheltuieli suplimentare — Transport:"))
        self.transport = QLineEdit(); self.other = QLineEdit()
        for w, label in ((self.transport, None), (self.other, "Altele:")):
            if label: acts.addWidget(QLabel(label))
            w.setMaximumWidth(100); w.editingFinished.connect(self.save_costs); acts.addWidget(w)
        o.addLayout(acts); pv.addWidget(self.orderbox, 1)
        self.tabs.currentChanged.connect(self.switch); self.reload()

    def oid(self): return self.tabs.tabData(self.tabs.currentIndex())
    def reload(self, select=None):
        self.tabs.blockSignals(True)
        while self.tabs.count(): self.tabs.removeTab(0)
        self.tabs.addTab("Dashboard")
        for o in self.s.orders():
            i = self.tabs.addTab(f'{o["name"]}  ·  {len(self.s.products(o["id"]))}'); self.tabs.setTabData(i, o["id"])
            if o["id"] == select: self.tabs.setCurrentIndex(i)
        self.tabs.blockSignals(False); self.switch()
    def switch(self, *_):
        o = next((o for o in self.s.orders() if o["id"] == self.oid()), None)
        self.orderbox.setVisible(o is not None); self.chart.setVisible(o is None)
        if o:
            self.transport.setText(f"{o['transport']/100:.2f}"); self.other.setText(f"{o['other']/100:.2f}")
        self.refresh()
        effect = QGraphicsOpacityEffect(self.page); self.page.setGraphicsEffect(effect)
        self.anim = fade(self.page, b"opacity", effect)
        self.anim.finished.connect(lambda: self.page.setGraphicsEffect(None))
    def refresh(self):
        s = self.s.stats(self.oid())
        self.summary.setText(f"{'Comanda curentă' if self.oid() else 'Toate comenzile'}:  {s['count']} produse  •  {s['unsold']} în stoc  •  profit net {lei(s['net'])}")
        if self.oid(): self.tabs.setTabText(self.tabs.currentIndex(), next(o["name"] for o in self.s.orders() if o["id"] == self.oid()) + f"  ·  {s['count']}")
        for k, w in self.cards.items():
            w.setText(str(s[k]) if k in ("count","sold","unsold") else lei(s[k]))
            color = CORAL if s[k] < 0 else GREEN if k in ("profit","net") else TEXT
            w.setStyleSheet(f"font-size:17pt;font-weight:700;color:{color}")
        months = {}
        for p in self.s.products():
            if p["sold"]: months[p["sold_on"][:7]] = months.get(p["sold_on"][:7], 0) + profit(p)
        self.chart.data = sorted(months.items())[-12:]; self.chart.update()
        self.fill()
    def fill(self, *_):
        if self.oid() is None: return
        q, f = self.search.text().casefold(), self.filter.currentIndex()
        ps = [p for p in self.s.products(self.oid()) if q in p["name"].casefold() and (f == 0 or p["sold"] == f-1)]
        key = [lambda p: p["id"], lambda p: p["buy"], lambda p: p["sell"], profit, lambda p: p["sold_on"]][self.sort.currentIndex()]
        ps.sort(key=key, reverse=True)
        self.table.setRowCount(len(ps))
        for r, p in enumerate(ps):
            date = dt.date.fromisoformat(p["sold_on"]).strftime("%d.%m.%Y") if p["sold_on"] else "—"
            gain = lei(profit(p)) + (f"  (potențial {lei(potential(p))})" if potential(p) else "")
            for c, text in enumerate(["", p["name"], lei(p["buy"]), lei(p["sell"]), "Vândut" if p["sold"] else "● În stoc", date, gain]):
                it = QTableWidgetItem(text); it.setData(Qt.UserRole, p["id"]); it.setToolTip(p["notes"])
                if not p["sold"]: it.setBackground(QColor("#2A2630"))
                if c == 6 and p["sold"]: it.setForeground(QColor(CORAL if profit(p) < 0 else GREEN))
                if c == 0 and p["photo"]: it.setIcon(QIcon(QPixmap(str(self.s.root/"photos"/p["photo"]))))
                self.table.setItem(r, c, it)
        self.table.resizeColumnsToContents()
        self.table.setColumnWidth(0, 64)

    def current(self):
        r = self.table.currentRow()
        if r < 0: self.say("Selectează mai întâi un produs."); return None
        pid = self.table.item(r, 0).data(Qt.UserRole)
        return next(p for p in self.s.products(self.oid()) if p["id"] == pid)
    def say(self, t): toast(self, t, GREEN if t.startswith("✓") else CORAL)
    def confirm(self, t):
        return QMessageBox.question(self, "Confirmare", t) == QMessageBox.Yes
    def edit_new(self): self.edit(True)
    def edit(self, new=False):
        p = None if new else self.current()
        if not new and not p: return
        d = ProductDialog(self, self.s, p)
        if d.exec():
            try: pid = self.s.save(self.oid(), d.values(), p and p["id"])
            except OSError as e: QMessageBox.warning(self, "Eroare", str(e)); return
            self.refresh(); self.table.flash(pid); self.say("✓ Produs salvat")
    def mark_sold(self):
        p = self.current()
        if not p: return
        value, ok = QInputDialog.getText(self, "Vânzare", "Preț de vânzare (lei):", text=f"{p['sell']/100:.2f}")
        if not ok: return
        try: p.update(sell=to_bani(value), sold=1, sold_on=dt.date.today().isoformat())
        except (ValueError, ArithmeticError): return self.say("Sumă invalidă")
        self.s.save(self.oid(), p, p["id"]); self.refresh(); self.table.flash(p["id"]); self.say("✓ Marcat ca vândut")
    def delete(self):
        p = self.current()
        if p and self.confirm(f"Ștergi produsul „{p['name']}”?"):
            self.table.flash(p["id"], CORAL)
            def remove(pid=p["id"]): self.s.delete(pid); self.refresh(); self.say("✓ Produs șters")
            QTimer.singleShot(350, self, remove)
    def save_costs(self):
        if self.oid() is None: return
        try:
            new = (to_bani(self.transport.text()), to_bani(self.other.text()))
            old = next((o["transport"], o["other"]) for o in self.s.orders() if o["id"] == self.oid())
            if new == old: return
            self.s.costs(self.oid(), *new)
        except (ValueError, ArithmeticError): return self.say("Cheltuială invalidă, nu a fost salvată")
        self.refresh(); self.say("✓ Cheltuieli salvate")
    def ask_name(self, value=""):
        name, ok = QInputDialog.getText(self, "Comandă", "Numele comenzii:", text=value)
        return name.strip() if ok else ""
    def new_order(self):
        name = self.ask_name("Comanda " + dt.date.today().strftime("%d.%m.%Y"))
        if name: self.reload(self.s.add_order(name))
    def need(self):
        if self.oid() is None: self.say("Deschide mai întâi o comandă.")
        return self.oid() is not None
    def rename(self):
        if self.need():
            oid = self.oid(); name = self.ask_name(next(o["name"] for o in self.s.orders() if o["id"] == oid))
            if name: self.s.rename(oid, name); self.reload(oid)
    def duplicate(self):
        if self.need(): self.reload(self.s.duplicate(self.oid()))
    def delete_order(self):
        if self.need() and self.confirm("Ștergi comanda și toate produsele ei?"):
            self.s.delete_order(self.oid()); self.reload()
    def export(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export (din Dashboard: toate comenzile)", "inventar.csv", "CSV (*.csv)")
        if path: self.attempt(lambda: self.s.export(path, self.oid()), "✓ Export realizat")
    def backup(self):
        path, _ = QFileDialog.getSaveFileName(self, "Backup", f"backup_{dt.date.today()}.zip", "ZIP (*.zip)")
        if path: self.attempt(lambda: self.s.backup(path), "✓ Backup salvat")
    def restore(self):
        path, _ = QFileDialog.getOpenFileName(self, "Restaurare", "", "ZIP (*.zip)")
        if path and self.confirm("Datele actuale vor fi înlocuite. Continui?"):
            self.attempt(lambda: self.s.restore(path), "✓ Date restaurate"); self.reload()
    def attempt(self, fn, ok):
        try: fn(); self.say(ok)
        except Exception as e: QMessageBox.warning(self, "Eroare", str(e))
    def closeEvent(self, e):
        self.save_costs(); self.s.auto_backup(); e.accept()

if __name__ == "__main__":
    smoke = "--smoke" in sys.argv
    app = QApplication(sys.argv); app.setStyle("Fusion"); app.setStyleSheet(STYLE); effects = Effects(); app.installEventFilter(effects)
    w = Main(Store(tempfile.mkdtemp() if smoke else None)); w.show()
    if smoke:
        oid = w.s.add_order("Test")
        w.s.save(oid, dict(name="Pulover", photo="", buy=12500, sell=35000, bought="2026-12-01", sold_on="2026-12-02", sold=1, notes=""))
        w.reload(oid); app.processEvents(); w.say("✓ test"); w.table.flash(1); w.search.setFocus(); app.processEvents(); ProductDialog(w, w.s, w.s.products()[0]).values()
        w.grab(); w.reload(); w.grab(); print("UI OK"); sys.exit(0)
    sys.exit(app.exec())
