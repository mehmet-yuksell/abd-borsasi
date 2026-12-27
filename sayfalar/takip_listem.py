"""Takip Listem: tarayıcıda saklanan liste, kâr/zarar ve kurala göre "bekle / çık" durumu.

Fiyat ve çıkış koşulu gece taramasından gelir; sayfa Yahoo'ya gitmez.
"""

from datetime import date

import pandas as pd
import streamlit as st

import skor
import takip
import takvim
import veri
from tara import YAKLASMA_ESIGI
from ui import panel, tarayici
from ui.bicim import dolar, gun, gun_kisa, sayi
from ui.parca import bolum, ciz, degisim, kutu, liste, olcumler, rozet, satir


def _kaydet(yeni: list[dict]) -> None:
    tarayici.takip_kaydet(yeni)
    st.rerun()


@st.dialog("Takip listem")
def _duzenle(liste_: list[dict], k: dict | None) -> None:
    """Listedeki kaydı düzenler; k=None ise yeni hisse ekler."""
    bilgi = veri.liste()
    # Alanların anahtarı seçilen hisseye bağlı olmamalı: hisse seçilince alanlar yenilenir ve yazılan kaybolurdu
    alan = k["kod"] if k else "yeni"
    if k:
        kod = k["kod"]
        st.markdown(f"**{kod}** · {bilgi.at[kod, 'ad'] if kod in bilgi.index else 'S&P 500 listesinde yok'}")
    else:
        listede = {x["kod"] for x in liste_}
        kod = st.selectbox("Hisse", [x for x in bilgi.index if x not in listede], index=None, key="takip_kod",
                           format_func=lambda x: f"{x} · {bilgi.at[x, 'ad']}", placeholder="Kod ya da şirket adı yaz")
        k = {"alis": None, "adet": None, "tarih": None}
    st.caption("Aşağıdakiler isteğe bağlı. Alış fiyatı kâr/zarar, alış tarihi 10 günlük süre için gerekir.")
    alis = st.number_input("Alış fiyatı ($)", min_value=0.0, value=k["alis"], step=1.0, format="%.2f", placeholder="Örnek: 106,33",
                           key=f"takip_alis_{alan}")
    adet = st.number_input("Adet", min_value=0.0, value=k["adet"], step=1.0, format="%g", placeholder="Örnek: 10", key=f"takip_adet_{alan}")
    tarih = st.date_input("Alış tarihi", value=k["tarih"], max_value=date.today(), format="DD.MM.YYYY", key=f"takip_tarih_{alan}")
    with st.container(horizontal=True):
        if st.button("Kaydet", type="primary", icon=":material/check:", disabled=kod is None):
            _kaydet(takip.ekle(liste_, takip.kayit(kod, alis, adet, tarih)))
        if alan != "yeni" and st.button("Listeden çıkar", icon=":material/delete:"):
            _kaydet(takip.cikar(liste_, kod))


# ---------------------------------------------------------------------------
# Satırlar
# ---------------------------------------------------------------------------

def _aciklama(k: dict, d: dict, son: pd.Timestamp) -> tuple[str, str]:
    """(rozet, açıklama) — yalnızca elimde olan hisse için."""
    sonraki = gun_kisa(takvim.sonraki(son))
    if d["durum"] == "bekle":
        if d["gun"] is None:
            return rozet("Bekle"), "Kapanış 5 günlük ortalamanın üstüne çıkmadı. Alış tarihi girersen 10 günlük süre de sayılır."
        if d["gun"] == 0:
            return rozet("Bekle"), "Alış gününün kapanışı henüz taranmadı."
        son_gun = takvim.ileri(takvim.onceki(pd.Timestamp(k["tarih"])), skor.EN_FAZLA_GUN)
        return rozet("Bekle"), f"{d['gun']}. gün. Ortalamanın üstünde kapanmazsa en geç {gun_kisa(son_gun)} kapanışında çıkış."
    if d["neden"] == "sure":
        return rozet("Çık", "uyari"), f"10 günlük süre {gun_kisa(d['kosul'])} kapanışında doldu."
    if d["kosul"] == son:
        return rozet("Çık", "uyari"), f"Son kapanış 5 günlük ortalamanın üstünde; kurala göre çıkış {sonraki} açılışında."
    return rozet("Çık", "uyari"), (f"Çıkış koşulu {gun_kisa(d['kosul'])} kapanışında oluştu; kural "
                                   f"{gun_kisa(takvim.sonraki(d['kosul']))} açılışında satardı.")


