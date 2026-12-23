"""Açılış standardı (2026-12-24): ilk kare + ilk 3 sn. Üç hesapta (Kartvizitçi, Siteci Abi, Cüzdan Hocası) ortak yardımcılar.

- ekran_kanca(): 0. karede büyük yazılacak kanca. Gemini'nin "ekran_kanca" alanı (en çok 7 kelime, ilk sesli cümleyle aynı mesaj)
  uygunsa o; değilse ilk sesli cümlenin (kanca) kendisi. Böylece ekrandaki ilk yazı ile söylenen ilk cümle hep aynı mesajı taşır.
- kanca_html(): kanca yazısı; en uzun kelime marka rengiyle vurgulanır, punto metin uzunluğuna göre seçilir (mobilde ≥ ~70 px).
- denetle(): render sonrası video_kalite.py ölçümü. Yayını ASLA durdurmaz; sonucu günlüğe ve <video>.kalite.json'a yazar.

Bayraklar (ortam değişkeni):
  YORUMDAN_ACILIS=0         yeni açılış kapalı → şablonlar eski açılışı (küçük "Bugünün firması" kartı) çizer
  YORUMDAN_ACILIS_KALITE=0  render sonrası açılış ölçümü kapalı
"""
from __future__ import annotations

import html
import json
import os
import pathlib
import re

ACILIS_KELIME_SINIR = 7      # ekran kancası en çok 7 kelime (içerik stratejisti kural 10)
KANCA_YEDEK_SINIR = 14       # ekran_kanca yoksa sesli kanca bu kadar kelimeye kadar olduğu gibi yazılır
_BOS = {"bir", "bu", "şu", "ve", "ile", "için", "ama", "da", "de", "mi", "mı", "mu", "mü", "çok", "daha", "gibi", "olan", "var", "yok", "ne"}


def acik() -> bool:
    return os.environ.get("YORUMDAN_ACILIS", "1") != "0"


def kalite_acik() -> bool:
    return os.environ.get("YORUMDAN_ACILIS_KALITE", "1") != "0"


def _kelime(s: str) -> set[str]:
    """video_kalite.py kanca_uyumu ile birebir aynı ölçüt (oradaki _kelimeler kullanılır): 3+ harfli tam kelimeler, dolgu kelimeleri hariç."""
    try:
        from video_kalite import _kelimeler
        return _kelimeler(str(s or ""))
    except ImportError:
        s = str(s or "").replace("İ", "i").replace("I", "ı").lower().replace("ı", "i")
        return {w for w in re.findall(r"\w{3,}", s) if w not in _BOS}


def _duz(x) -> str:
    return " ".join(str(y).strip() for y in x) if isinstance(x, list) else str(x or "").strip()


def sayilar(metin: str) -> set[int]:
    """Metindeki tutarlar: '32.000 ₺' → 32000, '45 bin' → 45000."""
    out = set()
    for m in re.finditer(r"(\d[\d.,]*)\s*(bin\b)?", str(metin or "").lower()):
        d = re.sub(r"[.,]", "", m.group(1))
        if d:
            out.add(int(d) * (1000 if m.group(2) else 1))
    return out


def _norm(s: str) -> str:
    return " ".join(re.findall(r"\w+", str(s or "").replace("İ", "i").replace("I", "ı").lower()))


# 2026-12-24 kullanıcı kararı (Kartvizitçi): "Pakete giren kâğıt kartvizitten dayanıklı" anlamca tuhaf, merak açmıyor.
# Neyle kıyaslandığı belirsiz "X'ten dayanıklı/daha iyi" kalıbı ekran kancası olamaz; sesli kancada da senaryo denetimi yeniden yazdırır.
_KIYAS_SIFAT = (r"(?:dayanıklı|sağlam|güçlü|iyi|kötü|uzun|kısa|hızlı|yavaş|pahalı|ucuz|önemli|değerli|kalın|ince|büyük|küçük|fazla|az|"
                r"güzel|şık|net|parlak|kalıcı|temiz|kolay|zor|akılda|etkili)")
_KIYAS = re.compile(r"\b\w+(?:dan|den|tan|ten)\s+(?:çok\s+)?(?:daha\s+)?" + _KIYAS_SIFAT + r"\w*", re.I)


def kiyas_var(metin) -> bool:
    """Neyle kıyaslandığı belirsiz karşılaştırma kalıbı ('kâğıt kartvizitten dayanıklı', 'siteden daha hızlı')."""
    return bool(_KIYAS.search(_duz(metin)))


