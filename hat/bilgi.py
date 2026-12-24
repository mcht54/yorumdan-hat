"""Siteci Abi — esnafa BİLGİ serisi (kullanıcı isteği 2026-12-24: "bilgilendirme, insanların işine yarayacak bilgilere yönelelim, 2 haftalığına").
icerik/bilgi/bilgi.json: elle yazılmış, resmî yardım sayfalarından doğrulanmış 14 senaryo (Gemini yazmaz → uydurma bilgi riski yok).
baslangic–bitis arasında `gunluk.bolum("web")` bu modülü kullanır; bitince hat KENDİLİĞİNDEN eski "yorumdan site" biçimine döner.
YORUMDAN_BILGI=0 → seri hemen kapanır.

  python hat/bilgi.py 2026-12-25 [--ses-yok]   # paylaşmadan üretir (is/ ve cikti/ altına)"""
from __future__ import annotations

import datetime as dt
import json
import os
import pathlib

import acilis
from kartvizit import altyazilar, kelime_html
from ortak import ICERIK, ff, gunluk, sure
from ses import dok, hizala, seslendir
from uret import e, hazirla, miks, render

KLASOR = ICERIK / "bilgi"
PROFIL = pathlib.Path(__file__).resolve().parent.parent / "profil"
IKON = {
    "saat": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
    "konum": '<path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/>',
    "telefon": '<path d="M6 3h3l2 5-2.5 1.5a11 11 0 0 0 6 6L16 13l5 2v3a3 3 0 0 1-3 3A15 15 0 0 1 3 6a3 3 0 0 1 3-3z"/>',
    "kisi": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"/>',
    "tik": '<path d="M5 13l4.5 4.5L19 7.5"/>', "carpi": '<path d="M6 6l12 12M18 6L6 18"/>',
    "gonder": '<path d="M21 3L10 14M21 3l-7 18-4-7-7-4z"/>',
}


def ik(ad: str, cls: str = "ik") -> str:
    return f'<svg class="{cls}" viewBox="0 0 24 24">{IKON[ad]}</svg>'


def banka() -> dict:
    return json.loads((KLASOR / "bilgi.json").read_text())


def bugunku(gun: dt.date | None = None) -> dict | None:
    """Seri açıksa bugünün senaryosu; değilse None (hat eski biçimde çalışır). Hata olursa da None."""
    if os.environ.get("YORUMDAN_BILGI", "1") == "0":
        return None
    try:
        b = banka()
        g = (gun or dt.date.today()).isoformat()
        if not b["baslangic"] <= g <= b["bitis"]:
            return None
        i = next((i for i, v in enumerate(b["videolar"]) if v["tarih"] == g), None)
        return None if i is None else {**b["videolar"][i], "_sira": i + 1, "_toplam": len(b["videolar"]), "_bitis": b["bitis"]}
    except Exception as ex:  # noqa: BLE001
        gunluk(f"web: bilgi serisi okunamadı ({type(ex).__name__}) → eski biçim")
        return None


def kanca_html(s: dict) -> str:
    """Vurgu kelimesi senaryoda elle seçili (ekran_vurgu); yoksa ortak kural."""
    v, k = s.get("ekran_vurgu"), s["ekran_kanca"]
    return e(k).replace(e(v), f'<b class="kv">{e(v)}</b>', 1) if v and v in k else acilis.kanca_html(k)


def cumleler(s: dict) -> list[tuple[str, str]]:
    return [("kanca", s["kanca"])] + [(f"s{i}", x["metin"]) for i, x in enumerate(s["sahneler"])] + [("kapanis", s["kapanis"])]


# ---------- telefon ekranları ----------
def _yildiz(n) -> str:
    n = int(round(float(n)))
    return f'<b>{"★" * n}</b>{"★" * (5 - n)}'


def _kod() -> str:
    """Temsilî kare kod (okutulmaz): üç köşe işareti + sabit desen."""
    import random
    r, k = random.Random(7), []
    for y in range(21):
        for x in range(21):
            kose = (x < 8 and y < 8) or (x > 12 and y < 8) or (x < 8 and y > 12)
            if not kose and r.random() < 0.48:
                k.append(f'<rect x="{x}" y="{y}" width="1" height="1"/>')
    for x, y in ((0, 0), (14, 0), (0, 14)):
        k.append(f'<path fill-rule="evenodd" d="M{x} {y}h7v7h-7zM{x + 1} {y + 1}v5h5v-5zM{x + 2} {y + 2}h3v3h-3z"/>')
    return f'<svg class="kod" viewBox="0 0 21 21" fill="#15171c">{"".join(k)}</svg>'


