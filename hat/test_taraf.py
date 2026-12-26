"""2026-12-26: "Hangi taraftasın?" / "Bunu yaşamayan var mı?" türü. Ağ, yapay zekâ ve Instagram çağrısı YOK."""
import datetime as dt
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ortak  # noqa: E402
import panel  # noqa: E402
import taraf  # noqa: E402


class Taraf(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory(); self._eski = ortak.DURUM
        ortak.DURUM = pathlib.Path(self._d.name)

    def tearDown(self):
        ortak.DURUM = self._eski; self._d.cleanup()

    def test_banka_denetimden_gecer(self):
        fikirler = taraf.banka_fikirleri()
        self.assertGreaterEqual(len(fikirler), 20)
        self.assertEqual(len({f["id"] for f in fikirler}), len(fikirler))
        for f in fikirler:
            self.assertEqual(taraf.denetle(f), [], f["id"])
            self.assertFalse(taraf.ayni_fikir(f, [{"iz": sorted(taraf._iz(o))} for o in fikirler if o is not f]), f["id"])

    def test_gunde_tek_yuva(self):
        for i in range(9):
            g = dt.date(2026, 12, 26) + dt.timedelta(days=i)
            self.assertEqual(sum(taraf.sirada(b, g) for b in taraf.YUVA), 1)
        self.assertTrue(taraf.sirada("butce", dt.date(2026, 12, 26)))

    def test_her_fikir_bir_kez_ve_tip_degisir(self):
        gorulen = []
        for i in range(8):
            f = taraf.sec(); taraf.kullanildi(f, f"2026122{i}-2030"); gorulen.append(f)
        self.assertEqual(len({f["id"] for f in gorulen}), 8)
        self.assertTrue(all(a["tip"] != b["tip"] for a, b in zip(gorulen, gorulen[1:])))

    def test_rakami_degisen_fikir_kopyadir(self):
        f = taraf.banka_fikirleri()[0]
        self.assertTrue(taraf.ayni_fikir({**f, "girdi": {k: v + 1000 for k, v in f["girdi"].items()}}, [{"iz": sorted(taraf._iz(f))}]))

    def test_cumlede_tutar_yazilamaz(self):
        f = {**taraf.banka_fikirleri()[0], "sonuc": "Bu iş on bin lira eder."}
        self.assertTrue(any("yer tutucusuz" in x for x in taraf.denetle(f)))
        with self.assertRaises(ValueError):
            taraf._coz("__import__('os')", {})

    def test_panel_basligi(self):
        k = {"tarih": "20261226-2030", "tur": "taraf", "bicim": "butce", "ne": "Kira eşit mi bölünür, gelire göre mi?", "tepki": "bolen", "maas": None}
        b = panel._bolum("para", k, "cuzdanhocasi")
        self.assertEqual((b["baslik"], b["sektor"], b["id"]), (k["ne"], "Hangi taraftasın?", "para-20261226-2030"))


if __name__ == "__main__":
    unittest.main()
