"""Panelin veri okuması: ağ hatası, bozuk dosya, son başarılı kopya."""

import json

import pandas as pd
import pytest
from conftest import SON, bar, getiriler, ny, piyasa

import depo
import tara
import veri


@pytest.fixture(scope="module")
def metin():
    bilgi = pd.DataFrame({"ad": ["Düşen <b>A.Ş.</b>", "Sakin"], "sektor": "X"}, index=pd.Index(["DUSEN", "SAKIN"], name="kod"))
    r = tara.tara({"SPY": piyasa(), "DUSEN": bar(getiriler(1, dusus=True)), "SAKIN": bar(getiriler(2))}, bilgi)
    islem = {"tarih": SON, "kod": "DUSEN", "skor": 70.0, "fiyat": 1.0, "surum": 1, "durum": "alis_bekliyor", "gun": 0}
    karne = {"gunler": [(SON, 1)], "islemler": [islem], "ozet": {"n": 0, "bekleyen": 1, "sonucsuz": 0}}
    return depo.paketle(r, {"DUSEN": None}, karne, ny("2026-12-24 16:50"))


class Kaynak:
    """Sırayla verilen cevapları döndüren sahte ağ (Exception ise fırlatılır) ve elle ilerletilen saat."""

    def __init__(self, *cevaplar):
        self.cevaplar, self.istek, self.an = list(cevaplar), 0, 0.0

    def getir(self, _):
        self.istek += 1
        c = self.cevaplar[min(self.istek, len(self.cevaplar)) - 1]
        if isinstance(c, Exception):
            raise c
        return c


def _depo(kaynak, tmp_path):
    return depo.Depo("http://x", tmp_path / "onbellek" / "son.json", getir=kaynak.getir, saat=lambda: kaynak.an)


def test_yazilan_dosya_ayni_okunur(metin):
    v = depo.coz(metin)
    assert v["tarih"] == SON and v["uretildi"] == pd.Timestamp("2026-12-24 21:50", tz="UTC")
    assert list(v["adaylar"].index) == ["DUSEN"] and v["bilanco"] == {"DUSEN": None}
    assert v["tablo"].at["DUSEN", "ad"] == "Düşen <b>A.Ş.</b>" and v["karne"]["islemler"][0]["tarih"] == SON
    assert "NaN" not in metin


def test_ag_hatasinda_son_basarili_veri_tarihiyle_gosterilir(metin, tmp_path):
    k = Kaynak(metin, ConnectionError("ağ yok"), metin)
    d = _depo(k, tmp_path)
    assert not d.oku().hata
    k.an = depo.YENILE - 1
    assert not d.oku().hata and k.istek == 1            # süre dolmadan yeniden istenmez
    k.an = depo.YENILE
    o = d.oku()
    assert o.hata and o.veri["tarih"] == SON
    d.oku()
    assert k.istek == 2                                  # hatadan sonra her sayfa açılışında ağa gidilmez
    k.an += depo.HATA_BEKLE
    assert not d.oku().hata and k.istek == 3             # ağ düzelince uyarı kalkar


def test_yeniden_baslayan_panel_diskteki_kopyayi_kullanir(metin, tmp_path):
    _depo(Kaynak(metin), tmp_path).oku()
    o = _depo(Kaynak(TimeoutError()), tmp_path).oku()
    assert o.hata and o.veri["tarih"] == SON


def test_gelistirme_verisi_yedeklenmez(monkeypatch):
    monkeypatch.setenv("ABD_VERI", "deneme.json")
    d = depo.Depo.ortamdan()
    assert d.kaynak == "deneme.json" and d.yedek is None
    monkeypatch.delenv("ABD_VERI")
    d = depo.Depo.ortamdan()
    assert d.kaynak == depo.URL and d.yedek == depo.YEDEK


def test_hic_veri_yoksa_uydurulmaz(tmp_path):
    with pytest.raises(veri.VeriHatasi):
        _depo(Kaynak(ConnectionError()), tmp_path).oku()


@pytest.mark.parametrize("bozuk", ["", "<html>404</html>", "{}", "[]", '{"sema": 99}'])
def test_bozuk_dosya_okunmaz_eldeki_korunur(metin, tmp_path, bozuk):
    with pytest.raises(ValueError):
        depo.coz(bozuk)
    k = Kaynak(metin, bozuk)
    d = _depo(k, tmp_path)
    d.oku()
    k.an = depo.YENILE
    assert d.oku().hata and depo.coz((tmp_path / "onbellek" / "son.json").read_text(encoding="utf-8"))["tarih"] == SON


def test_eksik_tablo_sutunu_reddedilir(metin):
    v = json.loads(metin)
    del v["tablo"]["fiyat"]
    with pytest.raises(ValueError):
        depo.coz(json.dumps(v))
