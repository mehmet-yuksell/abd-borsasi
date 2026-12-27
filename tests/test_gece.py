"""Gece işi: ne zaman kayıt yapılır, ne zaman hiçbir dosyaya dokunulmaz."""

import json

import pandas as pd
import pytest
from conftest import SON, bar, getiriler, ny, piyasa

import depo
import gece
import karne
import skor
import tara
import veri

PZT = pd.Timestamp("2026-12-28")
AKSAM = "2026-12-24 16:45"          # 21:45 UTC


@pytest.fixture
def dunya(monkeypatch):
    """12 hisselik S&P 500: DUSEN aday olur, diğerleri olmaz. fiyatlar[...] değiştirilerek senaryo kurulur."""
    kodlar = ["DUSEN", *[f"H{i}" for i in range(11)]]
    durum = {"fiyatlar": {"SPY": piyasa(), "DUSEN": bar(getiriler(1, dusus=True)),
                          **{f"H{i}": bar(getiriler(i + 10)) for i in range(11)}}, "indirme": 0}

    def indir(istenen):
        durum["indirme"] += 1
        assert istenen == kodlar
        return durum["fiyatlar"]

    monkeypatch.setattr(veri, "liste", lambda: pd.DataFrame({"ad": "Şirket", "sektor": "X"}, index=pd.Index(kodlar, name="kod")))
    monkeypatch.setattr(veri, "indir", indir)
    monkeypatch.setattr(veri, "bilanco_tarihi", lambda kod, gun: {"tarih": PZT, "tahmini": False})
    monkeypatch.setattr(gece, "MIN_HISSE", 12)
    return durum


def _calistir(klasor, an, **kw):
    return gece.calistir(klasor, saat=lambda: ny(an), **kw)


def _icerik(klasor):
    return {y.name: y.read_bytes() for y in klasor.iterdir()}


def test_esik_480():
    assert gece.MIN_HISSE == 480


def test_kapanistan_sonra_gun_yazilir(dunya, tmp_path):
    _calistir(tmp_path, AKSAM)
    kayit = karne.oku(tmp_path / karne.KAYIT)
    assert kayit[["tarih", "kod", "surum"]].values.tolist() == [[SON, "DUSEN", skor.KURAL_SURUMU]]
    v = depo.coz((tmp_path / depo.DOSYA).read_text(encoding="utf-8"))
    assert v["tarih"] == SON and list(v["adaylar"].index) == ["DUSEN"] and len(v["tablo"]) == 12
    assert v["bilanco"] == {"DUSEN": {"tarih": PZT, "tahmini": False}}
    assert v["karne"]["gunler"] == [(SON, 1)] and v["karne"]["islemler"][0]["durum"] == "alis_bekliyor"
    # Kaydedilen fiyat ve skor, taramanın o akşam gösterdiğiyle aynı
    assert kayit["fiyat"].iloc[0] == pytest.approx(v["adaylar"].at["DUSEN", "fiyat"])
    assert kayit["skor"].iloc[0] == v["adaylar"].at["DUSEN", "skor"] >= skor.ALIM_ESIGI


def test_ikinci_calisma_hicbir_seyi_degistirmez(dunya, tmp_path):
    _calistir(tmp_path, AKSAM)
    once = _icerik(tmp_path)
    dunya["fiyatlar"]["DUSEN"] = bar(getiriler(1))      # Yahoo sonradan başka fiyat verse bile
    for an in ("2026-12-24 18:30", "2026-12-25 16:45", "2026-12-28 12:00"):     # yedek, tatil, ertesi seans içi
        assert "zaten yazılmış" in _calistir(tmp_path, an)
    assert _icerik(tmp_path) == once and dunya["indirme"] == 1


@pytest.mark.parametrize("an, neden", [
    ("2026-12-24 12:00", "2026-12-24 kapanışı henüz kesin değil"),      # seans sürüyor
    ("2026-12-24 16:10", "2026-12-24 kapanışı henüz kesin değil"),      # kapandı ama fiyat oturmadı
    ("2026-12-28 10:00", "2026-12-28 seansı başladı"),                  # alış anı geçti: geçmişe dönük kayıt yok
    ("2026-12-28 16:45", "beklenen 2026-12-28"),                        # Yahoo günü henüz vermedi
])
def test_uygun_olmayan_anda_kayit_yapilmaz(dunya, tmp_path, an, neden):
    with pytest.raises(gece.KayitYok, match=neden):
        _calistir(tmp_path, an)
    assert _icerik(tmp_path) == {}


