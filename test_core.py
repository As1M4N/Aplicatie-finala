import unittest, tempfile
from pathlib import Path
from core import *

class T(unittest.TestCase):
    def test_all(self):
        t = Path(tempfile.mkdtemp()); s = Store(t/"d")
        (t/"a.jpg").write_bytes(b"img")
        a, b = s.add_order("A"), s.add_order("B")
        p = dict(name="Pulover", photo=str(t/"a.jpg"), buy=to_bani("125"), sell=to_bani("350"),
                 bought="2026-12-01", sold_on="", sold=0, notes="")
        i = s.save(a, p)
        self.assertEqual((s.stats(a)["profit"], s.stats(a)["potential"], s.stats(a)["invest"]), (0, 22500, 12500))
        q = s.products(a)[0]; q.update(sold=1, sold_on="2026-12-02"); s.save(a, q, i)
        s.costs(a, 10000, 5000)
        self.assertEqual(s.stats(a)["net"], 7500)
        self.assertEqual(profit(s.products(a)[0]), 22500)
        self.assertEqual(s.stats(b)["net"], 0)
        s.backup(t/"b.zip"); s.export(t/"e.csv")
        s.db.close(); s = Store(t/"d")
        photo = s.root/"photos"/s.products(a)[0]["photo"]
        self.assertEqual(photo.read_bytes(), b"img")
        c = s.duplicate(a); self.assertEqual(s.stats()["net"], 15000)
        s.delete_order(c); s.delete(i); self.assertEqual(s.stats()["count"], 0)
        photo.unlink(); s.restore(t/"b.zip")
        self.assertEqual(s.stats(a)["net"], 7500); self.assertTrue(photo.exists())

unittest.main()
