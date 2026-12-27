"""Günlük tarama: bugünün alım adayları ve açık işlemler.

    python tara.py

ABD kapanışından sonra çalıştır (Türkiye saatiyle gece ya da ertesi sabah). Seans sürerken
son mum tamamlanmadığı için sonuçlar "ön sinyal"dir.
"""

import sys

import numpy as np
import pandas as pd

import skor
import takvim
import veri

YAKLASMA_ESIGI = 40
CIKIS_GUNU = 10     # tabloda saklanan son gün sayısı: kapanış 5 günlük ortalamanın üstünde miydi


def kesin_mi(son_gun: pd.Timestamp, simdi: pd.Timestamp | None = None) -> bool:
    """Son günlük mum kapandı mı (New York 16:15'ten sonra ya da gün geçmiş). simdi: fiyatların istendiği an."""
    simdi = simdi if simdi is not None else pd.Timestamp.now(tz="America/New_York")
    return simdi.date() > son_gun.date() or (simdi.hour, simdi.minute) >= (16, 15)


def gosterilen(puan):
    """Gösterilen ve kaydedilen skor: bir basamak, aşağı yuvarlanır (59,97 olan ve aday olmayan hisse 60,0 görünmesin)."""
    return np.floor(puan * 10) / 10


def tara(fiyatlar: dict[str, pd.DataFrame], bilgi: pd.DataFrame) -> dict:
    """Döner: tarih, tablo (tüm hisseler, skora göre), adaylar (skor >= eşik), acik (işlemde olanlar), eksik (kodlar).

    tablo["cikis"]: son CIKIS_GUNU işlem günü için "1" (kapanış 5 günlük ortalamanın üstünde) ya da "0".
    """
    spy = fiyatlar[veri.PIYASA]["Close"]
    tarih = spy.index[-1]
    satirlar, acik, eksik = [], [], []
    for kod in bilgi.index:
        df = fiyatlar.get(kod)
        if df is None or df.index[-1] != tarih or len(df) <= skor.MIN_BAR:
            eksik.append(kod)
            continue
        s = skor.hesapla(df, spy)
        son = s.iloc[-1]
        g = skor.gecmis_oran(son["skor"]) if son["suzgec"] else None
        cikis = s["cikis"].reindex(spy.index[-CIKIS_GUNU:], fill_value=False)
        satirlar.append({"kod": kod, "ad": bilgi.at[kod, "ad"], "sektor": bilgi.at[kod, "sektor"],
                         "fiyat": son["Close"], "skor": float(gosterilen(son["skor"])), "suzgec": bool(son["suzgec"]),
                         "alim": bool(son["alim"]), "gecmis_arti": g["sinav_arti"] if g is not None else None,
                         "gecmis_ort": g["sinav_ort"] if g is not None else None, "dusus5": son["dusus5"] * 100,
                         "rsi2": son["rsi2"], "trend": son["trend"] * 100, "bosluk": son["bosluk"] * 100, "sok": son["sok"],
                         "degisim": (df["Close"].iloc[-1] / df["Close"].iloc[-2] - 1) * 100, "sma5": son["sma5"],
                         "cikis": "".join("1" if x else "0" for x in cikis),
                         **{f"p_{b}": son[f"p_{b}"] for b in skor.BILESENLER}})
        a = skor.acik_islem(s, df["Open"])
        if a:
            # 10. günde satış, ortalamadan bağımsız olarak o günün kapanışındadır (gecmis_test ile aynı)
            neden = None if not a["sat"] else "sure" if a["gun"] >= skor.EN_FAZLA_GUN else "ortalama"
            acik.append({"kod": kod, "ad": bilgi.at[kod, "ad"], **a, "neden": neden, "fiyat": son["Close"]})
    if not satirlar:
        raise veri.VeriHatasi("Hiçbir hissenin son günü gelmedi.")
    tablo = pd.DataFrame(satirlar).sort_values(["alim", "skor"], ascending=False).set_index("kod")
    return {"tarih": tarih, "tablo": tablo, "adaylar": tablo[tablo["alim"]], "acik": acik, "eksik": eksik,
            "piyasa5": float(spy.iloc[-1] / spy.iloc[-6] - 1)}


def yaklasanlar(tablo: pd.DataFrame) -> pd.DataFrame:
    """Süzgeçleri geçen, skoru 40-60 arasında olan hisseler (tablo gibi skora göre sıralı)."""
    return tablo[tablo["suzgec"] & ~tablo["alim"] & (tablo["skor"] >= YAKLASMA_ESIGI)]


def main() -> int:
    bilgi = veri.liste()
    print(f"{len(bilgi)} hisse indiriliyor (1-2 dakika sürebilir). Yahoo'nun ilk seferde vermediği hisseler yeniden "
          "istenir; bu sırada \"possibly delisted\" satırları görünebilir.")
    basladi = takvim.simdi()
    try:
        r = tara(veri.indir(list(bilgi.index)), bilgi)
    except veri.VeriHatasi as h:
        print(h)
        return 1
    durum = "kapanış kesin" if kesin_mi(r["tarih"], basladi) else "ÖN SİNYAL, seans sürüyor"
    sonraki = f"{takvim.sonraki(r['tarih']):%d.%m.%Y}"
    print(f"\n{r['tarih']:%d.%m.%Y} ({durum}) · SPY 5 günde %{r['piyasa5'] * 100:+.1f}")
    print(f"\nALIM ADAYLARI (skor >= {skor.ALIM_ESIGI}): alış {sonraki} açılışında")
    if r["adaylar"].empty:
        print("  Bugün aday yok. Normal: günlerin yaklaşık üçte ikisinde aday çıkmaz.")
    for kod, a in r["adaylar"].iterrows():
        print(f"  {kod:6s} skor {a.skor:5.1f}  {a.fiyat:9.2f} $  5 gün %{a.dusus5:+.1f}  "
              f"geçmişte %{a.gecmis_arti:.0f} kârla kapandı, ort. %{a.gecmis_ort:+.2f}  {a.ad}")
    print("\nYAKLAŞANLAR (süzgeci geçen, skor 40-60)")
    y = yaklasanlar(r["tablo"]).head(10)
    print("  yok" if y.empty else "\n".join(f"  {k:6s} skor {a.skor:5.1f}  {a.fiyat:9.2f} $  {a.ad}" for k, a in y.iterrows()))
    print("\nAÇIK İŞLEMLER (kuralı izleseydin elinde olanlar)")
    for a in r["acik"]:
        print(f"  {a['kod']:6s} alış {a['alis']:9.2f} $  gün {a['gun']:2d}  %{a['getiri'] * 100:+.1f}  "
              + (f"SAT: {sonraki} açılışında çık" if a["sat"] else "bekle"))
    if not r["acik"]:
        print("  yok")
    if r["eksik"]:
        print(f"\nVerisi eksik ya da geçmişi kısa {len(r['eksik'])} hisse atlandı: {', '.join(r['eksik'][:15])}")
    print("\nYatırım tavsiyesi değildir.")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
