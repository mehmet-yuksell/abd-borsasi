"""HTML bileşenleri: kart, rozet, ölçüm, liste, tablo, bilgi kutusu.

Düzen CSS ızgarasıyla kurulur (ui/stil.css); st.columns telefonda her sütunu alt alta iter. İşlevler HTML
döndürür, ciz() ekrana basar. Dışarıdan gelen her metin kac() ile kaçışlanır.
"""

import base64
from html import escape as kac

import streamlit as st

import depo
import skor
from ui import tema
from ui.bicim import sayi, yuzde

AD = "ABD Kısa Vade Alım Paneli"
UYARI = "Yatırım tavsiyesi değildir."
GITHUB = f"https://github.com/{depo.DEPO}"


def ciz(*parcalar: str) -> None:
    st.html("".join(parcalar))


def _simge(cizim: str, renk: str, boy: int = 20) -> str:
    """st.html satır içi <svg>'yi sildiği için simge, veri adresli <img> olur."""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{renk}" stroke-width="2" '
           f'stroke-linecap="round" stroke-linejoin="round">{cizim}</svg>')
    return f'<img src="data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}" width="{boy}" height="{boy}" alt="">'


_KUTU_SIMGE = {
    "bilgi": _simge('<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7.5v.2"/>', tema.VURGU_METIN),
    "uyari": _simge('<path d="M12 3.5 2.8 19.5h18.4L12 3.5Z"/><path d="M12 10v4.5M12 17v.2"/>', tema.UYARI),
    "hata": _simge('<circle cx="12" cy="12" r="9"/><path d="M12 7.5v5M12 16.3v.2"/>', tema.EKSI_METIN),
    "bos": _simge('<circle cx="12" cy="12" r="9"/><path d="M8 12h8"/>', tema.METIN_3),
}
_LOGO = _simge('<path d="M3 5l5 9 4-4 3 4"/><path d="M15 14l6-8M21 10V6h-4"/>', tema.VURGU_METIN, 22)


# ---------------------------------------------------------------------------
# Sayfa iskeleti
# ---------------------------------------------------------------------------

def baslik() -> str:
    return (f'<div class="ui-baslik"><div class="ui-logo">{_LOGO}</div>'
            f'<div><h1>{AD}</h1><p>S&amp;P 500 · <strong>{UYARI}</strong></p></div></div>')


def altbilgi(uretildi: str | None) -> str:
    """Her sayfanın sonu. uretildi: son taramanın bittiği an (hazır metin)."""
    tarama = f" Son tarama {kac(uretildi)} tamamlandı." if uretildi else ""
    return (
        '<div class="ui-altbilgi" role="contentinfo">'
        f"<p><strong>{UYARI}</strong> Geçmiş sonuç geleceği göstermez; her işlemde para kaybedebilirsin.</p>"
        f"<p>Fiyatlar Yahoo Finance'ten gelir, gecikmeli ya da hatalı olabilir.{tarama}</p>"
        "<p>Takip listen yalnızca bu tarayıcıda saklanır; hesap için sunucunun belleğinden geçer, kaydedilmez. Site "
        "Streamlit Community Cloud'da çalışır, Streamlit kendi kullanım istatistiğini toplayabilir.</p>"
        f'<p><a href="{GITHUB}" target="_blank" rel="noopener">Kaynak kod ve kayıtlar (GitHub)</a></p></div>'
    )


def bolum(ad: str, aciklama: str = "") -> str:
    alt = f"<p>{kac(aciklama)}</p>" if aciklama else ""
    return f'<div class="ui-bolum"><h2>{kac(ad)}</h2>{alt}</div>'


def alt_baslik(metin: str) -> str:
    return f'<h3 class="ui-alt-baslik">{kac(metin)}</h3>'


def kutu(tur: str, ad: str, metin: str = "") -> str:
    """tur: "bilgi" | "uyari" | "hata" | "bos"."""
    alt = f"<p>{kac(metin)}</p>" if metin else ""
    rol = "alert" if tur in ("uyari", "hata") else "status"
    return (f'<div class="ui-kutu {tur}" role="{rol}"><span class="ui-kutu-simge">{_KUTU_SIMGE[tur]}</span>'
            f"<div><strong>{kac(ad)}</strong>{alt}</div></div>")


# ---------------------------------------------------------------------------
# Küçük parçalar
# ---------------------------------------------------------------------------

def rozet(metin: str, ton: str = "") -> str:
    """ton: "" | "arti" | "eksi" | "uyari" | "vurgu"."""
    return f'<span class="ui-rozet {ton}">{kac(metin)}</span>'


def ton(x) -> str:
    """Sayının yönü: "arti", "eksi" ya da sıfır/eksik için ""."""
    return "" if x is None or x != x or round(float(x), 2) == 0 else "arti" if x > 0 else "eksi"


