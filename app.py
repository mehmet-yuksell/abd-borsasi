"""ABD Kısa Vade Alım Paneli — Streamlit giriş noktası."""

import pandas as pd
import streamlit as st

import skor
import veri
from tara import kesin_mi, tara

st.set_page_config(page_title="ABD Kısa Vade Alım Paneli", page_icon=":material/trending_up:", layout="wide")


@st.cache_data(ttl=1800, show_spinner="S&P 500 verisi indiriliyor (1-2 dakika)...")
def sonuc() -> dict:
    bilgi = veri.liste()
    return tara(veri.indir(list(bilgi.index)), bilgi)


st.title("ABD Kısa Vade Alım Paneli")
st.caption("S&P 500 · yükseliş trendindeki hissede sert geri çekilme · yatırım tavsiyesi değildir")
try:
    r = sonuc()
except veri.VeriHatasi as h:
    st.error(str(h))
    st.stop()

k1, k2, k3, k4 = st.columns(4)
k1.metric("Son veri", f"{r['tarih']:%d.%m.%Y}")
k2.metric("SPY, 5 gün", f"%{r['piyasa5'] * 100:+.1f}")
k3.metric("Alım adayı", len(r["adaylar"]))
k4.metric("Çıkış bekleyen", sum(a["sat"] for a in r["acik"]))
if not kesin_mi(r["tarih"]):
    st.warning("ABD seansı sürüyor: skorlar kapanışa kadar değişir (ön sinyal).")

SUTUN = {
    "ad": "Şirket", "sektor": "Sektör", "fiyat": st.column_config.NumberColumn("Fiyat ($)", format="%.2f"),
    "skor": st.column_config.ProgressColumn("Skor", min_value=0, max_value=100, format="%d"),
    "gecmis_arti": st.column_config.NumberColumn("Geçmişte kârla kapanan", format="%%%.0f"),
    "gecmis_ort": st.column_config.NumberColumn("Geçmiş ort. net", format="%%%.2f"),
    "dusus5": st.column_config.NumberColumn("5 gün", format="%%%.1f"),
    "rsi2": st.column_config.NumberColumn("RSI(2)", format="%.0f"),
    "trend": st.column_config.NumberColumn("200 gün ort. farkı", format="%%%.0f"),
}
KOLON = list(SUTUN)

st.subheader("Alım adayları")
st.caption(f"Skor {skor.ALIM_ESIGI}+ ({skor.GUCLU_ESIK}+ güçlü). Alış ertesi açılışta; kapanış 5 günlük ortalamanın "
           f"üstüne çıkınca ertesi açılışta, en geç {skor.EN_FAZLA_GUN}. işlem gününde satış.")
if r["adaylar"].empty:
    st.info("Bugün aday yok. Günlerin yaklaşık üçte ikisinde aday çıkmaz.")
else:
    st.dataframe(r["adaylar"][KOLON], column_config=SUTUN, width="stretch")

st.subheader("Açık işlemler")
if r["acik"]:
    a = pd.DataFrame(r["acik"]).set_index("kod")
    a["durum"] = a["sat"].map({True: "SAT: yarın açılışta", False: "Bekle"})
    a["getiri"] *= 100
    st.dataframe(a[["ad", "sinyal", "alis", "fiyat", "gun", "getiri", "durum"]], width="stretch", column_config={
        "ad": "Şirket", "sinyal": st.column_config.DateColumn("Sinyal", format="DD.MM.YYYY"),
        "alis": st.column_config.NumberColumn("Alış ($)", format="%.2f"),
        "fiyat": st.column_config.NumberColumn("Şimdi ($)", format="%.2f"), "gun": "Gün",
        "getiri": st.column_config.NumberColumn("Getiri", format="%%%.1f"), "durum": "Durum"})
else:
    st.info("Kurala göre açık işlem yok.")

st.subheader("Bu skor geçmişte ne yaptı?")
g = skor.GECMIS.copy()
g.insert(0, "Skor", [f"{a}-{min(u, 100)}" for a, u in zip(g["alt"], g["ust"])])
st.dataframe(g.drop(columns=["alt", "ust"]).set_index("Skor"), width="stretch", column_config={
    "secim_n": "2005-20 işlem", "secim_arti": "2005-20 kârlı %", "secim_ort": "2005-20 ort. net %",
    "sinav_n": "2021-26 işlem", "sinav_arti": "2021-26 kârlı %", "sinav_ort": "2021-26 ort. net %"})
st.caption(f"Kural 2005-2020'de seçildi, 2021-2026 hiç bakılmadan sınandı. Aynı çıkış kuralıyla rastgele alımın kârlı oranı "
           f"%{skor.TUM_HISSELER_ARTI:.0f}. Maliyet gidiş-dönüş %0,2 sayıldı. Her üç işlemden biri zararla kapanır.")

with st.expander("Tüm hisseler"):
    st.dataframe(r["tablo"][KOLON], column_config=SUTUN, width="stretch")
