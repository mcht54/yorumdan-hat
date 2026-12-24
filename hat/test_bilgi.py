"""Siteci Abi bilgi serisi: tarih kapısı, içerik kuralları, dosyalar. python hat/test_bilgi.py"""
import datetime as dt
import os
import re
import unittest

import bilgi
from guvenlik import uygunsuz

D = dt.date


class T(unittest.TestCase):
    def test_tarih_kapisi(self):
        self.assertIsNone(bilgi.bugunku(D(2026, 12, 24)))
        self.assertEqual(bilgi.bugunku(D(2026, 12, 25))["_sira"], 1)
        self.assertEqual(bilgi.bugunku(D(2027, 1, 7))["_sira"], 14)
        self.assertIsNone(bilgi.bugunku(D(2027, 1, 8)))   # kendiliğinden eski biçim
        os.environ["YORUMDAN_BILGI"] = "0"
        try:
            self.assertIsNone(bilgi.bugunku(D(2026, 12, 25)))
        finally:
            del os.environ["YORUMDAN_BILGI"]

    def test_icerik(self):
        v = bilgi.banka()["videolar"]
        self.assertEqual(len({x["id"] for x in v}), 14)
        for x in v:
            s = bilgi.bugunku(D.fromisoformat(x["tarih"]))
            metin = " ".join(c for _, c in bilgi.cumleler(s))
            self.assertEqual(len(s["kanca_adaylari"]), 5, x["id"])
            self.assertIn(s["ekran_vurgu"], s["ekran_kanca"])
            self.assertFalse(re.search(r"\d", metin), x["id"])
            self.assertFalse(uygunsuz(metin, bilgi.aciklama(s, True)), x["id"])
            for y in ("kaynak", "http", "Fotoğraf:", "satın al", "Site Mucidi", "@sitemucidi"):
                self.assertNotIn(y, bilgi.aciklama(s, True), x["id"])
            for f in bilgi._fotolar(s):
                self.assertTrue((bilgi.KLASOR / "foto" / f"{f}.jpg").exists(), f)
            for i, e in enumerate([s["acilis_ekran"]] + [q["ekran"] for q in s["sahneler"]]):
                bilgi.ekran(e, f"e{i}")


if __name__ == "__main__":
    unittest.main()
