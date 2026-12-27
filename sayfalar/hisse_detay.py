"""Hisse Detay: arama, skorun dökümü, süzgeçler, mum grafiği ve kuralın geçmiş alış/çıkışları.

Sayfa Yahoo'ya yalnızca seçilen hisse (ve SPY) için gider. Alamazsa gece taramasının puanlarını gösterir.
Adres ?kod=HAS biçimindedir, paylaşılabilir.
"""

import pandas as pd
import streamlit as st

import karne
import skor
import takip
import takvim
import veri
from tara import YAKLASMA_ESIGI, gosterilen, kesin_mi, yaklasanlar
from ui import panel, tarayici
from ui.bicim import BOS, SEKTORLER, acilis_saati, dolar, gun, gun_kisa, sayi, tarih, yuzde
from ui.parca import bolum, ciz, cubuk, degisim, gecmis_ozeti, kac, kutu, liste, rozet, satir, tablo

DONEMLER = {"3 ay": 63, "6 ay": 126, "1 yıl": 252, "2 yıl": 504}     # işlem günü
TAZELE = 900        # saniye; seans içi fiyat bu kadar eski olabilir

# bileşen -> ad, ham değerin biçimi
KALEMLER = {
    "rsi2": ("2 günlük RSI (kısa vadeli satış baskısı)", lambda x: sayi(x, 0)),
    "dusus_atr": ("5 günlük düşüş, hissenin olağan günlük hareketine oranla", lambda x: f"{sayi(x, 1)} kat"),
    "piyasa5": ("Piyasa düşüşü: SPY'nin 5 günlük değişimi", lambda x: yuzde(x * 100)),
    "bant": ("Bollinger konumu (−1 = alt bant)", lambda x: sayi(x, 1)),
    "kapanis_yeri": ("Kapanışın gün içindeki yeri (%0 = günün dibi)", lambda x: yuzde(x * 100, 0, False)),
    "dusus5": ("5 günlük düşüş", lambda x: yuzde(x * 100)),
}


@st.cache_data(ttl=TAZELE, max_entries=60, show_spinner=False)
def _fiyatlar(kod: str) -> tuple[pd.DataFrame, pd.Series, pd.Timestamp]:
    """(hissenin OHLC tablosu, SPY kapanışı, fiyatların istendiği an); alınamazsa VeriHatasi (önbelleğe girmez).

    An da saklanır: seans içinde alınan fiyat, kapanıştan sonra önbellekten gösterilirse yine ön sinyaldir.
    """
    an = takvim.simdi()
    f = veri.indir([kod], "5y", tur=2, bekleme=1)
    if kod not in f:
        raise veri.VeriHatasi(f"{kod} için Yahoo Finance'ten fiyat alınamadı.")
    return f[kod][veri.OHLC], f[veri.PIYASA]["Close"], an


def _sec(bilgi: pd.DataFrame) -> str | None:
    """Arama kutusu; seçim adresteki ?kod= ile eşlenir ve sayfalar arasında hatırlanır."""
    onceki = st.session_state.get("son_hisse")
    secildi = st.session_state.get("detay_kod", onceki) != onceki
    if not secildi:     # kutuya dokunulmadıysa adres belirler: bağlantı, geri tuşu, paylaşılan adres
        istenen = st.query_params.get("kod", onceki or "").strip().upper()
        if istenen in bilgi.index:
            st.session_state["detay_kod"] = istenen
        elif istenen:
            ciz(kutu("uyari", f"{istenen[:12]} S&P 500 listesinde yok", "Panel yalnızca S&P 500 hisselerini izler."))
    kod = st.selectbox("Hisse ara", bilgi.index, index=None, key="detay_kod",
                       format_func=lambda k: f"{k} · {bilgi.at[k, 'ad']}", placeholder="Kod ya da şirket adı yaz")
    st.session_state["son_hisse"] = kod
    # Adres on_change içinde değiştirilmez: menüden (st.navigation) önce giderse Streamlit Cloud eski adresi geri yazabiliyor
    if kod and st.query_params.get("kod") != kod:
        st.query_params["kod"] = kod
    elif kod is None and secildi:
        st.query_params.clear()
    return kod