def ekran_kanca(s: dict, izinli_sayilar: set[int] | None = None, okunus=None, yedek: str = "") -> str:
    """Ekranda 0. karede duracak kanca. Uydurma yok: ya Gemini'nin kısa ekran kancası (sesli kancayla ortak kelime taşımalı) ya da sesli kancanın kendisi.
    Ekran kancasında rakam varsa her tutar `izinli_sayilar` içinde olmalı (videodaki gerçek tutarlar); değilse / liste verilmemişse sesli kancaya dönülür.
    `okunus` (ör. butce.yazi) verilirse: ortak kelime olmasa da ekrandaki her tutar sesli kancada okunuşuyla geçiyorsa aynı mesaj sayılır
    ("28.075 ₺ vs 80.000 ₺" ↔ "Yirmi sekiz bin yetmiş beş lira ve seksen bin lira").
    Belirsiz karşılaştırma ('…kartvizitten dayanıklı') ekran kancası olamaz; sesli kanca da öyleyse `yedek` (varsa) yazılır."""
    kanca = _duz(s.get("kanca"))
    ek = _duz(s.get("ekran_kanca")).strip(" \"'“”")
    if ek and re.search(r"\d", ek) and (izinli_sayilar is None or not sayilar(ek) <= set(izinli_sayilar)):
        ek = ""
    if ek and kiyas_var(ek):
        ek = ""
    ayni_tutar = bool(ek and okunus and re.search(r"\d", ek)) and all(_norm(okunus(n)) in _norm(kanca) for n in sayilar(ek))
    if ek and 2 <= len(ek.split()) <= ACILIS_KELIME_SINIR and (_kelime(ek) & _kelime(kanca) or ayni_tutar):
        if ek.split()[-1].lower() in ("mı", "mi", "mu", "mü") and ek[-1].isalpha():
            ek += "?"   # soru eki var ama işaret yoksa
        return ek
    if yedek and (kiyas_var(kanca) or not kanca):   # sesli kanca da anlamsız karşılaştırma → konuya bağlı merak sorusu ("Döner salonu için nasıl bir kart?")
        return yedek
    k = kanca.split()
    if len(k) <= KANCA_YEDEK_SINIR:
        return kanca
    return " ".join(k[:KANCA_YEDEK_SINIR - 1]).rstrip(",;:") + "…"


# Cüzdan (2026-12-24 kullanıcı kararı): tutarlar 0. karede dev çiplerde zaten yazılı; ekran kancası tutarı tekrar etmez, merak sorusu olur.
_TUTAR = re.compile(r"\d|₺|\b(?:lira|bin|milyon|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz)\b", re.I)


def _kucuk_bas(s: str) -> str:
    return (s[:1].replace("I", "ı").replace("İ", "i").lower() + s[1:]) if s else s


def _buyuk_bas(s: str) -> str:
    return (s[:1].replace("i", "İ").replace("ı", "I").upper() + s[1:]) if s else s


def soru_parcasi(kanca) -> str:
    """Sesli kancanın son soru parçası: 'Yirmi sekiz bin … lira: Hangisi kazanır?' → 'Hangisi kazanır?'."""
    parca = [p.strip(" \"'“”") for p in re.split(r"(?<=[.!?:;…])\s+", _duz(kanca)) if p.strip()]
    return next((p for p in reversed(parca) if p.endswith("?")), "")


def ekran_kanca_soru(s: dict, on_ek: str = "", varsayilan: str = "") -> str:
    """Cüzdan ekran kancası: tutar tekrarı değil, sesli kancayla aynı MERAK SORUSU.
    1) Gemini 'ekran_kanca': tutarsız (rakam/₺/lira/bin yok), 2-7 kelime, soru, sesli kancayla ortak kelime → aynen.
    2) Sesli kancanın soru parçası tutarsızsa → `on_ek` + soru ('Aynı şehir, aynı kira: kim daha rahat?'); ön ek videodaki gerçek durumdan gelir.
    3) `on_ek` + `varsayilan` (biçimin sabit sorusu)."""
    kanca = _duz(s.get("kanca"))
    ek = _duz(s.get("ekran_kanca")).strip(" \"'“”")
    if ek and ek.split()[-1].lower().rstrip(".!") in ("mı", "mi", "mu", "mü") and not ek.endswith("?"):
        ek = ek.rstrip(".!") + "?"
    if ek and not _TUTAR.search(ek) and 2 <= len(ek.split()) <= ACILIS_KELIME_SINIR and ek.endswith("?") and _kelime(ek) & _kelime(kanca):
        return ek
    soru = soru_parcasi(kanca)
    if soru and not _TUTAR.search(soru) and 2 <= len(soru.split()) <= ACILIS_KELIME_SINIR:
        if on_ek and len(on_ek.split()) + len(soru.split()) <= ACILIS_KELIME_SINIR + 1:
            return f"{on_ek} {_kucuk_bas(soru)}"
        return _buyuk_bas(soru)
    v = varsayilan or "Sence hangisi?"
    return f"{on_ek} {_kucuk_bas(v)}" if on_ek else _buyuk_bas(v)


