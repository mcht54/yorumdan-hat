"""2026-12-02: Instagram kesin hatası Facebook/YouTube'u durdurmaz (kısmi yayın); ProcessingFailed → Meta uyumlu küçük kopya.
Ağ çağrısı YOK (Instagram/Facebook/YouTube taklit)."""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ortak  # noqa: E402
import gunluk  # noqa: E402
import instagram  # noqa: E402


class Kismi(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory()
        self._eski = ortak.DURUM
        ortak.DURUM = pathlib.Path(self._d.name)
        self.kayitlar = []
        self.p = [mock.patch.object(gunluk, "_ara_kaydet", lambda kd, k, s: self.kayitlar.append(dict(s))),
                  mock.patch.object(gunluk.platform_ayar, "kapalilar", lambda tur: [])]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()
        ortak.DURUM = self._eski
        self._d.cleanup()

    def _calistir(self, fb=lambda *a: "https://fb/reel/1", yt=lambda *a: "https://yt/1"):
        class IGHata:
            def __init__(self, tur):
                pass

            def reels(self, *a, **k):
                raise instagram.InstagramHatasi('yükleme 400: {"type":"ProcessingFailedError"}')
        satir = {}
        with mock.patch.object(gunluk, "Instagram", IGHata), mock.patch.object(instagram, "facebook_reels", fb), \
                mock.patch.object(instagram, "youtube_shorts", yt):
            b = gunluk._platformlara_paylas("para", "x.json", [], satir, pathlib.Path("v.mp4"), "metin", [], True, True, "")
        return b, satir

    def test_ig_hatasi_fb_yt_yine_paylasilir(self):
        b, satir = self._calistir()
        self.assertIsNone(b)
        self.assertIn("ProcessingFailed", satir["ig_hata"])
        self.assertEqual(satir["fb_link"], "https://fb/reel/1")
        self.assertEqual(satir["yt_link"], "https://yt/1")
        self.assertTrue(gunluk.platform_ayar.paylasildi(satir))

    def test_hicbir_yere_gitmezse_hata_ve_paylasildi_sayilmaz(self):
        def bozuk(*a):
            raise RuntimeError("yok")
        with self.assertRaises(instagram.InstagramHatasi):
            self._calistir(fb=bozuk, yt=bozuk)
        self.assertFalse(gunluk.platform_ayar.paylasildi(self.kayitlar[-1]))


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg yok")
class MetaUyumlu(unittest.TestCase):
    def test_kucuk_kopya_8_5_mb_alti_720p(self):
        with tempfile.TemporaryDirectory() as d:
            v = pathlib.Path(d) / "a.mp4"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=45", "-f", "lavfi",
                            "-i", "sine=f=440:d=45:sample_rate=48000", "-c:v", "libx264", "-b:v", "4000k", "-c:a", "aac",
                            "-shortest", str(v)], check=True)
            with mock.patch.object(instagram, "gunluk", lambda m: None):
                k = instagram.Instagram.meta_uyumlu(v)
            self.assertLess(k.stat().st_size, 8_900_000)
            out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                                  "-of", "csv=p=0", str(k)], capture_output=True, text=True).stdout.strip()
            self.assertEqual(out, "720,1280")
            self.assertTrue(v.exists())


if __name__ == "__main__":
    unittest.main()
