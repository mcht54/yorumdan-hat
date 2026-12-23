"""Açılış standardı (2026-12-24) birim testleri: ekran kancası seçimi, rakam koruması, punto, bayraklar, ölçümün yayını durdurmaması."""
import os
import pathlib
import tempfile
import unittest
from unittest import mock

import acilis


class EkranKanca(unittest.TestCase):
    def test_gemini_kisa_kanca_ortak_kelimeyle_kabul(self):
        s = {"kanca": "Dönercinin kartı yağlı elde silinmesin diye mat yaptık.", "ekran_kanca": "Yağlı elde silinmeyen kart"}
        self.assertEqual(acilis.ekran_kanca(s), "Yağlı elde silinmeyen kart")

    def test_ortak_kelime_yoksa_sesli_kanca(self):
        s = {"kanca": "Telefondan bakan müşteri önce çalışma saatini arar.", "ekran_kanca": "Harika bir site"}
        self.assertEqual(acilis.ekran_kanca(s), s["kanca"])

    def test_uzun_ekran_kancasi_reddedilir(self):
        s = {"kanca": "Kart mat olunca yağ tutmuyor.", "ekran_kanca": "Kart mat olunca yağ hiç ama hiç tutmuyor işte"}
        self.assertEqual(acilis.ekran_kanca(s), s["kanca"])

    def test_cok_uzun_sesli_kanca_kisaltilir(self):
        s = {"kanca": " ".join(["kelime"] * 20)}
        self.assertTrue(acilis.ekran_kanca(s).endswith("…"))
        self.assertLessEqual(len(acilis.ekran_kanca(s).split()), acilis.KANCA_YEDEK_SINIR)

    def test_soru_eki_isaret_alir(self):
        s = {"kanca": "Usta reflektörlü yelek var mı diye soran müşteri bekletilmez.", "ekran_kanca": "Reflektörlü yelek var mı"}
        self.assertEqual(acilis.ekran_kanca(s), "Reflektörlü yelek var mı?")

    def test_rakam_yalniz_izinli_tutarla(self):
        s = {"kanca": "Otuz iki bin maaş, biri kirada biri ailesiyle.", "ekran_kanca": "32.000 ₺ maaş, iki hayat"}
        self.assertEqual(acilis.ekran_kanca(s, {32000, 12000}), "32.000 ₺ maaş, iki hayat")
        self.assertEqual(acilis.ekran_kanca(s, {45000}), s["kanca"])      # uydurma tutar → sesli kanca
        self.assertEqual(acilis.ekran_kanca(s), s["kanca"])               # izinli liste yoksa rakam kabul edilmez

    def test_tutar_okunusu_ayni_mesaj(self):
        import butce
        s = {"kanca": "Yirmi sekiz bin yetmiş beş lira ve seksen bin lira: Hangisi kazanır?", "ekran_kanca": "28.075 ₺ vs 80.000 ₺ maaş kapışması"}
        self.assertEqual(acilis.ekran_kanca(s, {28075, 80000}, butce.yazi), s["ekran_kanca"])
        s2 = dict(s, ekran_kanca="28.075 ₺ vs 90.000 ₺")   # okunuşu kancada yok, izinli de değil
        self.assertEqual(acilis.ekran_kanca(s2, {28075, 80000}, butce.yazi), s["kanca"])

    def test_sayilar(self):
        self.assertEqual(acilis.sayilar("32.000 ₺ maaş, 45 bin kira"), {32000, 45000})


