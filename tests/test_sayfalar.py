"""Sayfalar Streamlit'in test aracıyla gerçekten çalıştırılır: içerik, uyarılar, yasak ifadeler."""

import html
import re
import sys
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
from conftest import SON, bar, getiriler, ny, piyasa
from streamlit.runtime.state import QueryParamsProxy
from streamlit.testing.v1 import AppTest

import depo
import karne
import takip
import takvim
import tara
import ui
import veri
from ui import panel

KOK = Path(__file__).resolve().parent.parent
BUGUN, DETAY, TAKIP, KARNE, NASIL = (f"sayfalar/{ad}.py" for ad in ("bugun", "hisse_detay", "takip_listem", "canli_karne", "nasil_calisir"))
SAYFALAR = [BUGUN, DETAY, TAKIP, KARNE, NASIL]
AKSAM = "2026-12-24 18:00"
YASAK = re.compile(r"kesin(likle)? (yükselir|kazan|kâr)|garanti|risksiz|kaçırma", re.IGNORECASE)
PZT = pd.Timestamp("2026-12-28")


def _cikan(n=320):
    """Dört gün önce aday olmuş, son gün 5 günlük ortalamanın üstünde kapanmış hisse."""
    g = getiriler(1, n=n)
    g[-8:-4], g[-4:] = -0.022, [-0.001, -0.001, -0.001, 0.04]
    return bar(g)


FIYATLAR = {"SPY": piyasa(), "AAPL": bar(getiriler(1, dusus=True)), "MSFT": bar(getiriler(2)), "HAS": _cikan()}


def son_json(adaysiz=False, bilanco=None, gunler=((SON, 1),), islemler=(), ozet=None) -> str:
    fiyatlar = {k: d for k, d in FIYATLAR.items() if k != "AAPL"} if adaysiz else FIYATLAR
    r = tara.tara(fiyatlar, veri.liste())
    assert list(r["adaylar"].index) == ([] if adaysiz else ["AAPL"])
    return depo.paketle(r, {"AAPL": bilanco}, {"gunler": list(gunler), "islemler": list(islemler),
                                               "ozet": ozet or {"n": 0, "bekleyen": 0, "sonucsuz": 0}}, ny(AKSAM))


@pytest.fixture
def ac(monkeypatch, tmp_path):
    """ac(sayfa, ...) sayfayı çizer; .metin sayfadaki tüm HTML metnidir. metin=None: sonuç dosyası yok."""
    monkeypatch.chdir(KOK)

    def _ac(sayfa=BUGUN, metin="", an=AKSAM, liste=None, kod=None, yahoo=True):
        kaynak = tmp_path / "son.json"
        if metin is not None:
            kaynak.write_text(metin or son_json(), encoding="utf-8")
        d = depo.Depo(str(kaynak), None)
        monkeypatch.setattr(panel, "_depo", lambda: d)
        monkeypatch.setattr(takvim, "simdi", lambda: ny(an))

        def indir(kodlar, donem="2y", tur=3, bekleme=0):
            if not yahoo:
                raise veri.VeriHatasi("ağ yok")
            return {k: FIYATLAR[k] for k in ("SPY", *kodlar) if k in FIYATLAR}
        monkeypatch.setattr(veri, "indir", indir)
        st.cache_data.clear()
        # Bileşenler Streamlit ortamına bir kez kaydolur; AppTest her seferinde yeni ortam kurduğu için yeniden yüklenir.
        sys.modules.pop("ui.tarayici", None)
        vars(ui).pop("tarayici", None)
        at = AppTest.from_file(str(KOK / "app.py"), default_timeout=20)
        if liste is not None:
            at.session_state["_takip_listesi"] = liste
        at.run()
        if sayfa != BUGUN:
            if kod:
                at.query_params["kod"] = kod
            at.switch_page(sayfa).run()
        return Sayfa(at)
    return _ac


class Sayfa:
    def __init__(self, at):
        self.at = at
        assert not at.exception, at.exception
        assert "Beklenmeyen bir hata" not in self.metin

    @property
    def metin(self) -> str:
        govde = " ".join(e.proto.body for e in self.at.get("html")) + " ".join(e.value for e in (*self.at.caption, *self.at.markdown))
        return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<style>.*?</style>", "", govde)))).replace(" ,", ",")


# ---------------------------------------------------------------------------
# Her sayfa
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("sayfa", SAYFALAR)
def test_uyari_her_sayfada_yasak_ifade_hicbirinde(ac, sayfa):
    for metin in ("", son_json(adaysiz=True)):
        s = ac(sayfa, metin=metin, kod="AAPL", liste=[takip.kayit("HAS", 100, 5, "2026-12-21")])
        assert "Yatırım tavsiyesi değildir." in s.metin and not YASAK.search(s.metin)