def ekran(x: dict, id_: str) -> tuple[str, str, str]:
    """→ (iç html, ek sınıf, dokunulacak öğenin seçicisi). Sırayla gelecek parçalar class="gir" taşır."""
    t = x["tip"]
    if t == "isletme":
        ic = (f'<img class="kapak" src="assets/{x["foto"]}.jpg" alt="" /><div class="ad gir">{e(x["ad"])}</div>'
              f'<div class="alt gir"><b>{str(x["puan"]).replace(".", ",")}</b><span class="yil">★★★★★</span>({x["yorum"]}) · {e(x["sektor"])}</div>'
              f'<div class="durum {x["durum"]} gir">{e(x["durum_metin"])}</div>')
        ic += "".join(f'<div class="bil gir">{ik(i)}<span>{e(m)}</span></div>' for i, m in x["satirlar"])
        return ic, "", ""
    if t == "ayar":
        ic, dok_ = f'<div class="eb">{e(x["baslik"])}</div>', ""
        for r in x["satirlar"]:
            par = '<div class="parmak"></div>' if r["ton"] == "secili" else ""
            dok_ = dok_ or (f"#{id_} .parmak" if par else "")
            ic += f'<div class="satir {r["ton"]} gir"><span class="sa">{e(r["ad"])}</span><span class="sd{" tek" if len(r["deger"]) <= 15 else ""}">{e(r["deger"]) or "›"}</span>{par}</div>'
        return ic, "az" if len(x["satirlar"]) <= 3 else "", dok_
    if t == "sohbet":
        ic = f'<div class="sk"><div class="av">{e(x["kim"][:1])}</div><div><b>{e(x["kim"])}</b><small>{e(x["alt"])}</small></div></div>'
        return ic + "".join(f'<div class="bal {k} gir">{e(m)}</div>' for k, m in x["balon"]), "az" if len(x["balon"]) <= 2 else "", ""
    if t == "cagri":
        return (f'<div class="av">{ik("kisi")}</div><div class="ca">{e(x["kim"])}</div><small>{e(x["alt"])} arıyor</small>'
                f'<div class="cd"><span class="r titrek">{ik("carpi")}</span><span class="y titrek">{ik("telefon")}</span></div>'), "cagri", ""
    if t == "yorum":
        ic = (f'<div class="ykart"><div class="yb"><div class="av">{e(x["ad"][:1])}</div>{e(x["ad"])}</div><div class="yz">{_yildiz(x["yildiz"])}</div>'
              f'<div class="ym">{e(x["metin"])}</div></div>')
        if x.get("yanit"):
            ic += f'<div class="yy gir{" kizgin" if x["yanit"].startswith("Yalan") else ""}"><small>İşletmenin yanıtı</small>{e(x["yanit"])}</div>'
        return ic, "orta", ""
    if t == "galeri":
        n = len(x["fotolar"])
        ic = "".join(f'<div class="gf{" gir" if i == n - 1 else ""}"><img src="assets/{f}.jpg" alt="" /><span>{e(m)}</span></div>' for i, (f, m) in enumerate(x["fotolar"]))
        return f'<div class="gal">{ic}</div>', "", ""
    if t == "liste":
        im = {"+": f'<span class="im arti">{ik("tik")}</span>', "-": f'<span class="im eksi">{ik("carpi")}</span>', "?": '<span class="im soru"></span>'}
        return f'<div class="eb">{e(x["baslik"])}</div>' + "".join(f'<div class="md gir">{im[k]}<span>{e(m)}</span></div>' for k, m in x["madde"]), "az" if len(x["madde"]) <= 3 else "", ""
    if t == "afis":
        qr = x.get("qr")
        return (f'<div class="afis{" qr" if qr else ""}"><div class="u">{e(x["ust"])}</div><div class="bu">{e(x["buyuk"])}</div>{_kod() if qr else ""}<div class="al">{e(x["alt"])}</div></div>'), "", ""
    if t == "site":
        alt = f'<div class="ara gir">{ik("telefon")}<span>Hemen ara</span><div class="parmak"></div></div>' if x["dugme"] else ""
        par = "" if alt else '<div class="parmak"></div>'
        return (f'<img src="assets/{x["foto"]}.jpg" alt="" /><div class="sb">{e(x["ad"])}</div><div class="sn">{ik("telefon")}<span>{e(x["numara"])}</span>{par}</div>{alt}'), "site", f"#{id_} .parmak"
    raise ValueError(f"bilinmeyen ekran: {t}")


def _fotolar(s: dict) -> set[str]:
    f = {s["arka"]}
    for x in [s["acilis_ekran"]] + [y["ekran"] for y in s["sahneler"]]:
        if x.get("foto"):
            f.add(x["foto"])
        f |= {a for a, _ in x.get("fotolar", [])}
    return f


