"""ui/stil.css'i ve ui/tema.py'deki renk değişkenlerini sayfaya ekler."""

from pathlib import Path

import streamlit as st

from ui import tema

_CSS = Path(__file__).parent / "stil.css"
_DEGISKENLER = {
    "yazi": tema.YAZI, "zemin": tema.ZEMIN, "kart": tema.KART, "kart-2": tema.KART_2, "cizgi": tema.CIZGI,
    "cizgi-guclu": tema.CIZGI_GUCLU, "metin": tema.METIN, "metin-2": tema.METIN_2, "metin-3": tema.METIN_3,
    "arti": tema.ARTI, "eksi": tema.EKSI, "eksi-metin": tema.EKSI_METIN, "uyari": tema.UYARI,
    "vurgu": tema.VURGU, "vurgu-metin": tema.VURGU_METIN,
}


def ekle() -> None:
    # Dosya her seferinde okunur: modül önbelleği eski stili tutmasın (birkaç KB)
    degiskenler = "".join(f"--{ad}:{deger};" for ad, deger in _DEGISKENLER.items())
    st.html(f"<style>:root{{{degiskenler}}}{_CSS.read_text(encoding='utf-8')}</style>")
