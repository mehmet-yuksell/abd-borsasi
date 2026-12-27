"""Bugün: alım adayları, açık işlemler (önce çıkış günü gelenler) ve yaklaşanlar."""

import pandas as pd

import skor
import takvim
from tara import YAKLASMA_ESIGI, yaklasanlar
from ui import panel
from ui.bicim import SEKTORLER, acilis_saati, dolar, gun, gun_kisa, sayi, yuzde
from ui.parca import alt_baslik, bolum, ciz, cubuk, degisim, gecmis_ozeti, hisse, kac, kutu, liste, olcumler, rozet, satir, uzun_liste

KART = 12               # bundan sonraki adaylar kompakt listede
SATIR = 15
BILANCO_YAKIN = 5       # işlem günü


def _ozet(v: dict, alis: pd.Timestamp) -> str:
    n = len(v["adaylar"])
    ana, alt = f"{n} alım adayı" if n else "Alım adayı yok", ""
    if n and takvim.simdi() < takvim.acilis(alis):
        alt = f"Kurala göre alış: <b>{gun(alis)}</b> açılışı, {acilis_saati(alis)}"
    elif n:
        alt = f"Kuralın alış anı <b>geçti</b>: {gun(alis)} açılışıydı. Yeni liste bu gece yayınlanır."
    acik = v["acik"]
    return (
        f'<div class="ui-kart ui-ozet"><div><p class="ui-ozet-gun">{gun(v["tarih"])} kapanışı</p>'
        f'<p class="ui-ozet-ana">{ana}</p><p>{alt}</p></div>'
        + olcumler(("SPY, 5 günde", degisim(v["piyasa5"] * 100), f"piyasa puanı {sayi(v['tablo']['p_piyasa5'].iloc[0], 0)}/20"),
                   ("Açık işlem", str(len(acik)), "kuralı izleyenin elinde"),
                   ("Çıkış günü gelen", str(sum(a["sat"] for a in acik)), "açık işlemler içinde"),
                   ("Yaklaşan", str(len(yaklasanlar(v["tablo"]))), f"skor {YAKLASMA_ESIGI}-{skor.ALIM_ESIGI}"))
        + "</div>")


# ---------------------------------------------------------------------------
# Adaylar
# ---------------------------------------------------------------------------

def _bilanco(b: dict | None, tarih: pd.Timestamp) -> tuple[bool, str]:
    """(yakın mı, açıklama)"""
    if b is None:
        return False, "Bilanço tarihi: bilinmiyor"
    kalan = takvim.fark(tarih, b["tarih"])
    metin = gun(b["tarih"]) + (" (tahmini)" if b["tahmini"] else "")
    if kalan > BILANCO_YAKIN:
        return False, f"Bilanço: {metin}"
    return True, f"Bilanço {metin}: " + (f"{kalan} işlem günü sonra" if kalan else "tarama günü")


def _kart(kod: str, a: pd.Series, bilanco: dict | None, tarih: pd.Timestamp) -> str:
    yakin, bilanco_metni = _bilanco(bilanco, tarih)
    rozetler = (rozet("Güçlü", "vurgu") if a["skor"] >= skor.GUCLU_ESIK else "") + (rozet("Bilanço yakın", "uyari") if yakin else "")
    return (
        '<div class="ui-kart ui-aday" role="listitem"><div class="ui-aday-ust">'
        f'<div><div>{hisse(kod)} {rozetler}</div><div class="ui-ad">{kac(a["ad"])}</div></div>'
        f'<div class="ui-skor"><b>{sayi(a["skor"], 1)}</b><small>skor</small></div></div>{cubuk(a["skor"], 100)}'
        f'<div class="ui-aday-fiyat"><b>{dolar(a["fiyat"])}</b><span>5 günde {degisim(a["dusus5"])}</span></div>'
        f'{gecmis_ozeti(a["skor"])}<p class="ui-aday-bilanco">{bilanco_metni}</p></div>')


