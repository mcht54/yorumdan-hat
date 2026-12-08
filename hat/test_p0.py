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


class OrnekFirmaDurustlugu(unittest.TestCase):
    def test_yedek_metin_durust(self):
        import senaryo
        for tur in ("kartvizit", "web"):
            y = senaryo.yedek(tur, {"firma": "Lezzet", "sektor": "Dönerci", "kaynak": "yedek"}, 3, {"ad": "Gofre"})
            self.assertNotIn("yorumlardan", (y["kanca"] + y["aciklama"]).lower())
            y2 = senaryo.yedek(tur, {"firma": "Lezzet", "sektor": "Dönerci", "kaynak": "yorum"}, 3, {"ad": "Gofre"})
            self.assertIn("yorumlardan", y2["kanca"].lower())

    def test_denetim_yorum_iddiasini_yakalar(self):
        import senaryo
        f = {"firma": "L", "sektor": "D", "kaynak": "yedek"}
        self.assertTrue(any("örnek firma" in x for x in senaryo.denetle("kartvizit", {"kanca": "Bugün yorumlardan bir dönerci geldi!"}, f)))
        self.assertFalse(any("örnek firma" in x for x in senaryo.denetle("kartvizit", {"kanca": "Lezzet Durağı'na vitrin kartı!", "soru": "Yorumlara yaz",
                                                                                      "etiketler": ["#yorumdantasarım"]}, f)))
        self.assertFalse(any("örnek firma" in x for x in senaryo.denetle("kartvizit", {"kanca": "Bugün yorumlardan bir dönerci geldi!"},
                                                                         {**f, "kaynak": "yorum"})))

    def test_cesitlilik_denetimi(self):   # 2026-12-09: "Bugün…" açılışı, tekrar eden kalıp, akış dışı yanlış esprisi
        import senaryo
        f = {"firma": "Lezzet Durağı", "sektor": "Dönerci", "kaynak": "yedek"}
        d = senaryo.denetle("kartvizit", {"kanca": "Bugünün örnek firması bir dönerci: Lezzet Durağı!", "tanitim": "Kahvemizi koyduk.", "_akis": "neden_bu",
                                          "font": ["Yazı tipi.", "Comic Sans koymadık."]}, f)
        self.assertTrue(any("Bugün" in x for x in d))
        self.assertTrue(any("kahvemiz" in x for x in d))
        self.assertTrue(any("yanlış seçim" in x for x in d))
        d2 = senaryo.denetle("kartvizit", {"kanca": "Usta, bu döner kaça?", "tanitim": "Hep aynı soru.", "_akis": "neden_bu"}, f)
        self.assertTrue(any("firma adı" in x for x in d2))
        d3 = senaryo.denetle("kartvizit", {"kanca": "Bu kartın köşesi neden yuvarlak?", "tanitim": "Cevap Lezzet Durağı'nda.", "_akis": "yanlis_duzelt",
                                           "font": ["Yazı tipi.", "Comic Sans mı? Olmaz."]}, f)
        self.assertFalse(any(("Bugün" in x or "yanlış seçim" in x or "firma adı" in x) for x in d3))

    def test_akis_ve_kapanis_secimi(self):
        import senaryo
        for tur in ("kartvizit", "web"):
            ak = [senaryo.akis_sec(tur) for _ in range(400)]
            self.assertLess(ak.count("yanlis_duzelt") / len(ak), 0.4)
            self.assertGreaterEqual(len(set(ak)), 4)
            for a in senaryo.AKIS[tur]:
                self.assertNotIn("@", senaryo.sema(tur, a).replace("#yorumdantasarım", ""))
            k = senaryo.kapanis_sec(tur)
            self.assertIn(k, senaryo.KAPANIS_VARYANT[tur])
            self.assertEqual(senaryo._metinler(tur, {"kanca": "x", "_kapanis": k})[-1], ("kapanis", k))

    def test_para_yedek_aciklama_durust(self):
        import butce
        import para
        k = {"maas": 45000, "kira": 20000, "konut": "kira", "sehir": "İstanbul", "hane": "evli", "cocuk": 0, "borc": 0, "hedef": "", "kaynak": "yedek"}
        p = butce.plan(45000, 20000, "kira", "evli", 0, 0)
        self.assertNotIn("Yorumlardan", para.yedek(k, p, 1)["aciklama"])
        self.assertIn("Yorumlardan", para.yedek({**k, "kaynak": "yorum"}, p, 1)["aciklama"])


class CuzdanTekrar(GeciciDurum):
    def test_dun_denenen_yedek_atlanir_bugun_yeniden_denenebilir(self):
        import para
        liste = [1, 2, 3]
        ortak.yaz("para-denenen.json", [{"tarih": "20261130", "bicim": "kapisma", "yedek_anahtar": "kapisma:0"}])
        self.assertEqual(para.yedek_sira(liste, "kapisma", 0, bugun="20261201"), (1, "kapisma:1"))
        ortak.yaz("para-denenen.json", [{"tarih": "20261201", "bicim": "kapisma", "yedek_anahtar": "kapisma:0"}])
        self.assertEqual(para.yedek_sira(liste, "kapisma", 0, bugun="20261201"), (0, "kapisma:0"))   # aynı gün yeniden deneme serbest

    def test_deneme_aninda_yorum_kullanildi(self):
        import gunluk
        gunluk.para_denendi("kapisma", {"yorum_id": "y1", "_yedek_anahtar": None}, {"yorum_id": "y2"}, "20261201-1730")
        self.assertEqual(set(ortak.oku("para-kullanilan.json")), {"y1", "y2"})
        self.assertEqual(ortak.oku("para-denenen.json")[-1]["tarih"], "20261201")

    def test_ayni_maas_ayirici_etiket(self):
        import karsilastirma as K
        a = {"maas": 45000, "kira": 20000, "konut": "kira", "sehir": "İstanbul", "hane": "evli", "cocuk": 0, "borc": 0}
        b = {"maas": 45000, "kira": 12000, "konut": "kira", "sehir": "Konya", "hane": "evli", "cocuk": 0, "borc": 0}
        self.assertTrue(K.anlamli_fark(a, b))
        self.assertNotEqual(K._etiket(a, b), K._etiket(b, a))
        ayni = {**a}
        self.assertFalse(K.anlamli_fark(a, ayni))   # birebir aynı bütçe kapışmaz

    def test_yedek_cift_hep_anlamli(self):
        import karsilastirma as K
        for c in json.loads((pathlib.Path(__file__).resolve().parent.parent / "icerik" / "kapisma-yedek.json").read_text()):
            self.assertTrue(K.anlamli_fark(c["a"], c["b"]), c)

    def test_yedek_kanca_ayni_maasta_anlamli(self):
        import karsilastirma as K
        a = {"maas": 45000, "kira": 20000, "konut": "kira", "sehir": "İstanbul", "hane": "evli", "cocuk": 0, "borc": 0, "kaynak": "yedek"}
        b = {**a, "kira": 12000, "sehir": "Konya"}
        s = K.yedek(a, b, K._plan(a), K._plan(b), 3)
        self.assertIn("Aynı maaş", s["kanca"])
        self.assertIn("İstanbul", s["kanca"])


if __name__ == "__main__":
    unittest.main()