def _oneriler(v: dict | None) -> None:
    """Hisse seçilmeden önce: günün adayları, açık işlemler ve yaklaşanlar."""
    ciz(kutu("bilgi", "Bir hisse seç", "Skorun dökümünü, süzgeçleri ve kuralın bu hissedeki geçmiş alış/çıkışlarını görürsün."))
    if v is None:
        return
    t = v["tablo"]
    gruplar = (("Alım adayı", v["adaylar"].index), ("Açık işlem", [a["kod"] for a in v["acik"]]), ("Yaklaşan", yaklasanlar(t).index))
    satirlar = {k: satir(k, t.at[k, "ad"], "", sayi(t.at[k, "skor"], 1), "skor", rozet(ad))
                for ad, kodlar in reversed(gruplar) for k in kodlar[:5] if k in t.index}
    if satirlar:
        ciz(bolum("Son taramadan"), liste(list(reversed(satirlar.values()))))


# ---------------------------------------------------------------------------
# Özet, puanlar, süzgeçler
# ---------------------------------------------------------------------------

def _geceden(a: pd.Series) -> pd.Series:
    """Tarama tablosundaki satır, skor.hesapla'nın adları ve birimleriyle; tabloda olmayan ham değerler eksik kalır."""
    s = a.rename({"fiyat": "Close"})
    for ad in ("dusus5", "trend", "bosluk"):
        s[ad] = a[ad] / 100
    return s


def _hukum(s: pd.Series, kesin: bool, son: pd.Timestamp) -> str:
    """Skorun yanındaki rozet ve tek cümlelik açıklama."""
    alis = takvim.sonraki(son)
    if not kesin:
        return (f'{rozet("Ön sinyal", "uyari")}<p>ABD seansı sürüyor ya da kapanış henüz kesinleşmedi; skor değişebilir. Ön sinyal '
                "karneye yazılmaz, alım adayı sayılmaz.</p>")
    if s["alim"]:
        return (f'{rozet("Alım adayı", "vurgu")}<p>Kurala göre alış: <b>{gun(alis)}</b> açılışı, {acilis_saati(alis)}.</p>')
    if not s["suzgec"]:
        return f'{rozet("Aday değil")}<p>Süzgeçlerden en az birini geçmedi; skoru ne olursa olsun aday olmaz.</p>'
    eksik = sayi(skor.ALIM_ESIGI - s["skor"], 1)
    if s["skor"] >= YAKLASMA_ESIGI:
        return f'{rozet("Yaklaşan")}<p>Süzgeçleri geçti; adaylık eşiği {skor.ALIM_ESIGI}, {eksik} puan eksik.</p>'
    return f'{rozet("Aday değil")}<p>Süzgeçleri geçti ama skor düşük; adaylık eşiği {skor.ALIM_ESIGI}.</p>'


def _ozet(kod: str, ad: str, sektor: str, s: pd.Series, degisti: float, kesin: bool, son: pd.Timestamp) -> str:
    zaman = f"{gun(son)} kapanışı" if kesin else f"{gun(son)}, kapanış kesin değil"
    return (
        f'<div class="ui-kart ui-ozet"><div class="ui-detay-ust"><div><h2>{kac(kod)}</h2><div class="ui-ad">{kac(ad)}</div>'
        f'<small>{kac(SEKTORLER.get(sektor, sektor))}</small></div><div class="ui-detay-fiyat-kutu">'
        f'<div class="ui-detay-fiyat">{dolar(s["Close"])}</div><div>{degisim(degisti, 2)}</div><small>{zaman}</small></div></div>'
        f'<div class="ui-aday-ust"><div class="ui-hukum">{_hukum(s, kesin, son)}</div>'
        f'<div class="ui-skor"><b>{sayi(s["skor"], 1)}</b><small>skor / 100</small></div></div>{cubuk(s["skor"], 100)}'
        + (gecmis_ozeti(s["skor"]) if s["suzgec"] and kesin else "") + "</div>")


