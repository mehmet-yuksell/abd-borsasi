"""Tarayıcı köprüsü: hisse bağlantılarına tıklama, arama listesi ve takip listesinin localStorage'da saklanması.

Liste kişiseldir; sunucuda hesap ya da veritabanı yoktur ve Streamlit Cloud'un diski kalıcı değildir. Bu yüzden
liste tarayıcıda durur. Streamlit'in yerleşik st.components.v2 bileşenleri kullanılır, ek paket gerekmez.
Push'tan sonra canlı süreç bu dosyanın eski hâlini bellekte tutabilir (CLAUDE.md, Bilinen konular).
"""

import streamlit as st

import takip

ANAHTAR = "abd_paneli_takip_listesi"
_LISTE, _YAZILACAK = "_takip_listesi", "_takip_yazilacak"

_TIKLAMA_JS = """
export default function(component) {
    const { setTriggerValue } = component;
    document.documentElement.lang = "tr";
    const tikla = (olay) => {
        const bag = olay.target.closest && olay.target.closest("a[data-kod]");
        if (!bag || olay.button !== 0 || olay.metaKey || olay.ctrlKey || olay.shiftKey || olay.altKey) return;
        olay.preventDefault();      // tam sayfa yenileme yerine uygulama içi geçiş
        setTriggerValue("kod", bag.dataset.kod);
    };
    // Kutuda bir hisse seçiliyken yazmaya başlayınca Streamlit 1.65 listeyi sonunda bırakıyor; en iyi eşleşme en üsttedir
    const yazildi = (olay) => {
        const kutu = olay.target;
        if (!kutu.matches || !kutu.matches("input[role=combobox]")) return;
        requestAnimationFrame(() => requestAnimationFrame(() => {       // süzülen liste çizildikten sonra
            const liste = document.getElementById(kutu.getAttribute("aria-controls"));
            if (liste) liste.scrollTop = 0;
        }));
    };
    document.addEventListener("click", tikla);
    document.addEventListener("input", yazildi);
    return () => {
        document.removeEventListener("click", tikla);
        document.removeEventListener("input", yazildi);
    };
}
"""

_LISTE_JS = f"""
export default function(component) {{
    const {{ data, setStateValue }} = component;
    if (typeof data.yaz === "string") {{
        try {{ window.localStorage.setItem("{ANAHTAR}", data.yaz); }} catch (e) {{}}
    }}
    if (!data.yuklendi) {{
        let kayit = "";
        try {{ kayit = window.localStorage.getItem("{ANAHTAR}") || ""; }} catch (e) {{}}
        setStateValue("kayit", kayit);
    }}
}}
"""

_tiklama = st.components.v2.component("hisse_tiklama", js=_TIKLAMA_JS)
_liste = st.components.v2.component("takip_deposu", js=_LISTE_JS)


def tiklanan_hisse() -> str | None:
    """Bu çalıştırmada tıklanan hisse bağlantısının kodu. Her sayfada bir kez çağrılır."""
    with st.container(key="kopru_tiklama"):
        return _tiklama(key="hisse_tiklama", on_kod_change=lambda: None).kod


def takip_listesi() -> list[dict] | None:
    """Oturumdaki takip listesi; tarayıcıdan henüz gelmediyse None (gelince sayfa kendiliğinden yenilenir)."""
    with st.container(key="kopru_liste"):
        sonuc = _liste(key="takip_deposu", data={"yaz": st.session_state.pop(_YAZILACAK, None),
                                                 "yuklendi": _LISTE in st.session_state},
                       on_kayit_change=lambda: None)
    if _LISTE not in st.session_state and sonuc.kayit is not None:
        st.session_state[_LISTE] = takip.coz(sonuc.kayit)
    return st.session_state.get(_LISTE)


def takip_kaydet(liste: list[dict]) -> None:
    """Listeyi oturuma yazar; tarayıcıya bir sonraki çalıştırmada yazılır (ardından st.rerun çağrılmalı)."""
    st.session_state[_LISTE] = liste
    st.session_state[_YAZILACAK] = takip.yaz(liste)
