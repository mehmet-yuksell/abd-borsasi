"""ABD (S&P 500) kısa vade alım skoru: yükseliş trendindeki hissede kısa ve sert geri çekilme.

Fikir: uzun vadeli trendi yukarı olan büyük bir hisse birkaç günde sert düşünce çoğu zaman birkaç gün
içinde toparlar. Skor bu geri çekilmenin ne kadar "gergin" olduğunu 0-100 arasında ölçer.

Zamanlama: skor günün KAPANIŞIYLA hesaplanır, alış ERTESİ günün açılışındadır.
Çıkış: kapanış 5 günlük ortalamanın üstüne çıkınca ertesi açılışta sat; en geç 10. işlem gününün kapanışında sat.

Kural 2005-2020 verisiyle seçildi, donduruldu, sonra 2021-2026'da bir kez sınandı (GECMIS).
Kuralı ya da bir ağırlığı değiştirirsen GECMIS geçersiz olur: gecmis_test.py yeniden çalıştırılmalı ve
KURAL_SURUMU artırılmalı.

Yatırım tavsiyesi değildir.
"""

import numpy as np
import pandas as pd

KURAL_SURUMU = 1
MIN_BAR = 252
ALIM_ESIGI = 60
GUCLU_ESIK = 75
EN_FAZLA_GUN = 10
MALIYET = 0.002          # gidiş-dönüş toplam

# Skor bileşenleri: ağırlık, 0 puan alan değer, tam puan alan değer
BILESENLER = {
    "rsi2": (20, 20.0, 2.0),            # 2 günlük RSI
    "dusus_atr": (20, -1.0, -4.0),      # 5 günlük getiri / ATR yüzdesi
    "bant": (16, -0.5, -1.5),           # Bollinger konumu: -1 = alt bant
    "kapanis_yeri": (12, 0.5, 0.05),    # kapanışın gün aralığındaki yeri: 0 = günün dibi
    "dusus5": (12, -0.02, -0.10),       # 5 günlük getiri
    "piyasa5": (20, 0.0, -0.03),        # SPY'nin 5 günlük getirisi
}
# Süzgeçler (hepsi sağlanmalı)
MIN_TREND = 0.05         # kapanış, 200 günlük ortalamanın en az %5 üstünde
MIN_BOSLUK = -0.04       # açılış boşluğu -%4'ten kötü değil (bilanço / haber şoku)
MIN_SOK = -3.5           # günlük düşüş, son 60 günün oynaklığının 3,5 katından büyük değil

# Skor aralığı -> geçmiş sonuç. artı: maliyet sonrası kârla kapanan işlem %, ort: işlem başına ortalama net %.
# "secim" = 2005-2020 (kuralın seçildiği yıllar), "sinav" = 2021-2026 (hiç bakılmamış yıllar).
GECMIS = pd.DataFrame(
    [
        (40, 50, 17984, 66.6, 0.40, 7591, 63.5, 0.27),
        (50, 60, 10582, 67.3, 0.52, 4292, 64.4, 0.42),
        (60, 75, 7811, 67.9, 0.67, 3256, 66.8, 0.69),
        (75, 101, 2576, 69.8, 1.06, 1006, 69.1, 0.92),
    ],
    columns=["alt", "ust", "secim_n", "secim_arti", "secim_ort", "sinav_n", "sinav_arti", "sinav_ort"],
)
TUM_HISSELER_ARTI = 56.2   # aynı çıkış kuralıyla, 2021-2026'da rastgele gün ve hisse


def _olcek(x: pd.Series, sifir: float, tam: float) -> pd.Series:
    return ((x - sifir) / (tam - sifir)).clip(0, 1).fillna(0.0)