def _puanlar(s: pd.Series) -> str:
    kalemler = []
    for ad, (etiket, bicim) in KALEMLER.items():
        agirlik, sifir, tam = skor.BILESENLER[ad]
        deger = f"Değer {bicim(s[ad])} · " if ad in s and pd.notna(s[ad]) else ""
        kalemler.append(f'<div class="ui-kalem"><span>{etiket}</span><b>{sayi(s[f"p_{ad}"], 1)} / {agirlik}</b>'
                        f'{cubuk(s[f"p_{ad}"], agirlik)}<small>{deger}sıfır puan {bicim(sifir)}, tam puan {bicim(tam)}</small></div>')
    return f'<div class="ui-kart"><h3>Skorun altı bileşeni</h3><div class="ui-kalemler">{"".join(kalemler)}</div></div>'


def _suzgecler(s: pd.Series, yeterli: bool) -> str:
    satirlar = [
        ("Yükseliş trendi", s["trend"] > skor.MIN_TREND, yuzde(s["trend"] * 100),
         f"Kapanış, 200 günlük ortalamanın en az {yuzde(skor.MIN_TREND * 100, 0, False)} üstünde olmalı"),
        ("Açılış şoku yok", s["bosluk"] > skor.MIN_BOSLUK, yuzde(s["bosluk"] * 100),
         f"Açılış boşluğu {yuzde(skor.MIN_BOSLUK * 100, 0)} ya da daha kötü olmamalı (bilanço, haber)"),
        ("Olağan dışı düşüş yok", s["sok"] > skor.MIN_SOK, f"{sayi(s['sok'], 1)} kat",
         f"Günlük düşüş, son 60 günün oynaklığının {sayi(-skor.MIN_SOK, 1)} katından küçük olmalı"),
        ("Yeterli geçmiş", yeterli, "var" if yeterli else "yok", f"Hesap için en az {skor.MIN_BAR} işlem günü gerekir"),
    ]
    return ('<div class="ui-kart"><h3>Süzgeçler (hepsi geçmeli)</h3><div class="ui-kalemler">' + "".join(
        f'<div class="ui-suzgec"><span class="ui-suzgec-isaret {"arti" if gecti else "eksi"}">{"✓ Geçti" if gecti else "✗ Geçmedi"}</span>'
        f"<span>{ad}</span><b>{deger}</b><small>{aciklama}</small></div>" for ad, gecti, deger, aciklama in satirlar) + "</div></div>")


# ---------------------------------------------------------------------------
# Grafik ve geçmiş işlemler
# ---------------------------------------------------------------------------

def _islem_satiri(i: dict) -> list[str]:
    if i["durum"] == "alis_bekliyor":
        return [f"{gun_kisa(i['sinyal'])} sinyali", "alış ilk açılışta", BOS, BOS]
    alis = f"{tarih(i['alis_tarihi'])}<br><small>{dolar(i['alis'])}</small>"
    if i["durum"] != "kapandi":
        return [alis, "açık", degisim(i["getiri"] * 100), f"{i['gun']}. gün"]
    return [alis, f"{tarih(i['satis_tarihi'])}<br><small>{dolar(i['satis'])}</small>", degisim(i["net"] * 100), f"{i['gun']} gün"]


def _grafik(kod: str, df: pd.DataFrame, s: pd.DataFrame) -> None:
    from ui import grafik       # plotly ağırdır, yalnızca grafik çizilecekse yüklenir

    ciz(bolum("Grafik"))
    donem = st.segmented_control("Dönem", DONEMLER, default="6 ay", required=True, key="detay_donem", label_visibility="collapsed")
    islemler = karne.ardisik_islemler(s, df["Open"])
    gorunen = df.iloc[-DONEMLER[donem]:]
    sma200 = df["Close"].rolling(200).mean()
    ciz(grafik.LEJANT)
    st.plotly_chart(
        grafik.mum(gorunen, s["sma5"].loc[gorunen.index], sma200.loc[gorunen.index], islemler), theme=None, config=grafik.AYAR,
        key="detay_grafik", alt=f"{kod} günlük mum grafiği, son {donem}: kapanış {dolar(df['Close'].iloc[-1])}, 5 günlük ortalama "
        f"{dolar(s['sma5'].iloc[-1])}, 200 günlük ortalama {dolar(sma200.iloc[-1])}. Alış ve çıkışlar aşağıdaki listede.")
    donemdeki = [i for i in reversed(islemler) if i.get("satis_tarihi", df.index[-1]) >= gorunen.index[0]]
    with st.expander(f"Kuralın bu dönemdeki işlemleri ({len(donemdeki)})"):
        if not donemdeki:
            st.caption("Bu dönemde hisse hiç aday olmamış.")
            return
        ciz(tablo(["Alış", "Çıkış", "Net", "Süre"], [_islem_satiri(i) for i in donemdeki], f"{kod} için kuralın geçmiş işlemleri"))
        st.caption(f"Net, {yuzde(skor.MALIYET * 100, 1, False)} maliyet düşülmüş sonuçtur (açık işlemde düşülmemiştir). Tek hissenin "
                   "birkaç işlemi oran çıkarmaya yetmez; genel sonuçlar Nasıl Çalışır sayfasında.")