class AnlasilirKanca(unittest.TestCase):
    """2026-12-24 kullanıcı kararı: belirsiz karşılaştırma kancası ('…kartvizitten dayanıklı') ekrana çıkmaz, senaryo yeniden yazdırılır."""
    def test_kiyas_kalibi(self):
        self.assertTrue(acilis.kiyas_var("Pakete giren kâğıt kartvizitten dayanıklı"))
        self.assertTrue(acilis.kiyas_var("Bu site rakibinden daha hızlı açılır"))
        self.assertFalse(acilis.kiyas_var("Tezgâhtan cüzdana yağlanmadan geçer"))
        self.assertFalse(acilis.kiyas_var("Dönerci için nasıl bir kart?"))

    def test_kiyas_ekran_kancasi_yedege_duser(self):
        s = {"kanca": "Döner salonunda pakete giren kâğıt kartvizitten dayanıklıdır.", "ekran_kanca": "Pakete giren kâğıt kartvizitten dayanıklı"}
        self.assertEqual(acilis.ekran_kanca(s, yedek="Döner salonu için nasıl bir kart?"), "Döner salonu için nasıl bir kart?")
        s2 = {"kanca": "Paketteki kart yağlı elde silinmesin diye kraft seçtik.", "ekran_kanca": "Pakete giren kâğıt kartvizitten dayanıklı"}
        self.assertEqual(acilis.ekran_kanca(s2, yedek="X için nasıl bir kart?"), s2["kanca"])   # sesli kanca temizse o yazılır

    def test_senaryo_denetimi_kiyasi_yakalar(self):
        import senaryo
        s = {"kanca": "Döner salonunda pakete giren kâğıt kartvizitten dayanıklıdır.", "ekran_kanca": "Pakete giren kâğıt kartvizitten dayanıklı"}
        self.assertTrue(any("karşılaştırma" in x for x in senaryo.denetle("kartvizit", s)))
        s2 = {"kanca": "Dönerci için nasıl bir kart yapılır, paketteki kart neden kraft?", "ekran_kanca": "Dönerci için nasıl bir kart?"}
        self.assertFalse(any("karşılaştırma" in x or "ekran_kanca" in x for x in senaryo.denetle("kartvizit", s2)))
        s3 = dict(s2, ekran_kanca="Harika bir tasarım geldi")
        self.assertTrue(any("ekran_kanca" in x for x in senaryo.denetle("kartvizit", s3)))


class CuzdanSoruKanca(unittest.TestCase):
    """2026-12-24 kullanıcı kararı: Cüzdan ekran kancası tutar tekrarı değil, sesli kancayla aynı merak sorusu."""
    def test_soru_parcasi(self):
        self.assertEqual(acilis.soru_parcasi("Yirmi sekiz bin yetmiş beş lira ve seksen bin lira: Hangisi kazanır?"), "Hangisi kazanır?")
        self.assertEqual(acilis.soru_parcasi("Kırk beş bin maaş, yirmi bin kira. Bu bütçe nefes alır mı?"), "Bu bütçe nefes alır mı?")
        self.assertEqual(acilis.soru_parcasi("Soru yok."), "")

    def test_tutarli_gemini_kancasi_reddedilir(self):
        s = {"kanca": "Yirmi sekiz bin yetmiş beş lira ve seksen bin lira: kim daha rahat?", "ekran_kanca": "28.075 ₺ vs 80.000 ₺ maaş kapışması"}
        self.assertEqual(acilis.ekran_kanca_soru(s, "Aynı şehir, iki maaş:", "kim daha rahat?"), "Aynı şehir, iki maaş: kim daha rahat?")
        s2 = dict(s, ekran_kanca="Seksen bin mi rahat?")
        self.assertEqual(acilis.ekran_kanca_soru(s2, "Aynı şehir, iki maaş:", "kim daha rahat?"), "Aynı şehir, iki maaş: kim daha rahat?")

    def test_temiz_gemini_kancasi_aynen(self):
        s = {"kanca": "Asgari ücret mi, seksen bin lira mı: kim daha rahat?", "ekran_kanca": "Aynı şehir, iki maaş: kim daha rahat?"}
        self.assertEqual(acilis.ekran_kanca_soru(s, "Aynı şehir, iki maaş:", "kim daha rahat?"), s["ekran_kanca"])

    def test_soru_yoksa_varsayilan(self):
        s = {"kanca": "Kırk beş bin maaş, yirmi bin kira."}
        self.assertEqual(acilis.ekran_kanca_soru(s, "", "Bu bütçe nefes alır mı?"), "Bu bütçe nefes alır mı?")
        self.assertEqual(acilis.ekran_kanca_soru(s, "Her gün kahve:", "yılda kaça patlıyor?"), "Her gün kahve: yılda kaça patlıyor?")

    def test_ac_on_yalniz_dogruysa(self):
        import karsilastirma
        a = {"maas": 28075, "kira": 12000, "konut": "kira", "sehir": "Ankara"}
        self.assertEqual(karsilastirma.ac_on(a, dict(a, maas=80000, kira=30000)), "Aynı şehir, iki maaş:")
        self.assertEqual(karsilastirma.ac_on(a, dict(a, maas=80000)), "Aynı şehir, aynı kira:")
        self.assertEqual(karsilastirma.ac_on(a, dict(a, sehir="İzmir", maas=80000)), "İki maaş, iki bütçe:")
        self.assertEqual(karsilastirma.ac_on(a, dict(a, konut="aile", kira=None)), "Aynı maaş, iki hayat:")

    def test_uc_bicimde_ekran_kancasi_tutarsiz_soru(self):
        import aliskanlik
        import butce
        import karsilastirma
        import para
        k = para.sec([], "")
        p = butce.plan(k["maas"], k.get("kira"), k.get("konut", "kira"), k.get("hane", "bekar"), int(k.get("cocuk") or 0), int(k.get("borc") or 0))
        ka, kb = karsilastirma.sec([], "")
        a = aliskanlik.sec([], "")
        s = {"kanca": "Yirmi sekiz bin yetmiş beş lira, otuz bin kira.", "ekran_kanca": "28.075 ₺ maaş"}
        for G in (para.gorsel_butce(k, p, {}, 1), karsilastirma.gorsel(ka, kb, karsilastirma._plan(ka), karsilastirma._plan(kb), {}, 1),
                  aliskanlik.gorsel(a, aliskanlik.hesap(a), {}, 1)):
            ek = acilis.ekran_kanca_soru(s, G["ac_on"], G["ac_soru"])
            self.assertTrue(ek.endswith("?"), ek)
            self.assertIsNone(acilis._TUTAR.search(ek), ek)
            self.assertLessEqual(len(ek.split()), 10, ek)