def test_kaynakta_yasak_ifade_yok():
    for y in (*KOK.glob("*.py"), *KOK.glob("ui/*.py"), *KOK.glob("sayfalar/*.py"), KOK / "README.md"):
        assert not YASAK.search(y.read_text(encoding="utf-8")), y.name


@pytest.mark.parametrize("an, uyari", [
    ("2026-12-24 18:00", False),
    ("2026-12-25 22:00", False),        # Noel tatili: yeni gün beklenmez
    ("2026-12-28 12:00", False),        # pazartesi seansı sürerken son gün hâlâ perşembe
    ("2026-12-28 20:29", False),        # gece işinin iki denemesi bitmeden uyarı yok
    ("2026-12-28 20:31", True),
    ("2026-12-29 10:00", True),
])
def test_bayat_veri_uyarisi(ac, an, uyari):
    for sayfa in (BUGUN, TAKIP):
        metin = ac(sayfa, an=an).metin
        assert ("Veri eski: son tarama 24 Aralık Perşembe kapanışı" in metin) == uyari
        assert ("28 Aralık Pazartesi kapanışının taraması henüz gelmedi" in metin) == uyari


@pytest.mark.parametrize("sayfa", SAYFALAR)
def test_sonuclara_ulasilamazsa_veri_uydurulmaz(ac, sayfa):
    metin = ac(sayfa, metin=None).metin
    assert "Tarama sonuçlarına şu an ulaşılamıyor" in metin and "Yatırım tavsiyesi değildir." in metin
    assert "Alım adayı yok" not in metin and "Bu normal" not in metin       # "aday yok" ile "veri yok" karışmasın


def test_ag_koparsa_son_basarili_veri_tarihiyle_kalir(ac, monkeypatch):
    s = ac()
    d = panel._depo()
    monkeypatch.setattr(d, "_getir", lambda _: (_ for _ in ()).throw(ConnectionError("ağ yok")))
    monkeypatch.setattr(d, "_sonraki", 0)
    s.at.run()
    assert "Güncel sonuçlara şu an ulaşılamıyor" in s.metin and "Son başarılı veri gösteriliyor: 24 Aralık Perşembe" in s.metin
    assert "1 alım adayı" in s.metin


# ---------------------------------------------------------------------------
# Bugün
# ---------------------------------------------------------------------------

def test_aday_karti_orani_ornek_sayisi_ve_zararla_verir(ac):
    metin = ac().metin
    a = tara.tara(FIYATLAR, veri.liste())["adaylar"].loc["AAPL"]
    g = tara.skor.gecmis_oran(a["skor"])
    assert "1 alım adayı" in metin and "28 Aralık Pazartesi açılışı, 17:30 TSİ" in metin
    kart = metin[metin.index("Apple Inc."):metin.index("Açık işlemler")]
    for beklenen in (f"{a['skor']:.1f}".replace(".", ","), f"{a['fiyat']:.2f}".replace(".", ","), f"−%{-a['dusus5']:.1f}".replace(".", ","),
                     f"%{g['sinav_arti']:.1f}".replace(".", ","), f"%{100 - g['sinav_arti']:.1f}".replace(".", ","),
                     f"{g['sinav_n']:,.0f}".replace(",", "."), f"+%{g['sinav_ort']:.2f}".replace(".", ","), "zararla kapandı"):
        assert beklenen in kart, beklenen


@pytest.mark.parametrize("bilanco, beklenen, yakin", [
    (None, "Bilanço tarihi: bilinmiyor", False),
    ({"tarih": SON, "tahmini": False}, "Bilanço 24 Aralık Perşembe: tarama günü", True),
    ({"tarih": pd.Timestamp("2027-01-04"), "tahmini": True}, "Bilanço 4 Ocak Pazartesi (tahmini): 5 işlem günü sonra", True),
    ({"tarih": pd.Timestamp("2027-01-05"), "tahmini": False}, "Bilanço: 5 Ocak Salı", False),
])
def test_bilanco_uyarisi(ac, bilanco, beklenen, yakin):
    metin = ac(metin=son_json(bilanco=bilanco)).metin
    assert beklenen in metin and ("Bilanço yakın" in metin) == yakin


def test_aday_yoksa_normal_oldugu_yazar(ac):
    metin = ac(metin=son_json(adaysiz=True)).metin
    assert "Alım adayı yok" in metin and "Bu normal" in metin and "yaklaşık üçte ikisinde" in metin