def _adaylar(v: dict) -> None:
    ciz(bolum("Alım adayları", f"Yükseliş trendinde olup sert geri çekilen, skoru {skor.ALIM_ESIGI} ve üstü hisseler. Liste "
                               "alım emri değildir; her üç işlemden yaklaşık biri zararla kapandı."))
    a = v["adaylar"]
    if a.empty:
        neden = (f" SPY son 5 günde {yuzde(v['piyasa5'] * 100)} değişti; piyasa düşmediği için hiçbir hisse o bölümden puan alamadı."
                 if v["piyasa5"] >= 0 else "")
        ciz(kutu("bos", "Bu normal", "Geçmişte günlerin yaklaşık üçte ikisinde hiç aday çıkmadı. Kural yalnızca sert "
                                     f"geri çekilmeleri bekler; boş günde alım yapmaz.{neden}"))
        return
    ciz('<div class="ui-adaylar" role="list">'
        + "".join(_kart(k, x, v["bilanco"].get(k), v["tarih"]) for k, x in a.head(KART).iterrows()) + "</div>")
    if len(a) > KART:
        def alt(kod, x) -> str:
            g = skor.gecmis_oran(x["skor"])
            return (f"geçmişte {yuzde(g['sinav_arti'], 0, False)} kârlı, {yuzde(100 - g['sinav_arti'], 0, False)} zararlı "
                    f"({sayi(g['sinav_n'], 0)} işlem) · {_bilanco(v['bilanco'].get(kod), v['tarih'])[1]}")
        ciz(bolum(f"Diğer {len(a) - KART} aday", "Aday çok olduğunda nedeni genelde tek bir piyasa düşüşüdür: bu hisseler "
                                               "birlikte yükselir ya da birlikte düşer."))
        uzun_liste([satir(k, x["ad"], alt(k, x), sayi(x["skor"], 1), f"{dolar(x['fiyat'])} · {degisim(x['dusus5'])}")
                    for k, x in a.iloc[KART:].iterrows()], SATIR, "Kalan {n} adayı göster")


# ---------------------------------------------------------------------------
# Açık işlemler ve yaklaşanlar
# ---------------------------------------------------------------------------

def _acik_satir(a: dict, tarih: pd.Timestamp) -> str:
    alt, etiket = f"{gun_kisa(takvim.sonraki(a['sinyal']))} açılışında {dolar(a['alis'])} · {a['gun']}. gün", ""
    if a["neden"] == "sure":
        etiket = rozet(f"{skor.EN_FAZLA_GUN}. gün doldu", "uyari")
        alt += f" · kural {gun_kisa(tarih)} kapanışında satar; hâlâ elindeyse ilk açılışta çık"
    elif not a["sat"] and a["gun"] == skor.EN_FAZLA_GUN - 1:
        etiket = rozet("Son gün yaklaştı", "uyari")
        alt += f" · en geç {gun_kisa(takvim.sonraki(tarih))} kapanışında çıkış"
    return satir(a["kod"], a["ad"], alt, degisim(a["getiri"] * 100), dolar(a["fiyat"]), etiket)


def _acik_islemler(v: dict) -> None:
    ciz(bolum("Açık işlemler", "Her adayı ertesi açılışta alan birinin elinde olacak hisseler. Kapanış 5 günlük ortalamanın "
                               "üstüne çıkınca ertesi açılışta, olmazsa 10. işlem gününün kapanışında çıkılır."))
    if not v["acik"]:
        ciz(kutu("bos", "Açık işlem yok"))
        return
    sonraki = takvim.sonraki(v["tarih"])
    sirali = sorted(v["acik"], key=lambda a: (a["sinyal"], a["kod"]))
    cik, bekle = ([_acik_satir(a, v["tarih"]) for a in sirali if a["sat"] is sat] for sat in (True, False))
    if cik:
        ciz(alt_baslik(f"Çık: {gun(sonraki)} açılışında, {acilis_saati(sonraki)} ({len(cik)} hisse)"), liste(cik))
    if bekle:
        ciz(alt_baslik(f"Bekle ({len(bekle)} hisse)"))
        uzun_liste(bekle, SATIR, "Kalan {n} hisseyi göster")


def _yaklasanlar(v: dict) -> None:
    ciz(bolum(f"Yaklaşanlar (skor {YAKLASMA_ESIGI}-{skor.ALIM_ESIGI})", "Süzgeçleri geçen ama eşiğe ulaşmayan hisseler. Alım adayı "
                                                                        "değildir, izlemek içindir."))
    y = yaklasanlar(v["tablo"])
    if y.empty:
        ciz(kutu("bos", "Yaklaşan hisse yok"))
        return
    uzun_liste([satir(k, x["ad"], SEKTORLER.get(x["sektor"], x["sektor"]), sayi(x["skor"], 1), f"{dolar(x['fiyat'])} · {degisim(x['dusus5'])}")
                for k, x in y.iterrows()], SATIR, "Kalan {n} hisseyi göster")


def sayfa() -> None:
    okuma = panel.oku()
    if okuma is None:
        return
    v = okuma.veri
    ciz(_ozet(v, takvim.sonraki(v["tarih"])))
    _adaylar(v)
    _acik_islemler(v)
    _yaklasanlar(v)


sayfa()
