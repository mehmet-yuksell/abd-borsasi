"""Gece işi: fiyatları indirir, taramayı yapar, günü karneye ekler ve panelin okuduğu son.json'u yazar.

    python gece.py KLASOR            KLASOR: "veri" dalının çalışma kopyası
    python gece.py KLASOR --yenile   gün yazılmış olsa da son.json'u yeniden üretir; kayıtlı gün yine değişmez

GitHub Actions hafta içi 21:45 ve 23:30 UTC'de çalıştırır (.github/workflows/gece.yml). İkincisi ilkinin
yedeğidir: gün zaten yazıldıysa hiçbir dosya değişmez.

Kayıt yalnızca kapanış kesinleştikten sonra ve ertesi açılıştan ÖNCE yapılır; böylece her aday, alış anından
önce yazılmış olur. Koşul sağlanmazsa hiçbir dosyaya dokunulmaz ve çıkış kodu 1 olur.
"""

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

import depo
import karne
import takvim
import veri
from tara import kesin_mi, tara

MIN_HISSE = 480
BILANCO_ISCI = 4


class KayitYok(Exception):
    """Kayıt yapılmama nedeni (Türkçe, günlüğe yazılır)."""


def denetle(r: dict, basladi: pd.Timestamp, bitti: pd.Timestamp) -> None:
    """Taramanın kaydedilebilir olduğunu doğrular; değilse KayitYok. basladi, bitti: fiyatların indirildiği aralık.

    Kapanışın kesinliği indirmenin BAŞINA göre ölçülür: 16:13'te istenen fiyat, iş 16:16'da bitse de kesin değildir.
    """
    tarih, beklenen, sonraki = r["tarih"], takvim.son_kapanan(basladi), takvim.sonraki(r["tarih"])
    if not kesin_mi(tarih, basladi):
        raise KayitYok(f"{tarih:%Y-%m-%d} kapanışı henüz kesin değil (ön sinyal).")
    if tarih != beklenen:
        raise KayitYok(f"Yahoo'daki son gün {tarih:%Y-%m-%d}, beklenen {beklenen:%Y-%m-%d}.")
    if bitti >= takvim.acilis(sonraki):
        raise KayitYok(f"{sonraki:%Y-%m-%d} seansı başladı; {tarih:%Y-%m-%d} için geçmişe dönük kayıt yapılmaz.")
    if len(r["tablo"]) < MIN_HISSE:
        raise KayitYok(f"Yalnızca {len(r['tablo'])} hissenin son günü tam (en az {MIN_HISSE} gerekli).")


def bilancolar(kodlar: list[str], tarih: pd.Timestamp) -> dict[str, dict | None]:
    """Adayların sıradaki bilanço tarihi; alınamayan None (panelde "bilinmiyor")."""
    with ThreadPoolExecutor(BILANCO_ISCI) as havuz:
        return dict(zip(kodlar, havuz.map(lambda k: veri.bilanco_tarihi(k, tarih), kodlar)))


def calistir(klasor: Path, yenile: bool = False, saat=takvim.simdi) -> str:
    """Döner: günlüğe yazılacak özet. Kayıt yapılamazsa KayitYok ya da VeriHatasi; o durumda dosya yazılmaz."""
    basladi = saat()
    kayit = karne.oku(klasor / karne.KAYIT)
    beklenen = takvim.son_kapanan(basladi)
    if karne.yazildi(kayit, beklenen) and not yenile:
        return f"{beklenen:%Y-%m-%d} zaten yazılmış; hiçbir şey değişmedi."

    bilgi = veri.liste()
    kodlar = list(bilgi.index)
    fiyatlar = veri.indir(kodlar)
    bitti = saat()
    r = tara(fiyatlar, bilgi)
    denetle(r, basladi, bitti)

    gun = karne.yeni_gun(kayit, karne.gun_kaydi(r))
    kayit = gun if kayit.empty else pd.concat([kayit, gun], ignore_index=True) if len(gun) else kayit
    sonuc, kiyas = karne.oku(klasor / karne.SONUC), karne.oku(klasor / karne.KIYAS)
    liste = karne.durumlar(kayit, sonuc, fiyatlar)
    yeni_sonuc = karne.yeni_sonuclar(liste)
    yeni_kiyas = karne.yeni_kiyas(kayit, kiyas, fiyatlar, kodlar)
    tum_kiyas = pd.concat([k for k in (kiyas, yeni_kiyas) if len(k)] or [kiyas], ignore_index=True)
    bilanco = bilancolar(list(r["adaylar"].index), r["tarih"])
    aday = kayit["kod"].ne(karne.ADAY_YOK).groupby(kayit["tarih"]).sum()
    panel = depo.paketle(r, bilanco, {"gunler": [(g, int(n)) for g, n in aday.items()],
                                      "islemler": liste[:depo.KARNE_SATIR], "ozet": karne.ozet(liste, tum_kiyas)}, bitti)
    depo.coz(panel)     # panelin okuyamayacağı bir dosya yayınlanmasın

    # Hesapların hepsi bittikten sonra yazılır: yarıda kalan iş eksik kayıt bırakmaz
    klasor.mkdir(parents=True, exist_ok=True)
    karne.ekle(klasor / karne.KAYIT, gun)
    karne.ekle(klasor / karne.SONUC, yeni_sonuc)
    karne.ekle(klasor / karne.KIYAS, yeni_kiyas)
    (klasor / depo.DOSYA).write_text(panel, encoding="utf-8", newline="\n")
    return (f"{r['tarih']:%Y-%m-%d} yazıldı: {len(r['tablo'])} hisse, {len(r['adaylar'])} aday "
            f"({', '.join(r['adaylar'].index) or karne.ADAY_YOK}), {len(yeni_sonuc)} yeni sonuç, "
            f"bilançosu bilinmeyen aday {sum(b is None for b in bilanco.values())}, atlanan {len(r['eksik'])} hisse.")


def main() -> int:
    p = argparse.ArgumentParser(description="Gece işi")
    p.add_argument("klasor", type=Path)
    p.add_argument("--yenile", action="store_true")
    a = p.parse_args()
    try:
        print(calistir(a.klasor, a.yenile))
    except (KayitYok, veri.VeriHatasi, karne.KarneHatasi) as h:
        print(f"KAYIT YAPILMADI: {h}")
        return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
