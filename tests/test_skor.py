"""Skor, süzgeç, çıkış ve tarama testleri (internet gerekmez)."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import gecmis_test
import skor
import tara
import veri


def _bar(getiri, tohum=0) -> pd.DataFrame:
    """Günlük getirilerden OHLC; son gün 2026-12-24."""
    c = 100 * np.cumprod(1 + np.asarray(getiri, float))
    o = np.r_[100, c[:-1]]
    idx = pd.bdate_range(end="2026-12-24", periods=len(c))
    return pd.DataFrame({"Open": o, "High": np.maximum(o, c) * 1.002, "Low": np.minimum(o, c) * 0.9995, "Close": c}, index=idx)


def _trend(n=320, tohum=0):
    return np.random.default_rng(tohum).normal(0.003, 0.01, n)


@pytest.fixture(scope="module")
def spy():
    g = _trend(tohum=99) * 0.5
    g[-5:] = -0.007
    return _bar(g)["Close"]


def _dusen(tohum=1):
    g = _trend(tohum=tohum)
    g[-4:] = -0.022
    return _bar(g)


def test_agirliklar_100_eder():
    assert sum(a for a, _, _ in skor.BILESENLER.values()) == 100


def test_sert_geri_cekilme_sinyal_verir_sakin_hisse_vermez(spy):
    dusen, sakin = skor.hesapla(_dusen(), spy).iloc[-1], skor.hesapla(_bar(_trend(tohum=1)), spy).iloc[-1]
    assert dusen["skor"] >= skor.ALIM_ESIGI and dusen["alim"]
    assert sakin["skor"] < skor.ALIM_ESIGI and not sakin["alim"]


def test_ileriye_bakmaz(spy):
    df = _dusen()
    tam, kesik = skor.hesapla(df, spy), skor.hesapla(df.iloc[:-30], spy.iloc[:-30])
    pd.testing.assert_series_equal(tam["skor"].iloc[:-30], kesik["skor"])


def test_haber_soku_ve_dusus_trendi_elenir(spy):
    sok = _trend(tohum=2)
    sok[-1] = -0.12
    assert not skor.hesapla(_bar(sok), spy)["suzgec"].iloc[-1]
    asagi = -_trend(tohum=3)
    asagi[-4:] = -0.022
    assert not skor.hesapla(_bar(asagi), spy)["alim"].iloc[-1]


def test_gecmisi_kisa_hisse_sinyal_vermez(spy):
    assert not skor.hesapla(_dusen().iloc[-200:], spy)["alim"].any()


def test_gecmis_tablosu():
    assert skor.gecmis_oran(39.9) is None
    assert skor.gecmis_oran(60)["alt"] == 60 and skor.gecmis_oran(100)["alt"] == 75


def _sonuc(alim, cikis, kapanis):
    idx = pd.bdate_range("2026-11-02", periods=len(kapanis))
    return pd.DataFrame({"alim": alim, "cikis": cikis, "Close": [float(x) for x in kapanis]}, index=idx)


def test_acik_islem_yasam_dongusu():
    ac = pd.Series([100.0, 90, 91, 92, 93])
    s = _sonuc([1, 0, 0, 0, 0], [0, 0, 0, 0, 0], [100, 91, 92, 93, 94])
    a = skor.acik_islem(s, ac)
    assert a["alis"] == 90 and a["gun"] == 4 and not a["sat"] and a["getiri"] == pytest.approx(94 / 90 - 1)
    s["cikis"] = [0, 0, 0, 0, 1]
    assert skor.acik_islem(s, ac)["sat"]
    s["cikis"] = [0, 0, 1, 0, 0]
    assert skor.acik_islem(s, ac) is None
    assert skor.acik_islem(_sonuc([0, 0, 1], [0, 0, 0], [1, 1, 1]), pd.Series([1.0, 1, 1])) is None  # henüz alınmadı


def test_islem_getirisi_elle():
    o, c = np.array([10.0, 10, 11, 12] + [12] * 10), np.array([10.0, 10.5, 11.5, 12] + [12] * 10)
    y = gecmis_test.islem_getirisi(o, c, np.array([99.0, 99, 11, 99] + [99] * 10))   # 2. gün çıkış -> 3. açılış
    assert y[0] == pytest.approx(12 / 10 - 1 - skor.MALIYET)


def test_tarama_uctan_uca(spy):
    spy_df = pd.DataFrame({k: spy for k in veri.OHLC})
    bilgi = pd.DataFrame({"ad": ["A", "B", "C"], "sektor": "X"}, index=["AAA", "BBB", "CCC"])
    r = tara.tara({"SPY": spy_df, "AAA": _dusen(), "BBB": _bar(_trend(tohum=1)), "CCC": _dusen().iloc[:-1]}, bilgi)
    assert list(r["adaylar"].index) == ["AAA"] and r["eksik"] == ["CCC"]
    assert r["adaylar"].at["AAA", "gecmis_arti"] in set(skor.GECMIS["sinav_arti"])


def test_seans_durumu():
    gun = pd.Timestamp("2026-12-24")
    ny = lambda s: pd.Timestamp(s, tz="America/New_York")
    assert not tara.kesin_mi(gun, ny("2026-12-24 12:00")) and tara.kesin_mi(gun, ny("2026-12-24 16:20"))
    assert tara.kesin_mi(gun, ny("2026-12-25 09:00"))


def test_yahoo_tablosu_ayiklanir():
    idx = pd.date_range("2026-12-22", periods=3, tz="America/New_York")
    ham = pd.concat({"AAPL": pd.DataFrame({k: [1.0, 2.0, np.nan] for k in veri.OHLC}, index=idx)}, axis=1)
    out = veri.ayikla(ham, ["AAPL", "YOK"])
    assert list(out) == ["AAPL"] and len(out["AAPL"]) == 2 and out["AAPL"].index.tz is None


def test_liste():
    l = veri.liste()
    assert len(l) > 490 and l.index.is_unique and "BRK-B" in l.index
