"""Cüzdan Hocası 4. tür — "Hangi taraftasın?" (ikiye bölen) ve "Bunu yalnız sen yaşamıyorsun" (herkes yaşıyor). 2026-12-26, kullanıcı onayı.

Neden: üç kalıp (bütçe, alışkanlık, kapışma) yalnız rakam değiştiriyordu; rakamı değişen video yeni fikir değildir.
Paylaşım sayısı ve saatleri DEĞİŞMEZ: her gün üç yuvadan yalnız biri (sırayla) bu türden olur ve yalnız o yuvada gerçek bir izleyici
yorumu yoksa. İzleyicinin bütçesi/alışkanlığı seçildiyse söz verilen bölüm yapılır.
Fikirler icerik/taraf-fikirler.json içinde elle yazılmıştır; banka bitince aynı şemayla yapay zekâdan yeni fikir istenir, denetimden
geçmezse yuvanın eski biçimi çalışır. Bütün tutarları KOD hesaplar: metinde yalnız {ad} yer tutucusu bulunur.

Kapatma: YORUMDAN_TARAF=0
"""
from __future__ import annotations

import ast
import datetime as dt
import json
import operator
import os
import re

import acilis
import butce
import strateji
from ortak import ICERIK, gunluk, json_sor, normal, oku

DOSYA = "taraf-fikirler.json"
KAYIT = "para-taraf-kullanilan.json"
YUVA = ("aliskanlik", "kapisma", "butce")        # 12:30 · 17:30 · 20:30
TIP_AD = {"bolen": "Hangi taraftasın?", "herkes": "Bunu yaşamayan var mı?"}
RENKLER = ["#ff6b4a", "#7cc6fe", "#ffd23f", "#1f9d6b", "#b388ff"]
TUTAR_SOZ = re.compile(r"₺|\b(?:lira\w*|bin|milyon|yüz)\b", re.I)
_YER = re.compile(r"\{([a-z_0-9]+)(:say)?\}")


def acik() -> bool:
    return os.environ.get("YORUMDAN_TARAF", "1") != "0"


def sirada(bicim: str, gun: dt.date | None = None) -> bool:
    """Günde bir yuva: bugün sıra bu yuvada mı?"""
    return acik() and YUVA[(gun or dt.date.today()).toordinal() % 3] == bicim


# ---------- hesap ----------
_ISLEM = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def _coz(ifade: str, d: dict) -> float:
    """Yalnız sayı, ad ve + - * / (dosyadan ya da yapay zekâdan gelen metin çalıştırılmaz)."""
    def g(n):
        if isinstance(n, ast.Expression):
            return g(n.body)
        if isinstance(n, ast.BinOp) and type(n.op) in _ISLEM:
            return _ISLEM[type(n.op)](g(n.left), g(n.right))
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return n.value
        if isinstance(n, ast.Name) and n.id in d:
            return d[n.id]
        raise ValueError(f"izin verilmeyen ifade: {ifade}")
    return g(ast.parse(str(ifade), mode="eval"))


def degerler(f: dict) -> dict:
    d = {k: int(v) for k, v in (f.get("girdi") or {}).items()}
    for k, ifade in (f.get("turet") or {}).items():
        d[k] = int(round(_coz(ifade, d)))
    return d


def _soyle(m: str, d: dict) -> str:
    """Seslendirme: {kira} → 'on sekiz bin lira', {gun:say} → 'yirmi yedi'. Cümle başı büyük harf."""
    s = _YER.sub(lambda x: butce.yazi(d[x[1]]) + ("" if x[2] else " lira"), str(m))
    return acilis._buyuk_bas(s)


def _goster(m: str, d: dict) -> str:
    return _YER.sub(lambda x: str(d[x[1]]) if x[2] else butce.tl(d[x[1]]), str(m))