def test_cikis_gunu_gelen_tarih_ve_saatiyle_yazar(ac):
    metin = ac().metin
    assert "Çık: 28 Aralık Pazartesi açılışında, 17:30 TSİ (1 hisse) HAS Hasbro" in metin


def test_alis_ani_gecince_soylenir(ac):
    assert "Kurala göre alış: 28 Aralık" in ac(an="2026-12-28 09:29").metin
    assert "Kuralın alış anı geçti" in ac(an="2026-12-28 09:30").metin


# ---------------------------------------------------------------------------
# Hisse Detay
# ---------------------------------------------------------------------------

def test_seans_icindeki_skor_on_sinyaldir(ac):
    metin = ac(DETAY, kod="AAPL", an="2026-12-24 11:00").metin
    assert "Ön sinyal" in metin and "Alım adayı" not in metin and "kârla kapandı" not in metin
    metin = ac(DETAY, kod="AAPL", an="2026-12-24 16:15").metin
    assert "Ön sinyal" not in metin and "Alım adayı" in metin and "zararla kapandı" in metin


def test_seans_icinde_alinan_fiyat_kapanistan_sonra_da_on_sinyaldir(ac, monkeypatch):
    s = ac(DETAY, kod="AAPL", an="2026-12-24 16:10")
    monkeypatch.setattr(takvim, "simdi", lambda: ny("2026-12-24 16:16"))
    s.at.run()      # fiyat önbellekten gelir, 16:10'da alınmıştı
    assert "Ön sinyal" in s.metin and "Alım adayı" not in s.metin


def test_detay_ve_yedegi_taramayla_ayni_skoru_gosterir(ac):
    skor = f"{tara.tara(FIYATLAR, veri.liste())['tablo'].at['AAPL', 'skor']:.1f}".replace(".", ",")
    canli = ac(DETAY, kod="AAPL")
    assert f"{skor} skor / 100" in canli.metin and len(canli.at.get("plotly_chart")) == 1
    yedek = ac(DETAY, kod="AAPL", yahoo=False)
    assert "Yahoo Finance'ten fiyat alınamadı" in yedek.metin and "gece taramasından: 24 Aralık Perşembe" in yedek.metin
    assert f"{skor} skor / 100" in yedek.metin and not yedek.at.get("plotly_chart")


def test_yahoo_beklenirken_gece_ozeti_gorunur(ac, monkeypatch):
    s = ac(DETAY, kod="MSFT")
    monkeypatch.setattr(veri, "indir", lambda *a, **k: st.stop())      # sayfa tam fiyat beklerken durdurulur
    s.at.query_params["kod"] = "AAPL"
    s.at.run()
    assert "AAPL Apple Inc." in s.metin and "24 Aralık Perşembe kapanışı" in s.metin and "Alım adayı" in s.metin
    assert "Skorun altı bileşeni" not in s.metin and not s.at.get("plotly_chart")


def test_puanlar_skora_esit_suzgecler_kuralla_ayni(ac):
    for kod in ("AAPL", "MSFT", "HAS"):
        metin, t = ac(DETAY, kod=kod).metin, tara.tara(FIYATLAR, veri.liste())["tablo"].loc[kod]
        puanlar = [float(x.replace(",", ".")) for x in re.findall(r"(\d+,\d) / (?:20|16|12)\b", metin)]
        assert len(puanlar) == 6 and sum(puanlar) == pytest.approx(t["skor"], abs=0.4)
        assert ("✗ Geçmedi" not in metin) == t["suzgec"] and metin.count("✓ Geçti") + metin.count("✗ Geçmedi") == 4


def test_listede_olmayan_kod(ac):
    metin = ac(DETAY, kod="<b>XYZ").metin
    assert "S&P 500 listesinde yok" in metin and "Bir hisse seç" in metin


def test_arama_kutusu_ile_adres_birbirini_izler(ac):
    s = ac(DETAY, kod="HAS")
    at, kutu = s.at, lambda: s.at.selectbox(key="detay_kod")
    kutu().select("AAPL").run()                 # kullanıcı başka hisse aradı: adres seçime uyar
    assert at.query_params["kod"] == "AAPL" and "AAPL Apple" in s.metin
    at.query_params["kod"] = "MSFT"             # geri tuşu ya da bağlantı: seçim adrese uyar
    at.run()
    assert kutu().value == "MSFT" and "MSFT Microsoft" in s.metin
    kutu().set_value(None).run()                # kutu temizlendi: öneriler gelir, eski hisse geri dönmez
    assert "kod" not in at.query_params and "Bir hisse seç" in s.metin
    at.run()
    assert kutu().value is None


