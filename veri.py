"""S&P 500 listesi ve Yahoo Finance'ten günlük, bölünme/temettü düzeltmeli fiyatlar."""

import time
from pathlib import Path

import pandas as pd

LISTE = Path(__file__).parent / "data" / "sp500.csv"
PIYASA = "SPY"
PARCA = 100          # bir istekte indirilen hisse
OHLC = ["Open", "High", "Low", "Close"]


class VeriHatasi(Exception):
    """Kullanıcıya gösterilecek hazır Türkçe mesajı taşır."""


def liste() -> pd.DataFrame:
    """kod (indeks), ad, sektor."""
    return pd.read_csv(LISTE, keep_default_na=False).set_index("kod")


def ayikla(ham: pd.DataFrame, kodlar: list[str]) -> dict[str, pd.DataFrame]:
    """yf.download(group_by="ticker") çıktısını hisse başına temiz tabloya çevirir; eksik fiyatlı günler atılır."""
    out = {}
    for kod in kodlar:
        if kod not in ham.columns.get_level_values(0):
            continue
        df = ham[kod].dropna(subset=OHLC)
        if df.empty:
            continue
        idx = pd.DatetimeIndex(df.index)
        df.index = idx.tz_localize(None) if idx.tz is not None else idx
        out[kod] = df[~df.index.duplicated(keep="last")].sort_index()
    return out


def indir(kodlar: list[str], donem: str = "2y") -> dict[str, pd.DataFrame]:
    """Hisseler + SPY. SPY gelmezse skor hesaplanamaz: VeriHatasi."""
    import yfinance as yf

    hepsi = [PIYASA, *[k for k in kodlar if k != PIYASA]]
    out = {}
    for i in range(0, len(hepsi), PARCA):
        parca = hepsi[i:i + PARCA]
        for deneme in range(3):
            try:
                ham = yf.download(parca, period=donem, auto_adjust=True, group_by="ticker", progress=False)
            except Exception:
                ham = None
            if ham is not None and not ham.empty:
                out.update(ayikla(ham, parca))
                break
            time.sleep(3 * (deneme + 1))
    if PIYASA not in out:
        raise VeriHatasi("Yahoo Finance'ten veri alınamadı. İnternet bağlantını kontrol edip birkaç dakika sonra yeniden dene.")
    return out