def _satir(kel: list[str], kap: float) -> int:
    satir, uz = 1, 0
    for w in kel:
        ek = len(w) + (1 if uz else 0)
        if uz and uz + ek > kap:
            satir, uz = satir + 1, len(w)
        else:
            uz += ek
    return satir


def punto(metin: str, genislik: int = 940, en_cok: int = 112, en_az: int = 68, satir_sinir: int = 4, oran: float = 0.6) -> tuple[int, int]:
    """Kelime kaydırmalı kaba ölçüm → (punto, satır sayısı): metnin `satir_sinir` satıra sığdığı en büyük punto.
    Oran 0,6 em (Inter/Guclu 900'ün Türkçe büyük harfli ortalamasından biraz geniş: tahmin taşmaya değil boşluğa yanılsın)."""
    kel = metin.split()
    for px in range(en_cok, en_az - 1, -4):
        n = _satir(kel, genislik / (oran * px))
        if n <= satir_sinir:
            return px, n
    return en_az, _satir(kel, genislik / (oran * en_az))


def kanca_html(metin: str, vurgu_sinif: str = "kv") -> str:
    """Kanca yazısı: en uzun (anlamlı) kelime vurgulanır; HTML kaçışlı."""
    kel = metin.split()
    if not kel:
        return ""
    bas = next((i + 1 for i, w in enumerate(kel) if w.endswith(":")), 0)   # "Aynı şehir, iki maaş: kim daha rahat?" → vurgu sorunun içinden
    bas = bas if bas < len(kel) else 0
    adaylar = [i for i, w in enumerate(kel) if i >= bas and re.sub(r"\W", "", w).lower() not in _BOS]
    i = max(adaylar or range(len(kel)), key=lambda j: len(re.sub(r"\W", "", kel[j])))
    return " ".join(f'<b class="{vurgu_sinif}">{html.escape(w)}</b>' if j == i else html.escape(w) for j, w in enumerate(kel))


def denetle(video, s: dict, tur: str, gunluk=None, ekran: str | None = None) -> dict | None:
    """Render sonrası açılış/akış ölçümü. Hata fırlatmaz, yayını durdurmaz; sonuç <video>.kalite.json + günlük."""
    if not kalite_acik():
        return None
    try:
        try:
            import video_kalite
        except ImportError:  # paket olarak içe aktarılırsa
            from . import video_kalite  # type: ignore
        metin = {"ilk_cumle": _duz(s.get("kanca")), "ekran_kanca": (ekran if ekran is not None else ekran_kanca(s)) if acik() else ""}
        r = video_kalite.denetle(str(video), metin=metin if metin["ekran_kanca"] else None)
        r["tur"] = tur
        r["acilis"] = "yeni" if acik() else "eski"
        pathlib.Path(video).with_suffix(".kalite.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
        if gunluk:
            o = r.get("olcum", {})
            gunluk(f"{tur}: açılış ölçümü {'GEÇTİ' if r['gecti'] else 'KALDI'} {r['puan']}/100 (boş %{round(100 * o.get('ilk_kare_bos_oran', 0))}, "
                   f"ilk sn hareket {o.get('ilk_saniye_hareket')}, ses {o.get('ses_baslangic_sn')} sn, en uzun durgun {o.get('en_uzun_durgun_sn')} sn)"
                   + (f" sorunlar: {r['sorunlar']}" if r["sorunlar"] else "") + " — bilgi amaçlı, yayın durmaz")
        return r
    except Exception as e:  # noqa: BLE001  (ölçüm hatası yayını asla etkilemez)
        if gunluk:
            gunluk(f"{tur}: açılış ölçümü yapılamadı: {type(e).__name__}: {str(e)[:160]}")
        return None
