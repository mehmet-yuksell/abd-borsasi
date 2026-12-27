"""Takip listesi: bozuk kayda dayanıklılık, kâr/zarar ve çık/bekle durumunun kuralla aynı olması."""

import numpy as np
import pandas as pd
import pytest
from conftest import SON, bar, piyasa

import skor
import takip
import takvim


def _satir(fiyat=110.0, cikis="0000000000"):
    return pd.Series({"fiyat": fiyat, "cikis": cikis})


def test_bozuk_kayit_atlanir():
    for bozuk in ("", "{", "null", '{"kod": "AAPL"}', "[1, null, {}]", '[{"kod": "<script>"}]', '[{"kod": 5}]'):
        assert takip.coz(bozuk) == []
    liste = takip.coz('[{"kod": "AAPL", "alis": "abc", "adet": -3, "tarih": "dün"}, {"kod": "BRK-B", "alis": 500.5, "adet": 2, "tarih": "2026-12-22"},'
                      ' {"kod": "AAPL", "alis": 1e999}]')
    assert liste == [{"kod": "AAPL", "alis": None, "adet": None, "tarih": None},
                     {"kod": "BRK-B", "alis": 500.5, "adet": 2.0, "tarih": "2026-12-22"}]
    assert takip.coz(takip.yaz(liste)) == liste


def test_ayni_hisse_iki_kez_eklenmez():
    liste = takip.ekle(takip.ekle([], takip.kayit("AAPL")), takip.kayit("MSFT"))
    liste = takip.ekle(liste, takip.kayit("AAPL", 100))
    assert [(k["kod"], k["alis"]) for k in liste] == [("AAPL", 100.0), ("MSFT", None)]
    assert [k["kod"] for k in takip.cikar(liste, "AAPL")] == ["MSFT"]


def test_kar_zarar_elle_hesapla_tutar():
    d = takip.durum(takip.kayit("AAPL", alis=100, adet=3), _satir(fiyat=110.0), SON)
    assert d["kz"] == pytest.approx(10.0) and d["kz_dolar"] == pytest.approx(30.0)
    d = takip.durum(takip.kayit("AAPL", alis=100), _satir(fiyat=95.0), SON)
    assert d["kz"] == pytest.approx(-5.0) and d["kz_dolar"] is None


def test_elimde_olmayan_ve_verisi_olmayan():
    assert takip.durum(takip.kayit("AAPL"), _satir(), SON) == {"durum": "izle"}
    assert takip.durum(takip.kayit("AAPL", alis=5), None, SON) == {"durum": "veri_yok"}


def test_alis_tarihi_yoksa_yalnizca_son_kapanisa_bakilir():
    k = takip.kayit("AAPL", alis=100)
    assert takip.durum(k, _satir(cikis="1111111110"), SON)["durum"] == "bekle"
    d = takip.durum(k, _satir(cikis="0000000001"), SON)
    assert d["durum"] == "cik" and d["kosul"] == SON and d["gun"] is None


@pytest.mark.parametrize("isgunu_once, cikis, beklenen", [
    (0, "1111111110", ("bekle", None, 1, None)),        # bugün alındı: önceki günlerin işaretleri sayılmaz
    (0, "0000000001", ("cik", "ortalama", 1, 0)),
    (3, "0000000100", ("cik", "ortalama", 4, 2)),       # koşul iki gün önce oluşmuş
    (8, "1000000000", ("bekle", None, 9, None)),
    (9, "0000000000", ("cik", "sure", 10, 0)),          # 10. gün
    (9, "0000000001", ("cik", "sure", 10, 0)),          # 10. günde satış zaten kapanıştadır
    (9, "0000000010", ("cik", "ortalama", 10, 1)),
    (14, "0000000001", ("cik", "sure", 15, 5)),         # süre beş gün önce dolmuş
])
def test_cikis_kurali(isgunu_once, cikis, beklenen):
    gun = lambda n: takvim.aralik("2026-11-01", SON)[-1 - n]
    d = takip.durum(takip.kayit("AAPL", tarih=gun(isgunu_once)), _satir(cikis=cikis), SON)
    kosul = None if beklenen[3] is None else gun(beklenen[3])
    assert (d["durum"], d["neden"], d["gun"], d["kosul"]) == (*beklenen[:3], kosul)


def test_gelecek_tarihli_alis_bekler():
    d = takip.durum(takip.kayit("AAPL", tarih="2026-12-28"), _satir(cikis="1111111111"), SON)
    assert d["durum"] == "bekle" and d["gun"] == 0


def test_kuralin_acik_islemiyle_ayni_sonucu_verir():
    """Kuralın bugün açık saydığı her işlem, aynı alış tarihiyle listeye yazılınca aynı kararı vermeli."""
    spy, gorulen = piyasa()["Close"], set()
    for tohum in range(120):
        g = np.random.default_rng(tohum).normal(0.003, 0.012, 320)
        g[-9:-6] = -0.03
        df = bar(g)
        s = skor.hesapla(df, spy)
        a = skor.acik_islem(s, df["Open"])
        if a is None:
            continue
        cikis = "".join("1" if x else "0" for x in s["cikis"].iloc[-10:])
        d = takip.durum(takip.kayit("AAPL", tarih=takvim.sonraki(a["sinyal"])), _satir(cikis=cikis), SON)
        assert (d["durum"] == "cik", d["gun"]) == (a["sat"], a["gun"]), tohum
        gorulen.add((a["sat"], a["gun"]))
    assert {s for s, _ in gorulen} == {True, False} and len(gorulen) >= 5      # sınama boşa geçmesin
