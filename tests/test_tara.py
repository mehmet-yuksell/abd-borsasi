"""Tarama: çıkış nedeni, yaklaşanlar, gösterilen skor ve verisi eksik hisseler."""

import numpy as np
import pandas as pd
import pytest
from conftest import SON, bar, getiriler, piyasa

import skor
import tara
import veri


def _geri_cekilen(gun: int) -> dict[str, pd.DataFrame]:
    """Sinyali `gun` işlem günü önce veren, o günden beri 5 günlük ortalamanın altında kalan AAPL."""
    g, m = getiriler(1, n=340), getiriler(99, n=340) * 0.5
    g[-25:-21], g[-21:], m[-26:-21] = -0.022, -0.004, -0.007
    df, spy = bar(g), bar(m)
    sinyal = np.flatnonzero(skor.hesapla(df, spy["Close"])["alim"].iloc[300:])[0] + 300
    return {"SPY": spy.iloc[:sinyal + gun + 1], "AAPL": df.iloc[:sinyal + gun + 1]}


@pytest.mark.parametrize("gun, sat, neden", [(9, False, None), (10, True, "sure")])
def test_onuncu_gunde_cikis_nedeni_suredir(gun, sat, neden):
    a = tara.tara(_geri_cekilen(gun), veri.liste())["acik"]
    assert [(x["kod"], x["gun"], x["sat"], x["neden"]) for x in a] == [("AAPL", gun, sat, neden)]


def test_gosterilen_skor_esigi_gecmis_gibi_yuvarlanmaz():
    assert tara.gosterilen(59.97) == 59.9 and tara.gosterilen(60.0) == 60.0 and tara.gosterilen(74.999) == 74.9
    assert np.isnan(tara.gosterilen(np.nan))


def test_yaklasanlar_suzgeci_gecen_40_60_arasi():
    t = pd.DataFrame({"skor": [72.0, 59.9, 40.0, 39.9, 55.0], "suzgec": [True, True, True, True, False],
                      "alim": [True, False, False, False, False]}, index=list("ABCDE"))
    assert list(tara.yaklasanlar(t).index) == ["B", "C"]


def test_verisi_eksik_hisse_atlanir_ve_bildirilir():
    fiyatlar = {"SPY": piyasa(), "AAPL": bar(getiriler(1, dusus=True)), "MSFT": bar(getiriler(2)).iloc[:-1],   # son günü yok
                "HAS": bar(getiriler(3, n=skor.MIN_BAR))}                                                       # geçmişi kısa
    r = tara.tara(fiyatlar, veri.liste().loc[["AAPL", "MSFT", "HAS", "MMM"]])
    assert r["tarih"] == SON and list(r["tablo"].index) == ["AAPL"] and r["eksik"] == ["MSFT", "HAS", "MMM"]
    with pytest.raises(veri.VeriHatasi):
        tara.tara({"SPY": piyasa()}, veri.liste())
