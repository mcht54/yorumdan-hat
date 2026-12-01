"""P0 (2026-12-01) testleri: yedek senaryo yayınlanmaz (banka/taslak), örnek firma 'yorumdan geldi' diye sunulmaz,
Cüzdan yorum/çift tekrarı ve aynı maaş kapışması. Ağ/Gemini/Instagram çağrısı YOK."""
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ortak  # noqa: E402
import banka  # noqa: E402
import platform_ayar  # noqa: E402


class GeciciDurum(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory()
        self.durum = pathlib.Path(self._d.name) / "durum"; self.durum.mkdir()
        self.icerik = pathlib.Path(self._d.name) / "icerik"; (self.icerik / "banka").mkdir(parents=True)
        self._eski = (ortak.DURUM, banka.ICERIK)
        ortak.DURUM = self.durum; banka.ICERIK = self.icerik

    def tearDown(self):
        ortak.DURUM, banka.ICERIK = self._eski
        self._d.cleanup()


class BankaVeTaslak(GeciciDurum):
    def test_bos_banka_none(self):
        self.assertIsNone(banka.al("kartvizit"))

    def test_onaysiz_ve_kullanilmis_atlanir(self):
        (self.icerik / "banka" / "kartvizit.json").write_text(json.dumps([
            {"id": "a", "onayli": False, "senaryo": {"kanca": "x"}},
            {"id": "b", "onayli": True, "kullanildi": True, "senaryo": {"kanca": "y"}},
            {"id": "c", "onayli": True, "senaryo": {"kanca": "z"}},
            {"id": "d", "onayli": True, "senaryo": {"kanca": "w"}}]))
        b = banka.al("kartvizit")
        self.assertEqual(b["id"], "c")
        self.assertEqual(b["senaryo"]["_kaynak"], "banka")
        banka.kullanildi("kartvizit", "c")
        self.assertEqual(banka.al("kartvizit")["id"], "d")

    def test_taslak_satiri_paylasildi_sayilmaz(self):
        kayit = []
        banka.taslak_kaydet("kartvizit", "kartvizit-bolumler.json", kayit, banka.taslak_satiri(5, "20261201-1215", "test"))
        self.assertEqual(kayit[-1]["durum"], "taslak")
        self.assertFalse(platform_ayar.paylasildi(kayit[-1]))
        self.assertEqual(json.loads((self.durum / "kartvizit-bolumler.json").read_text())[-1]["durum"], "taslak")


class GunlukYedekYerine(GeciciDurum):
    def test_yedek_bankasizsa_taslak_ve_istisna(self):
        import gunluk
        kayit = []
        with self.assertRaises(banka.Taslak):
            gunluk._yedek_yerine("web", "web-bolumler.json", kayit, 3, "20261201-1915",
                                 {"firma": "F", "sektor": "Kuaför", "kaynak": "yedek"}, {"_kaynak": "yedek"})
        self.assertEqual(kayit[-1]["durum"], "taslak")
        self.assertEqual(kayit[-1]["senaryo_kaynak"], "yedek")

    def test_yedek_bankadan(self):
        import gunluk
        (self.icerik / "banka" / "web.json").write_text(json.dumps([{"id": "w1", "onayli": True, "senaryo": {"kanca": "k"},
                                                                      "firma": {"firma": "Banka Firma", "sektor": "Fırın"}}]))
        s, f = gunluk._yedek_yerine("web", "web-bolumler.json", [], 3, "20261201-1915",
                                    {"firma": "F", "sektor": "Kuaför", "kaynak": "yedek"}, {"_kaynak": "yedek"})
        self.assertEqual((s["_kaynak"], s["_banka_id"], f["firma"], f["kaynak"]), ("banka", "w1", "Banka Firma", "banka"))



if __name__ == "__main__":
    unittest.main()
