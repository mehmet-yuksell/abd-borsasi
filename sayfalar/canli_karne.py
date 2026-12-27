"""Canlı Karne: her akşam yazılan adaylar, sonuçları ve aynı günlerin kıyası."""

import pandas as pd

import depo
import karne
import skor
import takvim
import veri
from ui import panel
from ui.bicim import dolar, gun, gun_kisa, sayi, tarih, yuzde
from ui.parca import GITHUB, bolum, ciz, degisim, kutu, liste, olcumler, rozet, satir, tablo, uzun_liste

GUN_SATIRI = 10
ISLEM_SATIRI = 20


def _ozet(o: dict) -> None:
    ciz(bolum("Sonuç", f"Yalnızca {skor.EN_FAZLA_GUN} işlem günü dolmuş adaylar sayılır. Kârlı işlemler erken kapanır; onları hemen "
                       "saymak kârlı oranını olduğundan yüksek gösterirdi."))
    bekleyen = f"{sayi(o['bekleyen'], 0)} adayın {skor.EN_FAZLA_GUN} günü dolmadı. " if o["bekleyen"] else ""
    if o["sonucsuz"]:
        ciz(kutu("uyari", f"{o['sonucsuz']} adayın sonucu bulunamadı", "Süresi doldu ama fiyatı alınamadı; oranlara girmedi."))
    if not o["n"]:
        ciz(kutu("bos", "Henüz sonuç yok", f"{bekleyen}İlk oranlar, ilk adayın {skor.EN_FAZLA_GUN} işlem günü dolunca görünür."))
        return
    if o["n"] < karne.YETERLI_ISLEM:
        ciz(kutu("uyari", f"Örnek az: {o['n']} işlem", f"{karne.YETERLI_ISLEM} işlemin altında bu oranlar rastlantı olabilir; kural hakkında "
                                                       "sonuç çıkarmak için erken."))
    kotu = o["en_kotu"]
    ciz('<div class="ui-kart">' + olcumler(
        ("Sonuçlanan işlem", sayi(o["n"], 0), bekleyen),
        ("Kârla kapanan", yuzde(o["arti"], 1, False), f"zararla {yuzde(100 - o['arti'], 1, False)}"),
        ("İşlem başına ort. net", degisim(o["ort"], 2), f"{yuzde(skor.MALIYET * 100, 1, False)} maliyet düşülmüş"),
        ("En kötü işlem", degisim(kotu["net"] * 100), f"{kotu['kod']}, {gun_kisa(kotu['tarih'])} adayı")) + "</div>")
    ciz(tablo(["", "Kârlı", "Zararlı", "Ort. net"], [
        ["Karnedeki adaylar", yuzde(o["arti"], 1, False), yuzde(100 - o["arti"], 1, False), degisim(o["ort"], 2)],
        ["Aynı günlerde tüm S&amp;P 500", yuzde(o["kiyas_arti"], 1, False), yuzde(100 - o["kiyas_arti"], 1, False),
         degisim(o["kiyas_ort"], 2)]], "Karne adaylarının aynı günlerdeki tüm hisselerle kıyası", vurgulu=(0,)))
    fark = o["ort"] - o["kiyas_ort"]
    ciz(f"<p>Adaylar, aynı gün rastgele bir S&amp;P 500 hissesi almaktan işlem başına <b>{yuzde(abs(fark), 2, False)}</b> "
        f"{'iyi' if fark >= 0 else 'kötü'} sonuç verdi (aynı çıkış kuralı, aynı maliyet).</p>")


def _islem(i: dict) -> str:
    alt = f"{tarih(i['tarih'])} adayı · skor {sayi(i['skor'], 1)} · {dolar(i['fiyat'])}"
    if i["durum"] == "kapandi":
        alt += (f" · alış {gun_kisa(i['alis_tarihi'])} {dolar(i['alis'])}, satış {gun_kisa(i['satis_tarihi'])} {dolar(i['satis'])}"
                + (" (süre doldu)" if i["neden"] == "sure" else ""))
        return satir(i["kod"], "", alt, degisim(i["net"] * 100), "net", rozet("Kapandı"))
    if i["durum"] == "alis_bekliyor":
        return satir(i["kod"], "", alt, "—", "alış ilk açılışta", rozet("Alış bekliyor"))
    if i["durum"] == "veri_yok":
        return satir(i["kod"], "", alt, "veri yok", "", rozet("Fiyat bulunamadı", "uyari"))
    etiket = rozet("Çıkış ilk açılışta", "uyari") if i["durum"] == "cikis_bekliyor" else rozet(f"Açık, {i['gun']}. gün")
    return satir(i["kod"], "", f"{alt} · alış {dolar(i['alis'])}", degisim(i["getiri"] * 100), "şimdilik", etiket)


def _gunler(gunler: list[tuple], son: pd.Timestamp) -> None:
    kayitli = dict(gunler)
    hepsi = takvim.aralik(min(kayitli), max(son, max(kayitli)))[::-1]
    kacan = [g for g in hepsi if g not in kayitli]
    ciz(bolum("Gün gün kayıt", f"{len(kayitli)} işlem günü kayıtlı, {len(kacan)} gün kaçtı. Kaçan gün sonradan doldurulmaz."))

    def gun_satiri(g: pd.Timestamp) -> str:
        n = kayitli.get(g)
        durum = (rozet("kayıt yok", "uyari") if n is None else rozet(f"{n} aday", "vurgu") if n else rozet("aday yok"))
        return (f'<div class="ui-satir ui-gun" role="listitem"><div class="ui-satir-sol">{gun(g, yil=True)}</div>'
                f'<div class="ui-satir-sag">{durum}</div></div>')

    uzun_liste([gun_satiri(g) for g in hepsi], GUN_SATIRI, "Önceki {n} gün")


def sayfa() -> None:
    ciz(bolum("Canlı Karne", "Kuralın gerçek zamandaki sınavı: her akşam çıkan adaylar, alış anından önce buraya yazılır. Yazılan "
                             "kayıt değiştirilmez, silinmez; geçmişe dönük kayıt eklenmez."))
    okuma = panel.oku()
    if okuma is None:
        return
    k, son = okuma.veri["karne"], okuma.veri["tarih"]
    if not k["gunler"]:
        ciz(kutu("bos", "Karnede kayıt yok"))
        return
    _ozet(k["ozet"])
    ciz(bolum("Adaylar ve sonuçları"))
    if k["islemler"]:
        uzun_liste([_islem(i) for i in k["islemler"]], ISLEM_SATIRI, "Önceki {n} adayı göster")
        if len(k["islemler"]) >= depo.KARNE_SATIR:
            ciz(f"<small>Burada en yeni {depo.KARNE_SATIR} aday var; tamamı aşağıdaki dosyada.</small>")
    else:
        ciz(kutu("bos", "Kayıtlı günlerde aday çıkmadı"))
    _gunler(k["gunler"], son)
    ciz('<div class="ui-kart"><h3>Kayıtları kendin denetle</h3><p>Kayıt dosyaları herkese açık. GitHub her değişikliğin tarihini '
        f'saklar; eski bir satır değişse geçmişte görünür.</p><p><a href="{GITHUB}/blob/{depo.DAL}/{karne.KAYIT}" target="_blank" '
        f'rel="noopener">Aday kayıtları</a> · <a href="{GITHUB}/blob/{depo.DAL}/{karne.SONUC}" target="_blank" rel="noopener">'
        f'Sonuçlar</a> · <a href="{GITHUB}/commits/{depo.DAL}/{karne.KAYIT}" target="_blank" rel="noopener">Değişiklik geçmişi</a></p></div>')


sayfa()
