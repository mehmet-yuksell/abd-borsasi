"""Türkçe sayı, yüzde, para, tarih ve saat biçimleri."""

import pandas as pd

import takvim

EKSI = "−"
BOS = "—"
AYLAR = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")
GUNLER = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")

SEKTORLER = {
    "Industrials": "Sanayi", "Financials": "Finans", "Information Technology": "Bilgi teknolojisi", "Health Care": "Sağlık",
    "Consumer Discretionary": "Döngüsel tüketim", "Consumer Staples": "Temel tüketim", "Utilities": "Kamu hizmetleri",
    "Real Estate": "Gayrimenkul", "Materials": "Hammadde", "Energy": "Enerji", "Communication Services": "İletişim",
}


def _eksik(x) -> bool:
    return x is None or x != x


def sayi(x, basamak: int = 2) -> str:
    """1234.5 -> "1.234,50"; eksik değer "—"."""
    if _eksik(x):
        return BOS
    x = round(float(x), basamak)
    metin = f"{abs(x):,.{basamak}f}".translate(str.maketrans(",.", ".,"))
    return f"{EKSI}{metin}" if x < 0 else metin


def yuzde(x, basamak: int = 1, isaretli: bool = True) -> str:
    """3.27 -> "+%3,3"; -4.2 -> "−%4,2"; isaretli=False -> "%3,3"."""
    if _eksik(x):
        return BOS
    x = round(float(x), basamak)
    isaret = "" if not isaretli or x == 0 else "+" if x > 0 else EKSI
    return f"{isaret}%{sayi(abs(x), basamak)}"


def dolar(x, basamak: int = 2, isaretli: bool = False) -> str:
    if _eksik(x):
        return BOS
    return ("+" if isaretli and round(float(x), basamak) > 0 else "") + f"{sayi(x, basamak)}\u00a0$"


def tarih(t: pd.Timestamp) -> str:
    """24.12.2026"""
    return f"{t:%d.%m.%Y}"


def gun(t: pd.Timestamp, yil: bool = False) -> str:
    """24 Aralık Perşembe; yil=True ise 24 Aralık 2026 Perşembe"""
    return f"{t.day} {AYLAR[t.month - 1]} {f'{t.year} ' if yil else ''}{GUNLER[t.dayofweek]}"


def gun_kisa(t: pd.Timestamp) -> str:
    """24 Ara"""
    return f"{t.day} {AYLAR[t.month - 1][:3]}"


def acilis_saati(t: pd.Timestamp) -> str:
    """O işlem gününün New York açılışı, Türkiye saatiyle: "17:30 TSİ" (yazın 16:30)."""
    return f"{takvim.acilis(t).tz_convert(takvim.TR):%H:%M} TSİ"
