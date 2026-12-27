"""Nasıl Çalışır: kural sade dille, geçmiş sonuçlar (kullanıcının maliyetiyle) ve sınırlar."""

import streamlit as st

import skor
from ui.bicim import sayi, yuzde
from ui.parca import aralik_adi, bolum, ciz, degisim, tablo

VARSAYILAN = skor.MALIYET * 100     # GECMIS'teki ortalamalar bu maliyetle hesaplandı

KURAL = f"""
<div class="ui-kart"><ol class="ui-adimlar">
<li><b>Güçlü hisseyi bul</b>S&amp;P 500 hisseleri içinde uzun vadeli yönü yukarı olanlara bakılır: fiyat, 200 günlük ortalamasının en az
%{skor.MIN_TREND * 100:.0f} üstünde olmalı.</li>
<li><b>Sert ve kısa düşüşü bekle</b>Hisse birkaç gün içinde alıştığından hızlı düştüyse skoru yükselir. Skor 0-100 arasıdır; hissenin
kendi düşüşüne, günü nerede kapattığına ve piyasanın genel düşüşüne bakar.</li>
<li><b>Kötü haberi ele</b>Açılışta %{-skor.MIN_BOSLUK * 100:.0f} ya da daha fazla boşlukla düşen ya da bir günde olağan dışı düşen hisse
aday olmaz: bu düşüşlerin nedeni çoğu zaman gerçek bir sorundur.</li>
<li><b>{skor.ALIM_ESIGI} ve üstü aday</b>Skor günün kapanışıyla hesaplanır. {skor.GUCLU_ESIK} ve üstüne "güçlü" denir. Kurala göre alış, ertesi
işlem gününün açılışındadır.</li>
<li><b>Kısa sürede çık</b>Kapanış, 5 günlük ortalamanın üstüne çıkınca ertesi açılışta satılır. Olmazsa {skor.EN_FAZLA_GUN}. işlem gününün
kapanışında, zararda bile olsa satılır.</li></ol></div>
"""

SINIRLAR = """
<div class="ui-kart"><ul class="ui-maddeler">
<li><b>Yaklaşık her üç işlemden biri zararla kapandı.</b> Tek işlemde en büyük kayıp 2021-2026'da %24, 2005-2020'de %41 oldu. Sabit zarar
durdur (%5, %8, %12) denendi, 2005-2020'de sonucu iyileştirmedi.</li>
<li><b>Kötü yıllar oldu.</b> 2008, 2011, 2018 ve 2022'de işlem başına ortalama eksiydi. Piyasa uzun süre düşerken kural da kaybeder.</li>
<li><b>Kazancın çoğu piyasanın toparlanmasından gelir.</b> Adayların payı küçüktür: aynı günlerde rastgele hisse almaktan işlem başına
yaklaşık %0,34 iyi.</li>
<li><b>Adaylar birlikte düşebilir.</b> Aynı gün çok aday çıkması genelde tek bir piyasa düşüşünün sonucudur; hepsini almak riski dağıtmaz.</li>
<li><b>Geçmiş sınav gerçek işlem değildir.</b> Açılış fiyatından alınıp satıldığı varsayıldı. Vergi ve kur farkı hesaba katılmadı.</li>
<li><b>Veri hatalı olabilir.</b> Fiyatlar Yahoo Finance'ten gelir; işlemden önce aracı kurumundaki fiyata bak.</li></ul></div>
"""


def _gecmis_tablosu(donem: str, maliyet: float) -> list[list[str]]:
    """donem: "sinav" ya da "secim". Ortalama net, kullanıcının maliyetine göre kaydırılır."""
    return [[aralik_adi(g), sayi(g[f"{donem}_n"], 0), yuzde(g[f"{donem}_arti"], 1, False), yuzde(100 - g[f"{donem}_arti"], 1, False),
             degisim(g[f"{donem}_ort"] + VARSAYILAN - maliyet, 2)] for _, g in skor.GECMIS.iterrows()]


