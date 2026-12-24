"""Siteci Abi bilgi serisi: tarih kapısı, içerik kuralları, dosyalar. python hat/test_bilgi.py"""
import datetime as dt
import os
import pathlib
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

    def test_hat_baglantisi(self):
        """bolum('web') gerçekten seriye girer; seri dışında eski yola (yorum toplama) gider. Ağ ve render yok."""
        import tempfile
        from unittest import mock
        import gunluk as g

        class Eski(Exception):
            pass
        os.environ["BILGI_TARIH"] = "2026-12-25"
        try:
            with tempfile.TemporaryDirectory() as d, mock.patch.object(g, "CIKTI", pathlib.Path(d)), mock.patch.object(g, "oku", lambda a, v=None: v), \
                    mock.patch.object(g, "yaz") as yz, mock.patch.object(g, "gunluk"), mock.patch.object(g, "kalite", return_value=[]), \
                    mock.patch.object(g.acilis, "denetle", return_value={"puan": 9, "gecti": True}), \
                    mock.patch.object(g.bilgi_seri, "yap", return_value={"sure": 28, "benzerlik": .99, "ekran_kanca": "x", "acilis": {}}), \
                    mock.patch.object(g, "_platformlara_paylas") as pay, mock.patch.object(g.yorumlar, "topla", side_effect=Eski):
                r = g.bolum("web", True)
                self.assertEqual((r["kaynak"], r["bilgi_id"]), ("bilgi", "tatil-saati"))
                pay.assert_not_called()
                self.assertTrue(all(c.args[0].startswith(("deneme-", "web-son")) for c in yz.call_args_list))
                os.environ["BILGI_TARIH"] = "2027-01-08"
                self.assertRaises(Eski, g.bolum, "web", True)
                self.assertRaises(Eski, g.bolum, "kartvizit", True)
                # canlı yol: paylaşım çağrılır, ilk yorum yazılır
                s = bilgi.bugunku(D(2026, 12, 25)); pay.return_value = {"id": "1"}
                with mock.patch.object(g, "Instagram") as ig:
                    g.bolum_bilgi(s, True, "web-bolumler.json", [], 1, {"ortak": []}, {"ai_etiketi": True})
                    pay.assert_called_once(); ig.return_value.yorum_yaz.assert_called_once_with("1", s["ilk_yorum"])
        finally:
            del os.environ["BILGI_TARIH"]


if __name__ == "__main__":
    unittest.main()