def degisim(x, basamak: int = 1) -> str:
    """Renk + ok + işaretli yüzde."""
    t = ton(x)
    ok = {"arti": "▲ ", "eksi": "▼ "}.get(t, "")
    return f'<span class="ui-yon {t}">{ok}{yuzde(x, basamak)}</span>'


def hisse(kod: str) -> str:
    """Hisse Detay'a giden bağlantı. Tıklamayı ui/tarayici.py yakalar; adres yeni sekmede açmak için de çalışır."""
    return f'<a class="ui-hisse" href="hisse?kod={kac(kod)}" data-kod="{kac(kod)}" target="_self">{kac(kod)}</a>'


def olcumler(*hucreler: tuple[str, str, str]) -> str:
    """Ölçüm ızgarası. Her hücre: (etiket, değer HTML'i, alt satır)."""
    return '<div class="ui-olcumler">' + "".join(
        f'<div class="ui-olcum"><span>{kac(etiket)}</span><b>{deger}</b>' + (f"<small>{kac(alt)}</small>" if alt else "") + "</div>"
        for etiket, deger, alt in hucreler) + "</div>"


def cubuk(puan: float, en_fazla: float, sinif: str = "") -> str:
    oran = min(max(puan / en_fazla, 0), 1) * 100
    return f'<div class="ui-cubuk {sinif}" aria-hidden="true"><i style="width:{oran:.1f}%"></i></div>'


def aralik_adi(g) -> str:
    """GECMIS satırının skor aralığı: "60-75"."""
    return f"{g['alt']:.0f}-{min(g['ust'], 100):.0f}"


def gecmis_ozeti(puan: float) -> str:
    """Aynı skor aralığının 2021-2026 sonucu: kârlı ve zararlı oranı, işlem sayısı, ortalama net birlikte."""
    g = skor.gecmis_oran(puan)
    if g is None:
        return ""
    arti = g["sinav_arti"]
    hucreler = ((yuzde(arti, isaretli=False), "kârla kapandı"), (yuzde(100 - arti, isaretli=False), "zararla kapandı"),
                (yuzde(g["sinav_ort"], 2), "ort. net"), (sayi(g["sinav_n"], 0), "işlem"))
    return (
        f'<div class="ui-gecmis"><small>Geçmişte skoru {aralik_adi(g)} olanlar (2021-2026, '
        f"{yuzde(skor.MALIYET * 100, isaretli=False)} maliyetle)</small>"
        f'<div class="ui-oran" aria-hidden="true"><i style="width:{arti:.1f}%"></i><i></i></div>'
        "<dl>" + "".join(f"<div><dt>{ad}</dt><dd>{deger}</dd></div>" for deger, ad in hucreler) + "</dl></div>"
    )


# ---------------------------------------------------------------------------
# Liste ve tablo
# ---------------------------------------------------------------------------

def satir(kod: str, ad: str, alt: str, sag: str, sag_alt: str = "", etiket: str = "") -> str:
    """Kompakt hisse satırı: solda kod + rozet ve ad, sağda değer, altta tam genişlikte açıklama. sag, sag_alt ve
    etiket HTML'dir."""
    return (f'<div class="ui-satir" role="listitem"><div class="ui-satir-sol"><div>{hisse(kod)} {etiket}</div>'
            + (f'<div class="ui-ad">{kac(ad)}</div>' if ad else "")
            + f'</div><div class="ui-satir-sag"><b>{sag}</b><small>{sag_alt}</small></div>'
            + (f"<small>{kac(alt)}</small>" if alt else "") + "</div>")


def liste(satirlar: list[str]) -> str:
    return f'<div class="ui-liste" role="list">{"".join(satirlar)}</div>'


def uzun_liste(satirlar: list[str], ilk: int, kalan_adi: str) -> None:
    """İlk `ilk` satır görünür, gerisi açılır kutuda. kalan_adi: "Diğer {n} hisse" gibi."""
    ciz(liste(satirlar[:ilk]))
    if len(satirlar) > ilk:
        with st.expander(kalan_adi.format(n=len(satirlar) - ilk)):
            ciz(liste(satirlar[ilk:]))


def tablo(basliklar: list[str], satirlar: list[list[str]], aciklama: str, vurgulu: tuple[int, ...] = ()) -> str:
    """Hücreler HTML'dir; ilk sütun satır başlığı. aciklama ekran okuyucu içindir. vurgulu: öne çıkan satırlar."""
    ust = "".join(f'<th scope="col">{kac(b)}</th>' for b in basliklar)
    govde = "".join(
        f'<tr class="{"vurgulu" if i in vurgulu else ""}"><th scope="row">{s[0]}</th>'
        + "".join(f"<td>{h}</td>" for h in s[1:]) + "</tr>" for i, s in enumerate(satirlar))
    return (f'<div class="ui-tablo"><table aria-label="{kac(aciklama)}"><thead><tr>{ust}</tr></thead>'
            f"<tbody>{govde}</tbody></table></div>")