def yap(s: dict, is_dir: pathlib.Path, cikti: pathlib.Path) -> dict:
    is_dir.mkdir(parents=True, exist_ok=True)
    cum = cumleler(s)
    wav = is_dir / "ses.wav"
    hazir = KLASOR / "ses" / f"{s['id']}.ogg"   # önceden üretilmiş, dinlenmiş/ölçülmüş ses: yayın günü Gemini kotasına bağlı değil
    damga = KLASOR / "ses" / f"{s['id']}.txt"
    metin = " ".join(c for _, c in cum)
    if hazir.exists() and damga.exists() and damga.read_text() == metin:
        ff("-i", hazir, "-ar", "48000", "-ac", "1", wav)
    else:   # metin değiştiyse ya da kayıt yoksa canlı seslendirme
        seslendir(metin, wav)
    bas, benz = hizala([c for _, c in cum], dok(wav))
    if benz < 0.62:
        raise RuntimeError(f"ses metinle uyuşmuyor (benzerlik {benz:.2f})")
    ses_sure = sure(wav)
    n = len(s["sahneler"])
    T, C = bas[1:1 + n], bas[-1]
    SON = round(max(ses_sure + 1.2, C + 6.5, 26.0), 2)   # özet liste en az 6,5 sn ekranda: kaydetmek/okumak için
    L, giris, flas, sfx = [], [], [], []

    def kat(id_, s0, s1, ic, cls="", iz=2):
        L.append(f'      <div id="{id_}" class="clip {cls}" data-start="{s0:.2f}" data-duration="{max(0.1, s1 - s0):.2f}" data-track-index="{iz}">{ic}</div>')

    # açılış: 0. karede dev kanca + konunun ekranı
    px, satir = acilis.punto(s["ekran_kanca"], 920, 108, 72, 4, 0.58)
    kim = f'<div class="kim"><img src="assets/siteci.png" alt="" /><span>Siteci Abi · Esnafa bilgi <b>{s["_sira"]}/{s["_toplam"]}</b></span></div>'
    kat("kanca", 0, T[0], f'{kim}<div class="ac-kanca" id="ac-kanca" style="font-size:{px}px">{kanca_html(s)}</div>', "ust", iz=7)
    tel_y = int(max(0, 230 + 68 + 26 + satir * px * 1.08 + 46 - 530))
    giris.append(["#ac-kanca", "oturt", 0.0])
    ekranlar, ekz = [], []

    def ekran_ekle(id_, x, t0, t1, ilk=False):
        ic, cls, dokun = ekran(x, id_)
        ekranlar.append(f'<div id="{id_}" class="ek {cls}{" ilk" if ilk else ""}">{ic}</div>')
        ekz.append([f"#{id_}", round(t0, 2), round(t1, 2)])
        k = ic.count(" gir")
        d = t1 - t0
        if not ilk and k:
            adim = min(0.55, d * 0.5 / k)
            for j in range(k):
                giris.append([f"#{id_} [data-g='{j}']", "gir", round(t0 + 0.12 + adim * j, 2)])
        if dokun:
            giris.append([dokun, "dokun", round(t0 + max(0.7, d * 0.55), 2)])
            sfx.append(("vurus", round(t0 + max(0.7, d * 0.55) + 0.32, 2), .3))
        if "titrek" in ic:
            giris.append([f"#{id_} .titrek", "titre", round(t0 + 0.1, 2), max(0, int(d / 0.8) - 1)])

    ekran_ekle("e-ac", s["acilis_ekran"], 0, T[0], True)
    sahne = []
    for i, x in enumerate(s["sahneler"]):
        t0, t1 = T[i], (T[i + 1] if i + 1 < n else C)
        sahne.append([round(t0, 2), round(t1, 2)])
        ekran_ekle(f"e{i}", x["ekran"], t0, t1)
        apx, _ = (next((q for q in range(84, 59, -2) if len(x["baslik"]) * 0.56 * q <= 920), 76), 0)   # sığıyorsa tek satır, değilse dengeli iki satır
        kat(f"b{i}", t0, t1, f'{kim}<div class="adim" id="ba{i}" style="font-size:{apx}px;margin-top:22px">{e(x["baslik"])}</div>', "ust", iz=7 + i % 2)
        giris.append([f"#ba{i}", "baslik", round(t0 + 0.02, 2)])
        sfx.append(("vuus", max(0, round(t0 - 0.05, 2)), .38))
        if x.get("damga"):
            td = round(t0 + (t1 - t0) * 0.6, 2)
            iyi = " iyi" if x["damga"] == "Kaydedildi" else ""
            kat(f"d{i}", td, t1, f'<span id="ds{i}">{e(x["damga"])}</span>', "damga" + iyi, iz=30)
            giris.append([f"#ds{i}", "damga", td]); sfx.append(("vurus", round(td + 0.28, 2), .55)); flas.append([round(td + 0.28, 2), 0.18])
    # kapanış: kaydedilecek özet + "arkadaşına gönder"
    mad = "".join(f'<div class="sm" id="sm{i}"><i>{i + 1}</i><span>{e(m)}</span></div>' for i, m in enumerate(s["liste"]))
    kat("son", C, SON, f'{kim}<div id="son-kart"><h2>{e(s["liste_baslik"])}</h2>{mad}</div>', iz=12)
    kat("gonder", C + 0.9, SON, f'{ik("gonder", "ik ucak")}<span>Esnaf arkadaşına gönder</span>', iz=13)
    giris += [["#son-kart", "gir", round(C, 2)]] + [[f"#sm{i}", "gir", round(C + 0.18 + 0.16 * i, 2)] for i in range(len(s["liste"]))]
    giris += [["#gonder", "gir", round(C + 0.9, 2)], ["#gonder .ucak", "ucak", round(C + 1.4, 2), max(0, int((SON - C - 1.6) / 0.7) - 1)]]
    sfx += [("vuus", round(C - 0.05, 2), .5), ("vurus", round(C + 0.95, 2), .45)]
    flas.append([round(C, 2), 0.25])
    alt = altyazilar(cum, bas, ses_sure, ("kanca", "kapanis"))
    for i, (t0, d, p) in enumerate(alt):
        kat(f"y{i:02d}", t0, t0 + d, kelime_html(t0, d, p), "yazi", iz=20 + i % 2)
        giris.append([f"#y{i:02d} span", "pop", t0])
    V = {"Z": {"T0": T[0], "C": C, "SON": SON}, "tel_y": tel_y, "sahne": sahne, "ekran": ekz, "giris": giris, "flaslar": flas}
    # sırayla gelecek parçalara ekran içi sıra numarası (seçici: #eN [data-g='j'])
    ekr = []
    for h in ekranlar:
        parca = h.split(' gir')
        out = parca[0]
        for j, p in enumerate(parca[1:]):
            q = p.index('"')
            out += p[:q] + f'" data-g="{j}"' + p[q + 1:]
        ekr.append(out)
    varlik = {f"{f}.jpg": KLASOR / "foto" / f"{f}.jpg" for f in _fotolar(s)}
    varlik |= {"arka.jpg": KLASOR / "foto" / f"{s['arka']}.jpg", "siteci.png": PROFIL / "siteci.png"}
    proje = hazirla("bilgi", is_dir, {"SURE": f"{SON:.2f}", "TELSURE": f"{C:.2f}", "EKRANLAR": "\n".join(ekr), "KATMANLAR": "\n".join(L),
                                      "VERI": json.dumps(V, ensure_ascii=False)}, varlik)
    ham = is_dir / "ham.mp4"
    render(proje, ham, zaman_asimi=3000)
    miks(ham, wav, sfx, SON, cikti, proje / "assets")
    gunluk(f"bilgi bölümü hazır: {cikti.name} ({SON:.1f} sn, benzerlik {benz:.2f})")
    return {"sure": SON, "benzerlik": benz, "ekran_kanca": s["ekran_kanca"], "acilis": "yeni"}


