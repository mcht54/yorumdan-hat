"""Onaylı içerik bankası ve "yedek metin yayınlanmaz" kuralı (P0, 2026-12-01, kullanıcı onayı).

Kural: Gemini + Groq yazamadığında kural tabanlı yedek senaryo OTOMATİK YAYINLANMAZ.
  1) icerik/banka/<hesap>.json'da onaylı (onayli: true), kullanılmamış bir içerik varsa o kullanılır;
  2) yoksa bölüm TASLAK kalır: video paylaşılmaz, kayda durum="taslak" satırı düşer (panel ve sonraki koşu görür,
     "bugün zaten paylaşıldı" sayılmaz, bölüm numarası ilerlemez).

Banka dosyası biçimi (P3'te doldurulacak; bugün boş): liste, her öğe
  {"id": "benzersiz", "onayli": true, "senaryo": {...o türün şeması, tam yazılmış...},
   "firma": {...kartvizit/web için firma alanları...} | "kisi": {...para için maaş vb...}}
Kullanılan öğeler durum deposunda banka-kullanim-<hesap>.json'a yazılır (kod deposundaki dosyaya yazılmaz)."""
from __future__ import annotations

import datetime as dt
import json

from ortak import ICERIK, gunluk, oku, yaz

TASLAK_LOG = "yedek senaryo yayınlanmadı → taslak"


class Taslak(Exception):
    """Bu bölüm yayınlanmaz; taslak olarak kaydedilir (hata değil, alarm/yeniden deneme döngüsü yok)."""


def _yol(hesap: str):
    return ICERIK / "banka" / f"{hesap}.json"


def al(hesap: str) -> dict | None:
    """İlk onaylı ve kullanılmamış banka öğesi (kopya); yoksa None."""
    try:
        liste = json.loads(_yol(hesap).read_text())
    except (OSError, ValueError):
        return None
    kullanilan = set(oku(f"banka-kullanim-{hesap}.json", []) or [])
    for x in liste if isinstance(liste, list) else []:
        if isinstance(x, dict) and x.get("onayli") is True and not x.get("kullanildi") and x.get("id") and x["id"] not in kullanilan \
                and isinstance(x.get("senaryo"), dict):
            o = json.loads(json.dumps(x))
            o["senaryo"]["_kaynak"] = "banka"
            o["senaryo"]["_banka_id"] = x["id"]
            return o
    return None


def kullanildi(hesap: str, banka_id: str | None) -> None:
    if not banka_id:
        return
    u = oku(f"banka-kullanim-{hesap}.json", []) or []
    if banka_id not in u:
        yaz(f"banka-kullanim-{hesap}.json", (u + [banka_id])[-1000:])


def taslak_satiri(gun: int, tarih: str, neden: str, **ek) -> dict:
    """Kayda düşecek taslak satırı: platform_ayar.paylasildi() False döner (medya_id/link/yayin_denendi yok)."""
    return {"gun": gun, "tarih": tarih, "durum": "taslak", "yayinlanmadi": True, "neden": neden,
            "kayit_zamani": dt.datetime.now().isoformat(timespec="seconds"), **ek}


def taslak_kaydet(hesap: str, kd: str, kayit: list, satir: dict) -> None:
    gunluk(f"{hesap}: {TASLAK_LOG} ({satir.get('neden')})")
    kayit.append(satir)
    yaz(kd, kayit)
