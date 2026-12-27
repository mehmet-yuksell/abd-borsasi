"""Takip listesi: liste modeli ve her hisse için kurala göre "bekle / çık" durumu (arayüzden bağımsız).

Kayıt: {"kod": "HAS", "alis": 106.33 | None, "adet": 10.0 | None, "tarih": "2026-12-22" | None}. Alış fiyatı ya da
tarihi girilmiş hisse "elimde" sayılır.

Çıkış, gecmis_test.islem_getirisi ile aynı kuraldır: alış gününden başlayarak ilk 9 günde kapanış 5 günlük
ortalamanın üstüne çıkarsa ertesi açılışta, çıkmazsa 10. günün kapanışında satış.
"""

import json
import math
import re

import pandas as pd

import skor
import takvim

KOD = re.compile(r"[A-Z][A-Z0-9.-]{0,6}")
EN_FAZLA = 100      # listedeki hisse sayısı


# ---------------------------------------------------------------------------
# Liste
# ---------------------------------------------------------------------------

def kayit(kod: str, alis=None, adet=None, tarih=None) -> dict:
    """Doğrulanmış kayıt. Geçersiz kodda ValueError; geçersiz sayı ya da tarih boş sayılır."""
    if not isinstance(kod, str) or not KOD.fullmatch(kod):
        raise ValueError(f"Geçersiz hisse kodu: {kod!r}")
    return {"kod": kod, "alis": _sayi(alis), "adet": _sayi(adet), "tarih": _tarih(tarih)}


def _sayi(x) -> float | None:
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if x > 0 and math.isfinite(x) else None


def _tarih(x) -> str | None:
    try:
        t = pd.Timestamp(x)
    except (TypeError, ValueError):
        return None
    return None if pd.isna(t) else f"{t:%Y-%m-%d}"


def ekle(liste: list[dict], yeni: dict) -> list[dict]:
    """Aynı kod varsa yerinde günceller, yoksa sona ekler (yeni liste döner)."""
    if any(k["kod"] == yeni["kod"] for k in liste):
        return [yeni if k["kod"] == yeni["kod"] else k for k in liste]
    return [*liste, yeni]


def cikar(liste: list[dict], kod: str) -> list[dict]:
    return [k for k in liste if k["kod"] != kod]


def yaz(liste: list[dict]) -> str:
    return json.dumps(liste, ensure_ascii=False)


def coz(metin: str) -> list[dict]:
    """Tarayıcıdaki kayıttan liste; bozuk kayıt ya da satır atlanır."""
    try:
        ham = json.loads(metin)
    except ValueError:
        return []
    liste: list[dict] = []
    for k in ham if isinstance(ham, list) else []:
        try:
            liste = ekle(liste, kayit(k["kod"], k.get("alis"), k.get("adet"), k.get("tarih")))
        except (ValueError, TypeError, KeyError, AttributeError):
            continue
    return liste[:EN_FAZLA]


# ---------------------------------------------------------------------------
# Durum
# ---------------------------------------------------------------------------

def elimde(k: dict) -> bool:
    return k["alis"] is not None or k["tarih"] is not None


def durum(k: dict, satir: pd.Series | None, son: pd.Timestamp) -> dict:
    """Hissenin son taramaya göre durumu. satir: tarama tablosundaki satırı; son: taramanın günü.

    durum: "veri_yok" | "izle" (elimde değil) | "bekle" | "cik". Elimdeyse ayrıca kz (% kâr/zarar), kz_dolar (fiyat
    ya da adet yoksa None), neden ("ortalama" | "sure" | None), gun (alıştan bu yana işlem günü; alış tarihi yoksa
    None) ve kosul (çıkış koşulunun oluştuğu gün).
    """
    if satir is None:
        return {"durum": "veri_yok"}
    if not elimde(k):
        return {"durum": "izle"}
    alis = k["alis"]
    return {"kz": (satir["fiyat"] / alis - 1) * 100 if alis else None,
            "kz_dolar": (satir["fiyat"] - alis) * k["adet"] if alis and k["adet"] else None,
            **_cikis(k["tarih"], satir["cikis"], son)}


def _cikis(tarih: str | None, isaretler: str, son: pd.Timestamp) -> dict:
    """isaretler: son günlerin çıkış koşulu ("1" = kapanış 5 günlük ortalamanın üstünde), en yenisi sonda."""
    if tarih is None:       # süre sayılamaz, yalnızca son kapanışa bakılır
        if isaretler[-1] == "1":
            return {"durum": "cik", "neden": "ortalama", "gun": None, "kosul": son}
        return {"durum": "bekle", "neden": None, "gun": None, "kosul": None}
    gunler = takvim.aralik(pd.Timestamp(tarih), son)
    gun = len(gunler)
    if gun <= len(isaretler):       # daha eski alışta ortalama koşulu bilinmez, ama süre zaten dolmuştur
        isaretli = zip(gunler[:skor.EN_FAZLA_GUN - 1], isaretler[len(isaretler) - gun:])
        kosul = next((g for g, x in isaretli if x == "1"), None)
        if kosul is not None:
            return {"durum": "cik", "neden": "ortalama", "gun": gun, "kosul": kosul}
    if gun >= skor.EN_FAZLA_GUN:
        return {"durum": "cik", "neden": "sure", "gun": gun, "kosul": gunler[skor.EN_FAZLA_GUN - 1]}
    return {"durum": "bekle", "neden": None, "gun": gun, "kosul": None}