class ParaGorsel(unittest.TestCase):
    """Üç Cüzdan biçimi de açılış parçalarını ve eski anahtarları döndürmeli (2026-12-24 sözlük bozulması dersi)."""
    def test_uc_bicim(self):
        import aliskanlik
        import butce
        import karsilastirma
        import para
        k = para.sec([], "")
        p = butce.plan(k["maas"], k.get("kira"), k.get("konut", "kira"), k.get("hane", "bekar"), int(k.get("cocuk") or 0), int(k.get("borc") or 0))
        ka, kb = karsilastirma.sec([], "")
        a = aliskanlik.sec([], "")
        for G in (para.gorsel_butce(k, p, {}, 1), karsilastirma.gorsel(ka, kb, karsilastirma._plan(ka), karsilastirma._plan(kb), {}, 1),
                  aliskanlik.gorsel(a, aliskanlik.hesap(a), {}, 1)):
            for anahtar in ("kanca", "teshis", "gruplar", "sonuc", "cta", "ifadeler", "paralar", "kanca_parca"):
                self.assertIn(anahtar, G)
            self.assertEqual(len(G["kanca_parca"]), 3)
            self.assertTrue(para.izinli_sayilar(G))


class PuntoHtml(unittest.TestCase):
    def test_punto_sinirlar(self):
        px, satir = acilis.punto("Yağlı elde silinmeyen kart", 900, 104, 64, 4)
        self.assertTrue(64 <= px <= 104)
        self.assertLessEqual(satir, 4)
        px2, _ = acilis.punto(" ".join(["uzunkelime"] * 14), 900, 104, 64, 4)
        self.assertLess(px2, px)

    def test_html_kacis_ve_vurgu(self):
        h = acilis.kanca_html("<b>Kart</b> & yağ")
        self.assertNotIn("<b>Kart</b>", h)
        self.assertIn('class="kv"', h)


class Bayrak(unittest.TestCase):
    def test_bayraklar(self):
        with mock.patch.dict(os.environ, {"YORUMDAN_ACILIS": "0", "YORUMDAN_ACILIS_KALITE": "0"}):
            self.assertFalse(acilis.acik())
            self.assertFalse(acilis.kalite_acik())
            self.assertIsNone(acilis.denetle("yok.mp4", {}, "web"))
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("YORUMDAN_ACILIS", None)
            self.assertTrue(acilis.acik())

    def test_olcum_hatasi_yayini_durdurmaz(self):
        kayit = []
        with tempfile.TemporaryDirectory() as d:
            v = pathlib.Path(d) / "bozuk.mp4"
            v.write_bytes(b"bu bir video degil")
            r = acilis.denetle(v, {"kanca": "Kart mat olunca yağ tutmuyor."}, "kartvizit", kayit.append)
        self.assertTrue(r is None or r.get("gecti") is False)   # istisna fırlatmaz
        self.assertTrue(kayit)


if __name__ == "__main__":
    unittest.main()
