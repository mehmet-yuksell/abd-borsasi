"""Ortak test verisi: gerçek NYSE günlerinde yapay fiyatlar. Hiçbir test internete çıkmaz."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import takvim
import veri

SON = pd.Timestamp("2026-12-24")        # perşembe; sonraki işlem günü 28 Aralık pazartesi
GUNLER = takvim.aralik("2025-08-01", "2027-02-26")


def ny(metin: str) -> pd.Timestamp:
    return pd.Timestamp(metin, tz=takvim.NY)


def bar(getiri, son: pd.Timestamp = SON) -> pd.DataFrame:
    """Günlük getirilerden, `son` gününde biten OHLC tablosu."""
    c = 100 * np.cumprod(1 + np.asarray(getiri, float))
    o = np.r_[100, c[:-1]]
    idx = GUNLER[GUNLER <= son][-len(c):]
    return pd.DataFrame({"Open": o, "High": np.maximum(o, c) * 1.002, "Low": np.minimum(o, c) * 0.9995, "Close": c}, index=idx)


def getiriler(tohum: int = 0, dusus: bool = False, n: int = 320) -> np.ndarray:
    """Yükselen trend; dusus=True ise son dört gün sert geri çekilir (süzgeci geçer, skoru 60'ın üstündedir)."""
    g = np.random.default_rng(tohum).normal(0.003, 0.01, n)
    if dusus:
        g[-4:] = -0.022
    return g


def piyasa(dusus: bool = True) -> pd.DataFrame:
    g = getiriler(99) * 0.5
    if dusus:
        g[-5:] = -0.007
    return bar(g)


@pytest.fixture(autouse=True)
def internet_yok(monkeypatch):
    """Yanlışlıkla Yahoo'ya giden test hemen düşsün."""
    def yasak():
        raise AssertionError("test internete çıkmaya çalıştı")
    monkeypatch.setattr(veri, "_yfinance", yasak)
