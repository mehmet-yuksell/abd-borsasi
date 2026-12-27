"""Sayfaların ortak verisi: son tarama ve sayfanın üstündeki uyarılar."""

import pandas as pd
import streamlit as st

import depo
import takvim
import veri
from ui.bicim import gun, gun_kisa
from ui.parca import kutu


@st.cache_resource(show_spinner=False)
def _depo() -> depo.Depo:
    return depo.Depo.ortamdan()


def oku() -> depo.Okuma | None:
    """Gece işinin son sonucu; hiç okunamadıysa None (üstteki uyarı zaten bunu söyler)."""
    try:
        return _depo().oku()
    except veri.VeriHatasi:
        return None


def uyari(okuma: depo.Okuma | None, an: pd.Timestamp) -> str:
    """Sayfanın üstündeki uyarı kutusu; her şey güncelse ""."""
    if okuma is None:
        return kutu("hata", "Tarama sonuçlarına şu an ulaşılamıyor", "Birkaç dakika sonra sayfayı yenile. Aday listesi, takip "
                    "listesi ve karne bu veri olmadan gösterilemez.")
    son, beklenen = okuma.veri["tarih"], takvim.beklenen_veri(an)
    ulasilamadi = "Sonuçların tutulduğu adrese ulaşılamadı. " if okuma.hata else ""
    if son < beklenen:
        return kutu("uyari", f"Veri eski: son tarama {gun(son)} kapanışı", f"{gun(beklenen)} kapanışının taraması henüz gelmedi. "
                    f"{ulasilamadi}Aday listesi, çık/bekle durumları ve karne güncel değil.")
    if okuma.hata:
        return kutu("uyari", "Güncel sonuçlara şu an ulaşılamıyor", f"Son başarılı veri gösteriliyor: {gun(son)} kapanışı.")
    return ""


def uretildi(okuma: depo.Okuma | None) -> str | None:
    """Taramanın bittiği an: "25 Ara 00:52 TSİ"."""
    if okuma is None:
        return None
    t = okuma.veri["uretildi"].tz_convert(takvim.TR)
    return f"{gun_kisa(t)} {t:%H:%M} TSİ"