def test_kapanis_kesinlesmeden_baslayan_indirme_kaydedilmez(dunya, tmp_path):
    saatler = iter([ny("2026-12-24 16:13"), ny("2026-12-24 16:16")])       # indirme sürerken 16:15 geçildi
    with pytest.raises(gece.KayitYok, match="henüz kesin değil"):
        gece.calistir(tmp_path, saat=lambda: next(saatler))
    assert _icerik(tmp_path) == {}


def test_indirme_surerken_seans_acilirsa_kayit_yapilmaz(dunya, tmp_path):
    saatler = iter([ny("2026-12-28 09:28"), ny("2026-12-28 09:31")])
    with pytest.raises(gece.KayitYok, match="seansı başladı"):
        gece.calistir(tmp_path, saat=lambda: next(saatler))
    assert _icerik(tmp_path) == {}


def test_eksik_veride_kayit_yapilmaz(dunya, tmp_path):
    dunya["fiyatlar"]["H0"] = dunya["fiyatlar"]["H0"].iloc[:-1]     # son günü gelmedi: 12 yerine 11 hisse
    with pytest.raises(gece.KayitYok, match="Yalnızca 11 hisse"):
        _calistir(tmp_path, AKSAM)
    assert _icerik(tmp_path) == {}


def test_ag_hatasinda_hata_koduyla_cikar(monkeypatch, tmp_path, capsys):
    def indir(_):
        raise veri.VeriHatasi("Yahoo'ya ulaşılamadı")
    monkeypatch.setattr(veri, "indir", indir)
    monkeypatch.setattr("sys.argv", ["gece.py", str(tmp_path)])
    assert gece.main() == 1 and "KAYIT YAPILMADI" in capsys.readouterr().out
    assert _icerik(tmp_path) == {}


def test_aday_yoksa_gun_aday_yok_diye_yazilir(dunya, tmp_path):
    dunya["fiyatlar"]["DUSEN"] = bar(getiriler(1))
    _calistir(tmp_path, AKSAM)
    assert karne.oku(tmp_path / karne.KAYIT)["kod"].tolist() == [karne.ADAY_YOK]
    assert depo.coz((tmp_path / depo.DOSYA).read_text(encoding="utf-8"))["karne"]["gunler"] == [(SON, 0)]


def test_kacan_gun_sonradan_doldurulmaz(dunya, tmp_path):
    _calistir(tmp_path, AKSAM)
    ilk = (tmp_path / karne.KAYIT).read_bytes()
    # 28 Aralık'ta iş hiç çalışmadı; 29 Aralık akşamı yalnızca 29'u yazar
    sali = pd.Timestamp("2026-12-29")
    dunya["fiyatlar"] = {k: bar(d["Close"].pct_change().fillna(0).tolist() + [0.001, 0.002], son=sali)
                         for k, d in dunya["fiyatlar"].items()}
    _calistir(tmp_path, "2026-12-29 16:45")
    kayit = karne.oku(tmp_path / karne.KAYIT)
    assert sorted(kayit["tarih"].unique()) == [SON, sali] and (tmp_path / karne.KAYIT).read_bytes().startswith(ilk)


def test_yenile_kaydi_degistirmez(dunya, tmp_path):
    _calistir(tmp_path, AKSAM)
    kayit = (tmp_path / karne.KAYIT).read_bytes()
    dunya["fiyatlar"]["DUSEN"] = bar(getiriler(1))
    _calistir(tmp_path, "2026-12-26 12:00", yenile=True)
    assert (tmp_path / karne.KAYIT).read_bytes() == kayit       # aday kaybolsa da o akşamın kaydı durur
    assert json.loads((tmp_path / depo.DOSYA).read_text(encoding="utf-8"))["uretildi"] == "2026-12-26T17:00:00Z"


def test_tarama_tablosu_panelin_istedigini_tasir(dunya):
    r = tara.tara(dunya["fiyatlar"], veri.liste())
    a = r["tablo"].loc["DUSEN"]
    assert sum(a[f"p_{b}"] for b in skor.BILESENLER) == pytest.approx(a["skor"], abs=0.1)
    assert len(a["cikis"]) == 10 and a["cikis"][-1] == "0" and a["degisim"] == pytest.approx(-2.2)