def test_aramada_adres_menuden_sonra_degisir(ac, monkeypatch):
    """Menüden önce gönderilen adresi Streamlit Cloud eskisiyle ezebiliyor: ekranda COST varken adres HAS kalıyordu."""
    s, sira = ac(DETAY, kod="HAS"), []
    menu, yaz = st.navigation, QueryParamsProxy.__setitem__
    monkeypatch.setattr(st, "navigation", lambda *a, **k: sira.append("menü") or menu(*a, **k))
    monkeypatch.setattr(QueryParamsProxy, "__setitem__", lambda p, ad, deger: sira.append("adres") or yaz(p, ad, deger))
    s.at.selectbox(key="detay_kod").select("AAPL").run()
    assert sira == ["menü", "adres"]


# ---------------------------------------------------------------------------
# Takip Listem, Canlı Karne, Nasıl Çalışır
# ---------------------------------------------------------------------------

def test_takip_listesi_durumlari(ac):
    has, aapl = (FIYATLAR[k]["Close"].iloc[-1] for k in ("HAS", "AAPL"))
    metin = ac(TAKIP, liste=[takip.kayit("HAS", has / 1.1, 10, "2026-12-24"), takip.kayit("AAPL", aapl * 2, None, "2026-12-24"),
                             takip.kayit("MSFT"), takip.kayit("ZZZ")]).metin
    assert "HAS Çık" in metin and "kurala göre çıkış 28 Ara açılışında" in metin and "+%10,0" in metin
    assert "AAPL Bekle" in metin and "−%50,0" in metin and "en geç 8 Oca kapanışında çıkış" in metin
    assert "MSFT Sinyal yok" in metin and "Son taramada bu hissenin verisi yok" in metin
    assert "1 hisse" in metin       # toplam yalnızca adedi ve fiyatı olan hisseden


def test_bos_takip_listesi(ac):
    assert "Listen boş" in ac(TAKIP, liste=[]).metin


def _islem(**k):
    return {"tarih": pd.Timestamp("2026-12-08"), "kod": "AAPL", "skor": 70.1, "fiyat": 100.0, "surum": 1, "durum": "kapandi",
            "alis_tarihi": pd.Timestamp("2026-12-09"), "alis": 100.0, "satis_tarihi": pd.Timestamp("2026-12-11"), "satis": 90.0,
            "neden": "ortalama", "net": -0.102, **k}


@pytest.mark.parametrize("n, az", [(karne.YETERLI_ISLEM - 1, True), (karne.YETERLI_ISLEM, False)])
def test_karne_orani_kiyasi_ve_ornek_uyarisi(ac, n, az):
    ozet = {"n": n, "bekleyen": 2, "sonucsuz": 0, "arti": 60.0, "ort": 0.5, "kiyas_arti": 55.0, "kiyas_ort": 0.2,
            "en_kotu": {"kod": "AAPL", "tarih": pd.Timestamp("2026-12-08"), "net": -0.102}}
    metin = ac(KARNE, metin=son_json(gunler=[(pd.Timestamp("2026-12-22"), 3), (SON, 0)], islemler=[_islem()], ozet=ozet)).metin
    assert (f"Örnek az: {n} işlem" in metin) == az
    for x in ("%60,0", "zararla %40,0", "%55,0", "%45,0", "+%0,50", "+%0,20", "−%10,2", "2 işlem günü kayıtlı, 1 gün kaçtı"):
        assert x in metin, x
    assert "23 Aralık 2026 Çarşamba kayıt yok" in metin and "24 Aralık 2026 Perşembe aday yok" in metin


def test_karne_sonuc_yokken_oran_gostermez(ac):
    metin = ac(KARNE, metin=son_json(ozet={"n": 0, "bekleyen": 1, "sonucsuz": 0})).metin
    assert "Henüz sonuç yok" in metin and "Kârla kapanan" not in metin


def test_maliyet_gecmis_ortalamayi_kaydirir(ac):
    s = ac(NASIL)
    assert "60-75 3.256 %66,8 %33,2 ▲ +%0,69" in s.metin
    assert "S&P 500 fonunu (SPY) alıp tutmayı geçmedi" in s.metin
    s.at.number_input[0].set_value(1.0).run()
    assert "60-75 3.256 %66,8 %33,2 ▼ −%0,11" in s.metin and "75-100 1.006 %69,1 %30,9 ▲ +%0,12" in s.metin
    assert "40-50, 50-60, 60-75 aralığında ortalama kazanç kalmıyor" in s.metin
