"""Kuralın geçmiş sınaması. skor.GECMIS tablosu bu betiğin çıktısıdır.

    python gecmis_test.py

Veri: github.com/Johnbrick123/sp500-data (S&P 500'e o gün üye olan TÜM şirketler, batanlar ve çıkanlar dahil;
ilk çalıştırmada ~240 MB indirilir, .onbellek/ klasöründe kalır).

Dürüstlük kuralları:
- Hisse yalnızca o gün endekste üyeyse sayılır (bugünün kazananlarıyla geçmişi test etme hatası yok).
- Skor kapanışta, alış ertesi açılışta; her işlemden %0,2 maliyet düşülür.
- Kural 2005-2020'ye bakılarak seçildi. 2021-2026 sınavdır: oraya bakarak kural DEĞİŞTİRİLMEZ. Değiştirirsen
  o yıllar artık sınav olmaktan çıkar ve tek gerçek kanıt bundan sonraki canlı kayıt olur.
"""

import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

import skor

KAYNAK = "https://github.com/Johnbrick123/sp500-data/releases/download/data/"
DOSYALAR = ("prices.parquet", "membership_intervals.parquet", "no_trade_days.csv")
ONBELLEK = Path(__file__).parent / ".onbellek"
SINAV = "2021-01-01"


def veri_yolu(ad: str) -> Path:
    yol = ONBELLEK / ad
    if not yol.exists():
        ONBELLEK.mkdir(exist_ok=True)
        print(f"{ad} indiriliyor...")
        gecici = yol.with_suffix(".parca")
        urllib.request.urlretrieve(KAYNAK + ad, gecici)
        gecici.replace(yol)
    return yol


def islem_getirisi(o: np.ndarray, c: np.ndarray, sma5: np.ndarray) -> np.ndarray:
    """Her gün için: o gün sinyal gelseydi ertesi açılıştan alıp çıkış kuralıyla satınca net getiri."""
    n, gun = len(c), skor.EN_FAZLA_GUN
    y = np.full(n, np.nan)
    for i in range(n - gun - 1):
        alis = o[i + 1]
        if not alis > 0:
            continue
        satis = c[i + gun]
        for j in range(i + 1, i + gun):
            if c[j] > sma5[j]:
                satis = o[j + 1]
                break
        y[i] = satis / alis - 1 - skor.MALIYET
    return y


def hisse(kod: str, d: pd.DataFrame, spy: pd.Series, uyelik: list, islemsiz: set, son: pd.Timestamp) -> pd.DataFrame | None:
    d = d.drop_duplicates("date").set_index("date").sort_index()
    oran = d["adj_close"] / d["close"]
    b = pd.DataFrame({"Open": d["open"] * oran, "High": d["high"] * oran, "Low": d["low"] * oran, "Close": d["adj_close"]})
    eksik = b.isna().any(axis=1) | ~(d["volume"] > 0) | np.array([(kod, t) in islemsiz for t in d.index])
    b = b.apply(lambda s: s.fillna(b["Close"]))
    b["High"], b["Low"] = b.max(axis=1), b.min(axis=1)
    if len(b) <= skor.MIN_BAR:
        return None
    if b.index[-1] < son - pd.Timedelta(days=15):     # borsadan çıkan: son fiyatla taşınır, sonucu kaybolmaz
        gunler = pd.bdate_range(b.index[-1] + pd.Timedelta(days=1), periods=25)
        b = pd.concat([b, pd.DataFrame(b["Close"].iloc[-1], index=gunler, columns=b.columns)])
        eksik = eksik.reindex(b.index, fill_value=True)
    s = skor.hesapla(b, spy)
    s["net"] = islem_getirisi(b["Open"].to_numpy(), b["Close"].to_numpy(), s["sma5"].to_numpy())
    uye = np.zeros(len(s), bool)
    for bas, bit in uyelik:
        uye |= (s.index >= bas) & ((s.index < bit) if pd.notna(bit) else True)
    gecerli = uye & ~eksik.to_numpy() & ~eksik.shift(-1, fill_value=True).to_numpy() & s["net"].notna().to_numpy()
    gecerli[:skor.MIN_BAR] = False
    return s.loc[gecerli, ["skor", "suzgec", "net"]].assign(kod=kod)


def main() -> None:
    p = pd.read_parquet(veri_yolu(DOSYALAR[0]), columns=["date", "ticker", "open", "high", "low", "close", "volume", "adj_close"])
    p["date"] = pd.to_datetime(p["date"])
    p = p[p["date"] >= "2002-01-01"].dropna(subset=["close", "adj_close"])
    m = pd.read_parquet(veri_yolu(DOSYALAR[1]))
    m = m[m["end"].isna() | (m["end"] > "2004-01-01")]
    n = pd.read_csv(veri_yolu(DOSYALAR[2]), parse_dates=["date"])
    islemsiz = set(zip(n["ticker"], n["date"]))
    uyelik = {k: list(zip(g["start"], g["end"])) for k, g in m.groupby("ticker")}
    spy = p[p["ticker"] == "SPY"].set_index("date")["adj_close"].sort_index()
    print("Hesaplanıyor (birkaç dakika)...")
    parcalar = [hisse(k, d, spy, uyelik[k], islemsiz, p["date"].max()) for k, d in p[p["ticker"].isin(uyelik)].groupby("ticker")]
    t = pd.concat([x for x in parcalar if x is not None])
    t = t[t.index >= "2005-01-01"]

    for ad, d in (("2005-2020 (seçim)", t[t.index < SINAV]), ("2021-2026 (sınav)", t[t.index >= SINAV])):
        print(f"\n{ad}\n  {'tüm hisseler':14s} n={len(d):8d}  kârlı %{(d['net'] > 0).mean() * 100:.1f}  ort. net %{d['net'].mean() * 100:+.2f}")
        for alt, ust in zip(skor.GECMIS["alt"], skor.GECMIS["ust"]):
            x = d[d["suzgec"] & (d["skor"] >= alt) & (d["skor"] < ust)]["net"]
            print(f"  skor {alt}-{min(ust, 100):<8d} n={len(x):8d}  kârlı %{(x > 0).mean() * 100:.1f}  ort. net %{x.mean() * 100:+.2f}"
                  f"  %10+ zarar %{(x < -0.10).mean() * 100:.1f}")
    x = t[t["suzgec"] & (t["skor"] >= skor.ALIM_ESIGI)]
    print("\nYıllara göre, skor 60+ (işlem, kârlı %, ort. net %)")
    for yil, g in x.groupby(x.index.year)["net"]:
        print(f"  {yil}  {len(g):5d}  {(g > 0).mean() * 100:5.1f}  {g.mean() * 100:+.2f}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