def aciklama(s: dict, ai: bool) -> str:
    """Kaynak satırı YOK (kullanıcı 2026-12-24: "altına kaynak ekleme")."""
    p = [s["aciklama"], "", f"💬 {s['soru']}", "📌 Kaydet, lazım olunca aç. Esnaf bir arkadaşın varsa ona da gönder."]
    if s["_sira"] <= 3:   # yorumla firma seçimi bekleyenlere dürüst bilgi
        g = dt.date.fromisoformat(s["_bitis"]) + dt.timedelta(days=1)
        p.append(f"Yorumlardan seçilen firmaya site yapma serisi {g.day} {'Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık'.split()[g.month - 1]}'ta devam ediyor; firmanı yazabilirsin.")
    if ai:
        p.append("Seslendirme yapay zekâ ile yapılmıştır.")
    return "\n".join(p + ["", " ".join(s["etiketler"][:5])])[:2150]


if __name__ == "__main__":
    import sys
    from ortak import CIKTI, IS
    s_ = bugunku(dt.date.fromisoformat(sys.argv[1]))
    d_ = IS / f"bilgi-{s_['tarih']}"
    CIKTI.mkdir(parents=True, exist_ok=True)
    print(yap(s_, d_, CIKTI / f"bilgi-{s_['tarih']}.mp4"))
