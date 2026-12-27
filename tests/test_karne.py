"""Canlı karne: kaydın değişmezliği, sonucun elle hesapla ve geçmiş sınamasıyla tutması, özet ve kıyas."""

import numpy as np
import pandas as pd
import pytest
from conftest import GUNLER, SON, bar, piyasa

import gecmis_test
import karne
import skor

GUN = pd.Timestamp("2026-12-01")


def _kayit(tarih, kodlar=("AAA",), surum=skor.KURAL_SURUMU) -> pd.DataFrame:
    return pd.DataFrame({"tarih": pd.Timestamp(tarih), "kod": list(kodlar), "skor": 70.0, "fiyat": 100.0, "surum": surum})


def _seri(acilis, kapanis, ilk=GUN, onceki=300) -> pd.DataFrame:
    """`ilk` günden başlayan verilen fiyatlar; öncesine 5 günlük ortalamayı 100'de tutan `onceki` gün eklenir."""
    i = GUNLER.get_loc(ilk)
    o, c = np.r_[np.full(onceki, 100.0), acilis], np.r_[np.full(onceki, 100.0), kapanis]
    return pd.DataFrame({"Open": o, "High": np.maximum(o, c), "Low": np.minimum(o, c), "Close": c},
                        index=GUNLER[i - onceki:i + len(acilis)])


# --- Sonuç hesabı ------------------------------------------------------------

def test_sonuc_elle_ortalama_ustunde_cikis():
    # Sinyal günü kapanış 90. Ertesi açılış 91 (alış). 2. gün kapanış 96 > 5 gün ort. (100+90+92+96)... -> 3. gün açılışı 97
    df = _seri([95, 91, 93, 97, 99], [90, 89, 96, 98, 99])
    sma = df["Close"].rolling(5).mean()
    assert df["Close"].iloc[-4] < sma.iloc[-4] and df["Close"].iloc[-3] > sma.iloc[-3]     # 1. gün çıkış yok, 2. gün var
    s = karne.durum(df, GUN)
    assert s["durum"] == "kapandi" and s["neden"] == "ortalama" and s["gun"] == 3
    assert (s["alis"], s["satis"]) == (91, 97) and (s["alis_tarihi"], s["satis_tarihi"]) == (df.index[-4], df.index[-2])
    assert s["net"] == pytest.approx(97 / 91 - 1 - 0.002)


def test_sonuc_elle_onuncu_gun_kapanisi():
    kapanis = [90 - i for i in range(12)]           # hep düşer, ortalamanın üstüne hiç çıkmaz
    s = karne.durum(_seri([k + 0.5 for k in kapanis], kapanis), GUN)
    assert s["neden"] == "sure" and s["gun"] == 10
    assert s["net"] == pytest.approx(80 / 89.5 - 1 - 0.002)     # alış 1. gün açılışı, satış 10. gün KAPANIŞI


def test_sonuc_gecmis_sinamasiyla_birebir():
    r = np.random.default_rng(7)
    for _ in range(12):
        c = 100 * np.cumprod(1 + r.normal(0, 0.02, 200))
        o, s = c * (1 + r.normal(0, 0.008, 200)), pd.Series(c).rolling(5).mean().to_numpy()
        beklenen = gecmis_test.islem_getirisi(o, c, s)
        for i in np.flatnonzero(~np.isnan(beklenen)):
            assert karne.islem(o, c, s, i)["net"] == pytest.approx(beklenen[i], abs=1e-12)


def test_sonuclanmamis_durumlar():
    df = _seri([95, 91, 93, 97], [90, 89, 96, 98])
    assert karne.durum(df.iloc[:-3], GUN) == {"durum": "alis_bekliyor", "gun": 0}
    acik = karne.durum(df.iloc[:-2], GUN)
    assert acik["durum"] == "acik" and acik["gun"] == 1 and acik["getiri"] == pytest.approx(89 / 91 - 1)
    assert karne.durum(df.iloc[:-1], GUN)["durum"] == "cikis_bekliyor"      # koşul oluştu, satış açılışı gelmedi
    assert karne.durum(None, GUN)["durum"] == karne.durum(df, SON + pd.Timedelta(days=9))["durum"] == "veri_yok"


