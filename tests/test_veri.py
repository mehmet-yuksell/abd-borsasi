"""Yahoo katmanı: eksik gelenin yeniden istenmesi, ağ hatası, sertifika yolu, bilanço tarihi."""

import os
from types import SimpleNamespace

import certifi
import numpy as np
import pandas as pd
import pytest
from conftest import SON, bar, getiriler

import veri


def _yahoo(monkeypatch, cevap):
    """Sahte yf.download; istenen kod listelerini döndürür. cevap(kodlar, istek no) -> {kod: tablo}."""
    istekler = []

    def download(kodlar, **_):
        istekler.append(list(kodlar))
        tablolar = cevap(kodlar, len(istekler))
        return pd.concat(tablolar, axis=1) if tablolar else pd.DataFrame()

    monkeypatch.setattr(veri, "_yfinance", lambda: SimpleNamespace(download=download))
    monkeypatch.setattr(veri.time, "sleep", lambda _: None)
    return istekler


def test_gelmeyen_ve_son_gunu_eksik_hisse_yeniden_istenir(monkeypatch):
    tam = bar(getiriler(1))
    eksik = tam.copy()
    eksik.loc[SON, "Close"] = np.nan        # Yahoo bazen son günü kapanışsız veriyor

    def cevap(kodlar, no):
        t = {k: tam for k in kodlar}
        if no == 1:
            t.pop("YOK"), t.update(ESKI=eksik)
        return t

    istekler = _yahoo(monkeypatch, cevap)
    out = veri.indir(["AAA", "YOK", "ESKI"])
    assert istekler == [["SPY", "AAA", "YOK", "ESKI"], ["YOK", "ESKI"]]
    assert set(out) == {"SPY", "AAA", "YOK", "ESKI"} and all(d.index[-1] == SON for d in out.values())


def test_surekli_eksik_hisse_taramayi_durdurmaz(monkeypatch):
    istekler = _yahoo(monkeypatch, lambda kodlar, _: {k: bar(getiriler(1)) for k in kodlar if k != "YOK"})
    assert set(veri.indir(["AAA", "YOK"])) == {"SPY", "AAA"} and len(istekler) == 3


def test_ag_hatasinda_hemen_vazgecilir(monkeypatch):
    def cevap(*_):
        raise ConnectionError("ağ yok")

    istekler = _yahoo(monkeypatch, cevap)
    with pytest.raises(veri.VeriHatasi):
        veri.indir([f"H{i}" for i in range(500)])
    assert len(istekler) == 3       # tur başına tek istek; 6 parçanın hepsi denenmez


def test_ascii_disi_proje_yolunda_sertifika_kopyalanir(monkeypatch, tmp_path):
    asil = tmp_path / "abd-borsası" / "cacert.pem"
    asil.parent.mkdir()
    asil.write_text("sertifika")
    gecici = tmp_path / "temp"
    gecici.mkdir()
    monkeypatch.setattr(certifi, "where", lambda: str(asil))
    monkeypatch.setattr(veri.tempfile, "gettempdir", lambda: str(gecici))
    monkeypatch.setattr(veri, "WINDOWS", True)
    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    monkeypatch.setenv("CURL_CA_BUNDLE", "")        # sınamadan sonra eski haline dönsün
    veri._sertifika_ayarla()
    kopya = os.environ["CURL_CA_BUNDLE"]
    assert "borsası" not in kopya and open(kopya).read() == "sertifika"
    monkeypatch.setenv("CURL_CA_BUNDLE", "")
    monkeypatch.setattr(veri, "WINDOWS", False)
    veri._sertifika_ayarla()
    assert os.environ["CURL_CA_BUNDLE"] == ""       # Linux'ta dokunulmaz


def _bilgi(monkeypatch, **alanlar):
    def an(metin):
        return int(pd.Timestamp(metin, tz="America/New_York").timestamp()) if metin else None
    bilgi = {k: v if isinstance(v, bool) else an(v) for k, v in alanlar.items()}
    monkeypatch.setattr(veri, "_yfinance", lambda: SimpleNamespace(Ticker=lambda _: SimpleNamespace(get_info=lambda: bilgi)))


def test_bilanco_tarihi(monkeypatch):
    # Akşam 16:00 New York = Türkiye'de ertesi gün değil ama 23:00; gün New York'a göre alınmalı
    _bilgi(monkeypatch, earningsTimestamp="2026-10-20 16:00", earningsTimestampStart="2026-12-29 20:00",
           earningsTimestampEnd="2027-01-02 16:00", isEarningsDateEstimate=True)
    assert veri.bilanco_tarihi("X", SON) == {"tarih": pd.Timestamp("2026-12-29"), "tahmini": True}
    _bilgi(monkeypatch, earningsTimestamp="2026-12-24 16:00")
    assert veri.bilanco_tarihi("X", SON) == {"tarih": SON, "tahmini": False}     # sinyal günü akşamı açıklanıyor


def test_bilanco_bilinmiyorsa_uydurulmaz(monkeypatch):
    _bilgi(monkeypatch, earningsTimestamp="2026-10-20 16:00")    # yalnızca geçmiş bilanço
    assert veri.bilanco_tarihi("X", SON) is None
    _bilgi(monkeypatch)
    assert veri.bilanco_tarihi("X", SON) is None

    def hata():
        raise ConnectionError
    monkeypatch.setattr(veri, "_yfinance", hata)
    assert veri.bilanco_tarihi("X", SON) is None