# ---------- denetim ----------
def denetle(f: dict) -> list[str]:
    """Elle yazılan fikir de yapay zekâ fikri de aynı kapıdan geçer."""
    from para import YASAK
    so = []
    try:
        d = degerler(f)
        s = senaryo(f)
    except Exception as ex:  # noqa: BLE001
        return [f"şema/hesap: {type(ex).__name__} {ex}"]
    if f.get("tip") not in TIP_AD:
        so.append("tip bolen ya da herkes olmalı")
    if any(v <= 0 for v in d.values()):
        so.append("sıfır ya da eksi tutar")
    if len(f.get("taraf") or []) != 2 or any(not 1 <= len(t.split()) <= 2 or len(t) > 16 for t in f.get("taraf") or []):
        so.append("taraf: iki seçenek, her biri 1-2 kelime (en çok 16 harf)")
    ham = [f["kanca"], *f["teshis"], *(k[0] for k in f["kalemler"]), *f["ipucu"], f["sonuc"], f["kapanis"]]
    for c in ham:
        duz = _YER.sub(" ", c)
        if re.search(r"\d", duz) or TUTAR_SOZ.search(duz):
            so.append(f"tutar yer tutucusuz yazılmış: {c[:50]}")
    for c in ham:
        n = len(_YER.sub("x", c).split())
        if n > 17:
            so.append(f"uzun cümle ({n}): {c[:45]}…")
    ek = f["ekran_kanca"]
    if not (2 <= len(ek.split()) <= acilis.ACILIS_KELIME_SINIR and ek.endswith("?") and not acilis._TUTAR.search(ek)):
        so.append(f"ekran_kanca 2-7 kelimelik tutarsız soru olmalı: {ek}")
    elif not acilis._kelime(ek) & acilis._kelime(s["kanca"]):
        so.append("ekran_kanca sesli kancayla aynı mesajı taşımıyor")
    if not all(normal(t.split()[0])[:4] in normal(f["kapanis"]) for t in f.get("taraf") or []):
        so.append("kapanis iki tarafı da söylemeli")
    if not 2 <= len(f["kalemler"]) <= 4 or not 3 <= sum(len(k[1]) for k in f["kalemler"]) <= 5:
        so.append("kalemler 2-4 cümle, toplam 3-5 satır")
    for _, satirlar in f["kalemler"]:
        for _, ad, kod in satirlar:
            if len(ad) > 24 or (kod in d) is False and len(str(_goster(kod, d))) > 12:
                so.append(f"satır uzun: {ad} / {kod}")
    if f["sayac"][1] not in d:
        so.append("sayac bilinmeyen tutar")
    metin = " ".join(c for _, c in _metinler(s))
    if not 55 <= len(metin.split()) <= 150:
        so.append(f"anlatım {len(metin.split())} kelime (55-150)")
    for y in YASAK:
        if y in metin.lower() or y in str(f.get("aciklama", "")).lower():
            so.append(f"yasak ifade: {y}")
    so += strateji.acilis_sorunu(s["kanca"], s["teshis"][0])
    return so


# ---------- seçim ----------
DOLGU = {"ayni", "aynı", "farkl", "hangi", "kendi", "baska", "başka", "sonra", "once", "önce"}   # konuyu anlatmayan sözcükler benzerliği şişirmesin


def _iz(f: dict) -> set[str]:
    return {w[:5] for w in re.findall(r"\w{4,}", normal(" ".join([f.get("ekran_kanca", ""), f.get("konu", ""), *f.get("taraf", [])])))} - DOLGU


def ayni_fikir(f: dict, onceki: list[dict]) -> bool:
    """Yalnız ürünü/rakamı değişen fikir yeni sayılmaz: konu kelimelerinin yarısı ortaksa kopya."""
    a = _iz(f)
    return any(a and len(a & set(o.get("iz") or [])) >= 0.5 * min(len(a), len(o.get("iz") or []) or 99) for o in onceki)


def banka_fikirleri() -> list[dict]:
    return json.loads((ICERIK / DOSYA).read_text())


def sec() -> dict | None:
    """Sıradaki fikir: son kullanılanın öteki tipi önce; her fikir bir kez. Yoksa yapay zekâdan yenisi; o da olmazsa None."""
    kul = oku(KAYIT, []) or []
    bitti = {x["id"] for x in kul}
    kalan = [f for f in banka_fikirleri() if f["id"] not in bitti and not denetle(f)]
    if kalan:
        son = kul[-1]["tip"] if kul else "herkes"
        return next((f for f in kalan if f["tip"] != son), kalan[0])
    return yeni_fikir(kul)