# --- Kaydın değişmezliği -----------------------------------------------------

def test_kayit_yalnizca_sona_eklenir(tmp_path):
    yol = tmp_path / karne.KAYIT
    karne.ekle(yol, _kayit("2026-12-01", ["AAA", "BBB"]))
    once = yol.read_bytes()
    karne.ekle(yol, _kayit("2026-12-03", ["CCC"]))
    assert yol.read_bytes().startswith(once) and b"\r" not in yol.read_bytes()
    t = karne.oku(yol)
    assert t["kod"].tolist() == ["AAA", "BBB", "CCC"] and t["tarih"].iloc[-1] == pd.Timestamp("2026-12-03")


def test_ayni_gun_iki_kez_ve_eski_gun_yazilmaz():
    kayit = _kayit("2026-12-03")
    assert karne.yeni_gun(kayit, _kayit("2026-12-03", ["ZZZ"])).empty
    with pytest.raises(karne.KarneHatasi):
        karne.yeni_gun(kayit, _kayit("2026-12-02"))
    assert len(karne.yeni_gun(kayit, _kayit("2026-12-04"))) == 1


def test_aday_yoksa_gun_yine_yazilir(tmp_path):
    yol = tmp_path / karne.KAYIT
    karne.ekle(yol, karne.gun_kaydi({"tarih": SON, "adaylar": pd.DataFrame()}))
    assert yol.read_text(encoding="utf-8") == "tarih,kod,skor,fiyat,surum\n2026-12-24,aday yok,,,1\n"
    kayit = karne.oku(yol)
    assert karne.yazildi(kayit, SON) and karne.durumlar(kayit, karne.oku(tmp_path / karne.SONUC), {}) == []


def test_yazilan_sonuc_yeniden_hesaplanmaz(tmp_path):
    df, kayit, yol = _seri([95, 91, 93, 97, 99], [90, 89, 96, 98, 99]), _kayit(GUN), tmp_path / karne.SONUC
    karne.ekle(yol, karne.yeni_sonuclar(karne.durumlar(kayit, karne.oku(yol), {"AAA": df})))
    ilk = karne.oku(yol)
    assert len(ilk) == 1 and ilk["net"].iloc[0] == pytest.approx(97 / 91 - 1.002, abs=1e-6)
    # Sonradan fiyatlar değişse de, hisse listeden silinse de sonuç aynı kalır ve ikinci kez yazılmaz
    for fiyatlar in ({"AAA": df * 3 + 7}, {}):
        l = karne.durumlar(kayit, ilk, fiyatlar)
        assert l[0]["net"] == ilk["net"].iloc[0] and karne.yeni_sonuclar(l).empty


# --- Özet ve kıyas -----------------------------------------------------------

def _dunya(gun_sayisi: int):
    """AAA 3 günde kârla kapanır, BBB 10. günde zararla. SPY aynı günlerde sabit."""
    n = gun_sayisi
    a = _seri(([95, 91, 93, 97] + [99] * 12)[:n], ([90, 89, 96, 98] + [99] * 12)[:n])
    dusen = [90 - i for i in range(16)]
    b = _seri([k + 0.5 for k in dusen][:n], dusen[:n])
    return {"AAA": a, "BBB": b, "SPY": _seri([100] * n, [100] * n)}


def _hesapla(kayit, fiyatlar):
    bos = {ad: pd.DataFrame(columns=karne.SUTUNLAR[ad]) for ad in (karne.SONUC, karne.KIYAS)}
    l = karne.durumlar(kayit, bos[karne.SONUC], fiyatlar)
    k = karne.yeni_kiyas(kayit, bos[karne.KIYAS], fiyatlar, ["AAA", "BBB"])
    return l, k, karne.ozet(l, k)