def _satir(k: dict, a: pd.Series | None, ad: str, son: pd.Timestamp) -> str:
    d = takip.durum(k, a, son)
    if d["durum"] == "veri_yok":
        return satir(k["kod"], ad, "Son taramada bu hissenin verisi yok.", "veri yok")
    son_gun = f"son gün {degisim(a['degisim'])}"
    if d["durum"] == "izle":
        etiket = (rozet("Alım adayı", "vurgu") if a["alim"] else
                  rozet("Yaklaşan") if a["suzgec"] and a["skor"] >= YAKLASMA_ESIGI else rozet("Sinyal yok"))
        return satir(k["kod"], ad, f"Skor {sayi(a['skor'], 1)}", dolar(a["fiyat"]), son_gun, etiket)
    etiket, alt = _aciklama(k, d, son)
    if k["alis"]:
        alt = f"Alış {dolar(k['alis'])}" + (f" × {k['adet']:g}".replace(".", ",") if k["adet"] else "") + f" · {alt}"
    if d["kz"] is None:
        return satir(k["kod"], ad, alt, dolar(a["fiyat"]), son_gun, etiket)
    tutar = f"{dolar(d['kz_dolar'], isaretli=True)} · " if d["kz_dolar"] is not None else ""
    return satir(k["kod"], ad, alt, degisim(d["kz"]), tutar + dolar(a["fiyat"]), etiket)


def _toplam(liste_: list[dict], tablo: pd.DataFrame) -> None:
    """Adedi ve fiyatı girilmiş hisselerin toplam kâr/zararı."""
    var = [(k["alis"] * k["adet"], tablo.at[k["kod"], "fiyat"] * k["adet"]) for k in liste_
           if k["alis"] and k["adet"] and k["kod"] in tablo.index]
    if not var:
        return
    maliyet, deger = (sum(x) for x in zip(*var))
    ciz(olcumler(("Toplam değer", dolar(deger), f"{len(var)} hisse"), ("Toplam maliyet", dolar(maliyet), ""),
                 ("Kâr / zarar", degisim((deger / maliyet - 1) * 100), "al-sat maliyeti hariç"),
                 ("Kâr / zarar tutarı", dolar(deger - maliyet, isaretli=True), "")))


def sayfa() -> None:
    okuma, liste_ = panel.oku(), tarayici.takip_listesi()
    ciz(bolum("Takip Listem", "Listen yalnızca bu tarayıcıda durur; başka cihazda görünmez, tarayıcı verisi silinirse silinir."))
    if liste_ is None:
        ciz(kutu("bilgi", "Listen tarayıcıdan okunuyor..."))
        return
    if len(liste_) >= takip.EN_FAZLA:
        ciz(kutu("bilgi", f"Liste dolu ({takip.EN_FAZLA} hisse)", "Yeni hisse eklemek için birini çıkar."))
    elif st.button("Hisse ekle", type="primary", icon=":material/add:"):
        _duzenle(liste_, None)
    if not liste_:
        ciz(kutu("bos", "Listen boş", "İzlemek istediğin hisseyi ekle. Elinde olanlar için alış fiyatını da yazarsan kâr/zararını ve "
                                      "kurala göre çıkış zamanını görürsün."))
        return
    if okuma is None:
        ciz(liste([satir(k["kod"], "", "Tarama verisi okunamadı.", "veri yok") for k in liste_]))
        return
    tablo, son, adlar = okuma.veri["tablo"], okuma.veri["tarih"], veri.liste()["ad"]
    _toplam(liste_, tablo)
    ciz(f"<small>{gun(son)} kapanışına göre. Çık/bekle yalnızca bu panelin kuralına bakar; hisseyi başka nedenle tutuyorsan geçerli "
        "değildir.</small>")
    for k in liste_:
        with st.container(key=f"takip_{k['kod']}", horizontal=True, vertical_alignment="center", gap="small", wrap=False):
            a = tablo.loc[k["kod"]] if k["kod"] in tablo.index else None
            ciz(liste([_satir(k, a, adlar.get(k["kod"], ""), son)]))
            if st.button("Düzenle", key=f"duzenle_{k['kod']}", icon=":material/edit:"):
                _duzenle(liste_, k)


sayfa()
