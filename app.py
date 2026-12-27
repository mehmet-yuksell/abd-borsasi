"""ABD Kısa Vade Alım Paneli: Streamlit giriş noktası.

Başlık, menü, uyarılar ve alt bilgi burada; içerik sayfalar/ altındadır. Panel tarama yapmaz, gece işinin
"veri" dalına yazdığı sonucu okur (depo.py).
"""

import logging
from datetime import timedelta

import streamlit as st

import takvim
from ui import panel, parca, stil, tarayici

DETAY = st.Page("sayfalar/hisse_detay.py", title="Hisse Detay", icon=":material/candlestick_chart:", url_path="hisse")
SAYFALAR = [
    st.Page("sayfalar/bugun.py", title="Bugün", icon=":material/today:", default=True),
    DETAY,
    st.Page("sayfalar/takip_listem.py", title="Takip Listem", icon=":material/star:", url_path="takip"),
    st.Page("sayfalar/canli_karne.py", title="Canlı Karne", icon=":material/fact_check:", url_path="karne"),
    st.Page("sayfalar/nasil_calisir.py", title="Nasıl Çalışır", icon=":material/help:", url_path="nasil"),
]

sayfa = st.navigation(SAYFALAR, position="hidden")
st.set_page_config(page_title=f"{sayfa.title} · {parca.AD}", page_icon=":material/trending_up:", layout="wide")
stil.ekle()

tiklanan = tarayici.tiklanan_hisse()
if tiklanan:
    st.switch_page(DETAY, query_params={"kod": tiklanan})

parca.ciz(parca.baslik())
with st.container(key="menu", horizontal=True):
    for s in SAYFALAR:
        with st.container(key="menu_acik" if s.title == sayfa.title else None):
            st.page_link(s)


def _durum() -> tuple:
    """Üstteki uyarıyı ve sayfadaki veriyi belirleyen her şey."""
    okuma = panel.oku()
    return okuma and okuma.veri["uretildi"], panel.uyari(okuma, takvim.simdi())


@st.fragment(run_every=timedelta(minutes=10))
def _tazele(cizilen: tuple) -> None:
    """Açık kalan sayfa eski günü göstermesin: veri ya da uyarı değiştiyse sayfa yeniden çizilir."""
    if _durum() != cizilen:
        st.rerun()


durum = _durum()
if durum[1]:
    parca.ciz(durum[1])
try:
    sayfa.run()
except Exception:
    logging.getLogger(__name__).exception("Sayfa çizilemedi: %s", sayfa.title)
    parca.ciz(parca.kutu("hata", "Bu sayfa şu an gösterilemiyor", "Beklenmeyen bir hata oldu. Sayfayı yenile; sürerse birkaç "
                                                                  "dakika sonra yeniden dene."))
parca.ciz(parca.altbilgi(panel.uretildi(panel.oku())))
_tazele(durum)
