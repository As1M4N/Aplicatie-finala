import sqlite3, os, shutil, uuid, zipfile, csv, datetime as dt
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP

def to_bani(s):
    s = str(s).strip().replace(" ", "").replace(",", ".") or "0"
    v = Decimal(s)
    if not v.is_finite() or v < 0: raise ValueError("Sumă invalidă")
    return int((v * 100).quantize(Decimal(1), ROUND_HALF_UP))

def lei(b): return f"{b/100:,.2f}".translate(str.maketrans(",.", ".,")) + " lei"
def profit(p): return p["sell"] - p["buy"] if p["sold"] else 0
def potential(p): return p["sell"] - p["buy"] if not p["sold"] and p["sell"] else 0

FIELDS = ("name", "photo", "buy", "sell", "bought", "sold_on", "sold", "notes")

class Store:
    def __init__(self, root=None):
        self.root = Path(root or os.environ.get("INVENTAR_DATA") or
                         Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Inventar_App")
        (self.root / "photos").mkdir(parents=True, exist_ok=True)
        self.open()

    def open(self):
        self.db = sqlite3.connect(self.root / "inventar.db")
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, name TEXT NOT NULL,
          transport INTEGER DEFAULT 0, other INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY,
          order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
          name TEXT, photo TEXT, buy INTEGER, sell INTEGER, bought TEXT, sold_on TEXT,
          sold INTEGER, notes TEXT);""")

    def run(self, sql, *a):
        with self.db: return self.db.execute(sql, a).lastrowid
    def rows(self, sql, *a): return [dict(r) for r in self.db.execute(sql, a)]
    def orders(self): return self.rows("SELECT * FROM orders ORDER BY id")
    def add_order(self, name): return self.run("INSERT INTO orders(name) VALUES(?)", name)
    def rename(self, oid, name): self.run("UPDATE orders SET name=? WHERE id=?", name, oid)
    def delete_order(self, oid): self.run("DELETE FROM orders WHERE id=?", oid)
    def costs(self, oid, t, o): self.run("UPDATE orders SET transport=?, other=? WHERE id=?", t, o, oid)
    def delete(self, pid): self.run("DELETE FROM products WHERE id=?", pid)

    def products(self, oid=None):
        if oid is None: return self.rows("SELECT * FROM products")
        return self.rows("SELECT * FROM products WHERE order_id=?", oid)

    def save(self, oid, data, pid=None):
        d = dict(data)
        src = d.get("photo") or ""
        if src and Path(src).is_absolute():
            name = uuid.uuid4().hex + Path(src).suffix.lower()
            shutil.copy2(src, self.root / "photos" / name)
            d["photo"] = name
        if not d["sold"]: d["sold_on"] = ""
        vals = [d[f] for f in FIELDS]
        if pid:
            self.run(f"UPDATE products SET {','.join(f+'=?' for f in FIELDS)} WHERE id=?", *vals, pid)
            return pid
        return self.run(f"INSERT INTO products(order_id,{','.join(FIELDS)}) VALUES({','.join('?'*9)})", oid, *vals)

    def duplicate(self, oid):
        o = self.rows("SELECT * FROM orders WHERE id=?", oid)[0]
        new = self.add_order(o["name"] + " (copie)")
        self.costs(new, o["transport"], o["other"])
        for p in self.products(oid): self.save(new, p)
        return new

    def stats(self, oid=None):
        ps = self.products(oid)
        os_ = [o for o in self.orders() if oid is None or o["id"] == oid]
        s = dict(count=len(ps), sold=sum(p["sold"] for p in ps),
                 invest=sum(p["buy"] for p in ps),
                 revenue=sum(p["sell"] for p in ps if p["sold"]),
                 profit=sum(map(profit, ps)), potential=sum(map(potential, ps)),
                 transport=sum(o["transport"] for o in os_), other=sum(o["other"] for o in os_))
        s["unsold"] = s["count"] - s["sold"]
        s["net"] = s["profit"] - s["transport"] - s["other"]
        return s

    def export(self, path, oid=None):
        names = {o["id"]: o["name"] for o in self.orders()}
        safe = lambda t: "'" + t if str(t).startswith(("=", "+", "-", "@")) else t
        num = lambda b: f"{b/100:.2f}".replace(".", ",")
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["Comandă","Produs","Achiziție","Vânzare","Status","Data achiziției","Data vânzării","Profit","Note"])
            for p in self.products(oid):
                w.writerow([safe(names[p["order_id"]]), safe(p["name"]), num(p["buy"]), num(p["sell"]),
                    "Vândut" if p["sold"] else "În stoc", p["bought"], p["sold_on"], num(profit(p)), safe(p["notes"])])
            s = self.stats(oid)
            w.writerow([])
            for label, k in [("Investiție","invest"),("Încasări","revenue"),("Profit produse","profit"),
                             ("Transport","transport"),("Alte cheltuieli","other"),("Profit net","net")]:
                w.writerow([label, num(s[k])])

    def backup(self, path):
        tmp = self.root / "tmp.db"
        copy = sqlite3.connect(tmp)
        self.db.backup(copy); copy.close()
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(tmp, "inventar.db")
            for f in (self.root / "photos").iterdir(): z.write(f, "photos/" + f.name)
        tmp.unlink()

    def auto_backup(self):
        d = self.root / "backup"; d.mkdir(exist_ok=True)
        self.backup(d / f"auto_{dt.date.today()}.zip")
        for f in sorted(d.glob("auto_*.zip"))[:-10]: f.unlink()

    def restore(self, path):
        with zipfile.ZipFile(path) as z:
            data = z.read("inventar.db")
            if not data.startswith(b"SQLite format 3"): raise ValueError("Backup invalid")
            self.backup(self.root / "inainte_de_restaurare.zip")
            self.db.close()
            for n in z.namelist():
                if n.startswith("photos/") and Path(n).name:
                    (self.root / "photos" / Path(n).name).write_bytes(z.read(n))
            (self.root / "inventar.db").write_bytes(data)
        self.open()