def hesapla(df: pd.DataFrame, spy_kapanis: pd.Series) -> pd.DataFrame:
    """Bölünme ve temettüye göre düzeltilmiş Open/High/Low/Close tablosundan her gün için skor.

    İleriye bakmaz. Döner: ham değerler, p_<bileşen> (puan), skor, suzgec, alim (skor >= ALIM_ESIGI ve
    süzgeç tamam), sma5, cikis (kapanış > 5 günlük ortalama).
    """
    o, h, l, c = (df[k].astype(float) for k in ("Open", "High", "Low", "Close"))
    once = c.shift(1)
    r1 = c / once - 1
    r5 = c / c.shift(5) - 1

    tr = pd.concat([h - l, (h - once).abs(), (l - once).abs()], axis=1).max(axis=1)
    atr = _wilder(tr, 14)
    fark = c.diff()
    kazanc = fark.clip(lower=0).ewm(alpha=0.5, adjust=False).mean()
    kayip = (-fark.clip(upper=0)).ewm(alpha=0.5, adjust=False).mean()
    ort20, sapma20 = c.rolling(20).mean(), c.rolling(20).std(ddof=0)
    spy = spy_kapanis.astype(float)

    out = pd.DataFrame(index=df.index)
    out["Close"] = c
    out["rsi2"] = 100 - 100 / (1 + kazanc / kayip)
    out["dusus_atr"] = r5 / (atr / c)
    out["bant"] = (c - ort20) / (2 * sapma20)
    out["kapanis_yeri"] = ((c - l) / (h - l)).fillna(0.5)
    out["dusus5"] = r5
    out["piyasa5"] = (spy / spy.shift(5) - 1).reindex(df.index)
    for ad, (agirlik, sifir, tam) in BILESENLER.items():
        out[f"p_{ad}"] = agirlik * _olcek(out[ad], sifir, tam)
    out["skor"] = out[[f"p_{ad}" for ad in BILESENLER]].sum(axis=1)

    out["trend"] = c / c.rolling(200).mean() - 1
    out["bosluk"] = o / once - 1
    out["sok"] = r1 / r1.rolling(60).std().shift(1)
    yeterli = pd.Series(np.arange(len(df)) >= MIN_BAR, index=df.index)
    out["suzgec"] = ((out["trend"] > MIN_TREND) & (out["bosluk"] > MIN_BOSLUK) & (out["sok"] > MIN_SOK)
                     & out["piyasa5"].notna() & yeterli)
    out["alim"] = out["suzgec"] & (out["skor"] >= ALIM_ESIGI)
    out["sma5"] = c.rolling(5).mean()
    out["cikis"] = c > out["sma5"]
    return out


def _wilder(s: pd.Series, n: int) -> pd.Series:
    """Wilder ortalaması: ilk değer n günün basit ortalaması, sonra (önceki*(n-1) + yeni)/n."""
    x = s.to_numpy(float)
    y = np.full(len(x), np.nan)
    if len(x) >= n:
        y[n - 1] = x[:n].mean()
        for i in range(n, len(x)):
            y[i] = (y[i - 1] * (n - 1) + x[i]) / n
    return pd.Series(y, index=s.index)


def gecmis_oran(skor: float) -> pd.Series | None:
    """Bu skorun aralığındaki geçmiş sonuç; 40'ın altında None."""
    g = GECMIS[(GECMIS["alt"] <= skor) & (skor < GECMIS["ust"])]
    return None if g.empty else g.iloc[0]


def acik_islem(sonuc: pd.DataFrame, acilis: pd.Series) -> dict | None:
    """Son günlerde alım sinyali gelip çıkış koşulu henüz oluşmamış işlem (yoksa None).

    Döner: sinyal (tarih), alis (ertesi açılış), gun (işlemde geçen gün), getiri, sat (bugün çıkış koşulu
    oluştu: yarın açılışta sat).
    """
    n = len(sonuc)
    i, son = max(0, n - 60), None
    alim, cikis = sonuc["alim"].to_numpy(bool), sonuc["cikis"].to_numpy(bool)
    while i < n - 1:
        if not alim[i]:
            i += 1
            continue
        kapanan = next((j for j in range(i + 1, min(i + EN_FAZLA_GUN, n - 1) + 1)
                        if cikis[j] or j == i + EN_FAZLA_GUN), None)
        if kapanan is None or kapanan == n - 1:
            son = {"sinyal": sonuc.index[i], "alis": float(acilis.iloc[i + 1]), "gun": n - 1 - i,
                   "getiri": float(sonuc["Close"].iloc[-1] / acilis.iloc[i + 1] - 1), "sat": kapanan is not None}
            break
        i = kapanan
    return son