def kullanildi(f: dict, tarih: str) -> None:
    from ortak import yaz
    kul = oku(KAYIT, []) or []
    yaz(KAYIT, (kul + [{"id": f["id"], "tip": f["tip"], "tarih": tarih, "ekran_kanca": f["ekran_kanca"], "iz": sorted(_iz(f))}])[-400:])


def yeni_fikir(kul: list[dict]) -> dict | None:
    from para import kurallar
    ornek = banka_fikirleri()
    tip = "bolen" if (kul and kul[-1]["tip"] == "herkes") else "herkes"
    istem = f"""Cüzdan Hocası için "{TIP_AD[tip]}" türünde BİR yeni fikir yaz (tip: "{tip}").
bolen = izleyiciyi iki saygın tarafa ayıran para konusu. herkes = herkesin yaşayıp söylemediği para anı.
Önce 3 farklı fikir düşün ("fikir_adaylari"), en çok "ben de / ben asla" dedirtecek olanı yaz.
Tutarlar ÖRNEKTİR ("diyelim ki"); hepsini "girdi" ve "turet" içinde ver. Cümlelerde rakam ya da sayı sözcüğü YAZMA, yalnız {{ad}} yer tutucusu kullan ({{ad}} "… lira" diye okunur, {{ad:say}} yalnız sayı).
Bir tarafı haklı ilan etme, kimseyi küçümseme. Evet/hayır sorusu yok. Marka adı, istatistik, yatırım önerisi yok.
Daha önce yapılanlar (yalnız rakamı ya da eşyası değişen fikir KOPYADIR): {json.dumps([x['ekran_kanca'] for x in kul[-60:]], ensure_ascii=False)}
Biçim, aynı şemada iki örnek: {json.dumps([next(f for f in ornek if f['tip'] == t) for t in ('bolen', 'herkes')], ensure_ascii=False)}
Yalnız JSON: tek nesne, aynı alanlar + "fikir_adaylari"."""
    sorun: list[str] = []
    for _ in range(3):
        try:
            f = json_sor("Sen Cüzdan Hocası'sın: konuşan, neşeli bir cüzdan.\n\n" + kurallar(), istem + (f"\nÖnceki denemede sorunlar vardı, düzelt: {sorun}" if sorun else ""), 0.95)
        except Exception as ex:  # noqa: BLE001
            gunluk(f"para/taraf: yeni fikir yazılamadı: {ex}"); return None
        sorun = denetle(f) or (["bu fikir daha önce yapıldı, konusu farklı olsun"] if ayni_fikir(f, kul) else [])
        if not sorun:
            f["id"] = f"yz-{dt.date.today():%Y%m%d}"; f["_kaynak"] = "gemini"
            return f
        gunluk(f"para/taraf: yeni fikir denetimi: {sorun[:4]}")
    return None


# ---------- para.yap için ----------
def senaryo(f: dict) -> dict:
    d = degerler(f)
    return {"_kaynak": f.get("_kaynak") or "banka", "_kapanis": _soyle(f["kapanis"], d), "kanca": _soyle(f["kanca"], d), "ekran_kanca": f["ekran_kanca"],
            "teshis": [_soyle(c, d) for c in f["teshis"]], "kalemler": [_soyle(k[0], d) for k in f["kalemler"]],
            "ipucu": [_soyle(c, d) for c in f["ipucu"]], "sonuc": _soyle(f["sonuc"], d), "ipucu_kisa": f["ipucu_kisa"],
            "tepki": f["tip"], "taraf_id": f["id"]}


def _metinler(s: dict) -> list[tuple[str, str]]:
    from para import _metinler as m
    return m(s)


def _kucult(uzunluk: int, sigan: int, px: int) -> str:
    """Uzun tutar/başlık tek satıra sığsın diye yazıyı oranla küçültür (sığıyorsa şablonun kendi boyu kalır)."""
    return "" if uzunluk <= sigan else f' style="font-size:{round(px * sigan / uzunluk)}px"'


def _sayac_sinif(v: int) -> str:
    n = len(butce.tl(v))
    return "cokuzun" if n >= 10 else "uzun" if n >= 8 else ""   # "48.000 ₺" 220 px'te sağ kenara dayanıyordu