def _takip_dugmesi(kod: str) -> None:
    listem = tarayici.takip_listesi()
    if listem is None:
        return
    if any(k["kod"] == kod for k in listem):
        st.button("Takip listemde", icon=":material/star:", disabled=True)
    elif st.button("Takip listeme ekle", icon=":material/star:"):
        tarayici.takip_kaydet(takip.ekle(listem, takip.kayit(kod)))
        st.rerun()


def sayfa() -> None:
    bilgi, okuma = veri.liste(), panel.oku()
    v = okuma.veri if okuma else None
    kod = _sec(bilgi)
    if kod is None:
        _oneriler(v)
        return
    ad, sektor = bilgi.at[kod, "ad"], bilgi.at[kod, "sektor"]
    gece = _geceden(v["tablo"].loc[kod]) if v is not None and kod in v["tablo"].index else None
    ozet = st.empty()
    if gece is not None:        # Yahoo yanıtlayana kadar gece taramasının özeti görünür
        with ozet:
            ciz(_ozet(kod, ad, sektor, gece, gece["degisim"], True, v["tarih"]))
    try:
        with st.spinner("Güncel fiyat ve grafik alınıyor..."):
            df, spy, an = _fiyatlar(kod)
    except veri.VeriHatasi:
        ozet.empty()
        _yedek(kod, ad, sektor, gece, v)
        return
    s = skor.hesapla(df, spy)
    s["skor"] = gosterilen(s["skor"])
    son, kesin = df.index[-1], kesin_mi(df.index[-1], an)
    with ozet.container():
        if son < takvim.son_kapanan(takvim.simdi()):
            ciz(kutu("uyari", f"Fiyat eski: {gun(son)}", "Yahoo Finance bu hissenin daha yeni gününü vermedi."))
        ciz(_ozet(kod, ad, sektor, s.iloc[-1], (df["Close"].iloc[-1] / df["Close"].iloc[-2] - 1) * 100, kesin, son))
    dugme = st.container()
    _grafik(kod, df, s)
    ciz(f'<div class="ui-ikili">{_puanlar(s.iloc[-1])}{_suzgecler(s.iloc[-1], len(df) > skor.MIN_BAR)}</div>')
    with dugme:     # en son çizilir: liste tarayıcıdan gelince sayfa yenilenir, grafik o ana kadar hazır olsun
        _takip_dugmesi(kod)


def _yedek(kod: str, ad: str, sektor: str, gece: pd.Series | None, v: dict | None) -> None:
    """Yahoo'ya ulaşılamadığında gece taramasının puanları (gece: _geceden satırı; tabloda yoksa None)."""
    ciz(kutu("hata", "Yahoo Finance'ten fiyat alınamadı", "Grafik şu an gösterilemiyor. " + (
        "Bu hisse için gece taramasında da veri yok." if gece is None else
        f"Aşağıdaki puanlar gece taramasından: {gun(v['tarih'])} kapanışı.")))
    st.button("Yeniden dene", icon=":material/refresh:")
    if gece is not None:
        ciz(_ozet(kod, ad, sektor, gece, gece["degisim"], True, v["tarih"]),
            f'<div class="ui-ikili">{_puanlar(gece)}{_suzgecler(gece, True)}</div>')


sayfa()