def _gecmis() -> None:
    ciz(bolum("Geçmişte ne oldu?", "Kural 2005-2020 yıllarına bakılarak seçildi, sonra hiç bakılmamış 2021-2026'da bir kez sınandı. "
                                   "Endeksten çıkan ve batan şirketler de hesaba katıldı."))
    maliyet = st.number_input("Senin al-sat maliyetin (alış + satış toplamı, %)", 0.0, 5.0, VARSAYILAN, 0.05, format="%.2f", key="maliyet")
    ciz("<small>Komisyon, alış-satış fiyat farkı ve kur dönüşümü dahil. Örnek: alışta %0,25 ve satışta %0,25 ödüyorsan 0,50 "
        "yaz, sonra Enter'a bas ya da kutunun dışına dokun.</small>")
    basliklar, adaylar = ["Skor", "İşlem", "Kârlı", "Zararlı", "Ort. net"], tuple(i for i, a in enumerate(skor.GECMIS["alt"]) if a >= skor.ALIM_ESIGI)
    ciz(f'<h3 class="ui-alt-baslik">2021-2026 (sınav), {yuzde(maliyet, 2, False)} maliyetle</h3>',
        tablo(basliklar, _gecmis_tablosu("sinav", maliyet), "2021-2026 sonuçları", adaylar),
        "<small>Vurgulu satırlar alım adayı aralığıdır. Ortalama net, senin maliyetine göre hesaplanır. Kârlı ve zararlı oranları "
        f"{yuzde(VARSAYILAN, 1, False)} maliyetle bulundu; maliyet artarsa kârlı oranı da düşer ama burada yeniden hesaplanamaz.</small>")
    if maliyet > VARSAYILAN:
        eksi = [aralik_adi(g) for _, g in skor.GECMIS.iterrows() if g["sinav_ort"] + VARSAYILAN - maliyet <= 0]
        if eksi:
            ciz(f"<p>Bu maliyetle <b>{', '.join(eksi)}</b> aralığında ortalama kazanç kalmıyor.</p>")
    with st.expander("2005-2020 (kuralın seçildiği yıllar)"):
        ciz(tablo(basliklar, _gecmis_tablosu("secim", maliyet), "2005-2020 sonuçları", adaylar),
            "<small>Kural bu yıllara bakılarak seçildiği için sonuçları olduğundan iyi görünebilir; asıl ölçü yukarıdaki tablodur.</small>")


def _kiyas() -> None:
    ciz(bolum("Kural rastgele seçimden iyi mi?", "2021-2026, aynı çıkış kuralı, %0,2 maliyet."))
    ciz(tablo(["", "Kârlı", "Zararlı", "Ort. net"], [
        ["Skor 60 ve üstü<small>4.262 işlem</small>", "%67,4", "%32,6", degisim(0.75, 2)],
        ["Aynı günlerde tüm hisseler<small>273.890 örnek</small>", "%63,1", "%36,9", degisim(0.41, 2)],
        ["Tüm günlerde tüm hisseler<small>748.097 örnek</small>", yuzde(skor.TUM_HISSELER_ARTI, 1, False), yuzde(100 - skor.TUM_HISSELER_ARTI, 1, False),
         degisim(-0.03, 2)]], "Adayların rastgele seçimle kıyası", vurgulu=(0,)),
        "<small>Aynı günlerin ortalamasında her gün, o günün aday sayısı kadar ağırlık taşır.</small>")


def _portfoy() -> None:
    ciz(bolum("Portföy olarak: endeksi geçmiyor", "En fazla 10 hisse, 2021-2026, %0,2 maliyet."))
    ciz(tablo(["", "Yıllık getiri", "En büyük düşüş"], [
        ["Bu kural", "≈ %7,5", "−%16"], ["SPY al ve tut", "%13,9", "−%25"]], "Portföyün SPY ile kıyası"),
        '<div class="ui-kart"><p><b>Bu kuralla kurulan portföy, S&amp;P 500 fonunu (SPY) alıp tutmayı geçmedi.</b> Para ortalama %28 oranında '
        "hissedeydi, kalanı bekledi. Düşüşü daha küçük oldu ama getirisi de belirgin biçimde düşük kaldı. Maliyet %0,5 olunca yıllık getiri "
        "yaklaşık %2'ye iniyor. Paneli, zaten kısa vadeli işlem yapıyorsan zamanlama için bir yardımcı olarak gör; endeks fonunun yerine "
        "koyma.</p></div>")


ciz(bolum("Nasıl Çalışır", "Uzun vadede yükselen büyük bir hisse birkaç günde sert düştüğünde çoğu zaman kısa sürede bir miktar toparlar. "
                           "Panel bu anları arar; her seferinde olmaz."), KURAL)
_gecmis()
_kiyas()
_portfoy()
ciz(bolum("Sınırlar"), SINIRLAR)
ciz(bolum("Gerçek sınav: Canlı Karne"), '<div class="ui-kart"><p>2005-2026 artık bir kez görüldü. Kuralın işe yarayıp yaramadığını bundan '
    "sonra yalnızca her akşam yazılan canlı kayıt gösterir. Kural değişirse sürüm numarası artar ve yeni kuralın sayımı sıfırdan "
    f"başlar. Şu anki sürüm: {skor.KURAL_SURUMU}.</p></div>")