def test_ozet_on_gun_dolmadan_sayilmaz():
    kayit = _kayit(GUN, ["AAA", "BBB"])
    l, k, o = _hesapla(kayit, _dunya(10))       # 9 gün geçti: AAA kârla kapandı, BBB sürüyor
    assert {s["kod"]: s["durum"] for s in l} == {"AAA": "kapandi", "BBB": "acik"}
    assert k.empty and o == {"n": 0, "bekleyen": 2, "sonucsuz": 0}      # yalnız kazananı saymak oranı şişirirdi
    _, k, o = _hesapla(kayit, _dunya(11))       # 10. gün doldu
    a, b = (97 / 91 - 1.002) * 100, (80 / 89.5 - 1.002) * 100
    assert (o["n"], o["bekleyen"], o["arti"]) == (2, 0, 50.0) and o["ort"] == pytest.approx((a + b) / 2)
    assert o["en_kotu"]["kod"] == "BBB" and o["en_kotu"]["net"] * 100 == pytest.approx(b)
    assert k["hisse"].iloc[0] == 2 and k["arti"].iloc[0] == 50.0 and k["ort"].iloc[0] == pytest.approx((a + b) / 2, abs=1e-3)


def test_kiyas_islem_sayisiyla_agirliklidir():
    g1, g2 = pd.Timestamp("2026-12-01"), pd.Timestamp("2026-12-02")
    l = [{"tarih": g, "kod": k, "surum": 1, "durum": "kapandi", "net": n} for g, k, n in
         ((g1, "A", 0.01), (g1, "B", 0.02), (g1, "C", -0.05), (g2, "D", 0.03))]
    kiyas = pd.DataFrame({"tarih": [g1, g2], "hisse": [500, 500], "arti": [40.0, 80.0], "ort": [-1.0, 3.0]})
    o = karne.ozet(l, kiyas)
    assert o["n"] == 4 and o["arti"] == 75.0
    assert o["kiyas_arti"] == pytest.approx((3 * 40 + 80) / 4) and o["kiyas_ort"] == pytest.approx((3 * -1 + 3) / 4)


def test_fiyati_kaybolan_aday_gizlenmez_eski_kural_karismaz():
    fiyatlar = _dunya(12)
    kayit = pd.concat([_kayit(GUN, ["AAA", "KAYIP"]), _kayit(GUN, ["BBB"], surum=99)], ignore_index=True)
    l, _, o = _hesapla(kayit, fiyatlar)
    assert o["n"] == 1 and o["sonucsuz"] == 1       # KAYIP ayrıca sayılır; başka sürümün işlemi özete girmez
    assert {s["kod"]: s["durum"] for s in l} == {"AAA": "kapandi", "KAYIP": "veri_yok", "BBB": "kapandi"}


def test_grafikteki_islemler_karneyle_ayni_kuraldan_gelir():
    """Her işlem karne.durum ile aynı; işlemler çakışmaz; işlem dışında kalan hiçbir sinyal atlanmaz."""
    spy, nedenler = piyasa()["Close"], set()
    for tohum in range(40):
        g = np.random.default_rng(tohum).normal(0.002, 0.014, 320)
        g[[-40, -39, -38, -9, -8, -7]] = -0.03
        if tohum % 2:
            g[-37:-24] = -0.004         # ortalamanın üstüne çıkamaz: 10. gün kapanışında satış
        df = bar(g)
        s = skor.hesapla(df, spy)
        islemler, bos = karne.ardisik_islemler(s, df["Open"]), df.index[0]
        for x in islemler:
            beklenen = karne.durum(df, x["sinyal"])
            assert {k: x[k] for k in beklenen} == beklenen and x["sinyal"] >= bos
            assert not s.loc[bos:x["sinyal"], "alim"].iloc[:-1].any()       # boştayken sinyal atlanmadı
            if x["durum"] == "kapandi":
                bos = x["satis_tarihi"] if x["neden"] == "sure" else df.index[df.index.get_loc(x["satis_tarihi"]) - 1]
                nedenler.add(x["neden"])
            else:
                assert x is islemler[-1]
        if not islemler or islemler[-1]["durum"] == "kapandi":
            assert not s.loc[bos:, "alim"].any()
    assert nedenler == {"ortalama", "sure"}      # sınama iki çıkış türünü de gördü