def gorsel(f: dict, s: dict) -> dict:
    from uret import e
    d = degerler(f)
    et = f'<div class="etiket dolu" id="kanca-et"><i></i>{e(TIP_AD[f["tip"]])}</div>'
    bal = f'<div class="balon" id="balon"><div class="bm"><div class="balon-metin">{e(_goster(f["konu"], d))}</div></div></div>'
    cipler = f.get("cip") or [["Taraf 1", f["taraf"][0]], ["Taraf 2", f["taraf"][1]]]
    uz = max(len(_goster(c[1], d)) for c in cipler)
    px = 92 if uz <= 8 else 72 if uz <= 11 else 58
    cip = '<div class="cipler">' + "".join(f'<span class="cip {"c-maas" if i == 0 else "c-kira"}" id="c{i + 1}" style="font-size:{px}px"><small>{e(c[0])}</small>{e(_goster(c[1], d))}</span>'
                                          for i, c in enumerate(cipler)) + "</div>"
    a, b = f["taraf"]
    tb = " ".join(_goster(x, d) for x in f["tb"])
    teshis = (f'<div class="etiket"><i></i>{e(f["teshis_et"])}</div><div class="baslik" id="tb"{_kucult(len(tb), 13, 116)}>{e(_goster(f["tb"][0], d))} <b style="white-space:nowrap">{e(_goster(f["tb"][1], d))}</b></div>'
              f'<div class="lejant" id="lejant" style="flex-direction:column;gap:18px"><span><i style="background:#1f9d6b"></i>{e(a)}</span><span><i style="background:#ff5a3c"></i>{e(b)}</span></div>')
    toplam = sum(d.get(k[2], 0) for g in f["kalemler"] for k in g[1]) or 1
    gruplar, n = [], 0
    for _, satirlar in f["kalemler"]:
        g = []
        for ikon, ad, kod in satirlar:
            t = d.get(kod, 0)
            g.append({"kod": f"t{n}", "ad": ad, "tutar": t, "metin": butce.tl(t) if kod in d else _goster(kod, d), "renk": RENKLER[n % len(RENKLER)], "ikon": ikon,
                      "yuzde": max(4, round(100 * t / toplam)) if t else 4})
            n += 1
        gruplar.append(g)
    ust, kod, alt = f["sayac"]
    sonuc = (f'<div class="etiket"><i></i>{e(ust)}</div><div class="sayac-ust">{e(alt)}</div>'
             f'<div class="sayac {_sayac_sinif(d[kod])}" id="sayac" data-v="{d[kod]}">0 ₺</div><div class="uyari">Tutarlar örnektir; genel bilgidir, tavsiye değildir.</div>')
    return {"kanca": f"{et}{bal}{cip}", "kanca_parca": [et, bal, cip], "teshis": teshis, "gruplar": gruplar, "ac_on": "", "ac_soru": f["ekran_kanca"],
            "kalem_etiket": f["kalem_etiket"], "ipucu_etiket": "Cüzdanın itirafı", "sonuc": sonuc, "cta": ("Sen hangi", "taraftasın?") if f["tip"] == "bolen" else ("Peki sen", "hangisisin?"),
            "yorum_yazi": f.get("yorum_yazi") or a, "cta_not": f'<b>{e(f["soru"])}</b>',
            "marka_alt": "Her gün bir para meselesi",
            "ifadeler": [("0", "sok"), ("T0", "hesap"), ("K0", "sok" if f["tip"] == "herkes" else "hesap"), ("I0", "kirp"), ("S0", "sok"), ("C", "mutlu")],
            "paralar": [("0", 2), ("K0", 1), ("S0", 2), ("C", 3)], "log": f"taraf {f['id']}"}


def ilk_yorum(f: dict) -> str:
    return f"{f['soru']} Tek kelime yaz, gerekçeni de duymak isteriz. 👇"


def aciklama(f: dict, ai: bool) -> str:
    d = degerler(f)
    par = [_goster(f["ilk_satir"], d), _goster(f["aciklama"], d), "", f"💬 {f['soru']} Yorumlara tek kelime yaz 👇", "",
           f["gonder"], "Tutarlar örnektir; genel bilgidir."]
    if ai:
        par.append("Seslendirme yapay zekâ ile yapılmıştır.")
    par += ["", " ".join(f["etiketler"][:5])]
    return "\n".join(par)[:2150]
