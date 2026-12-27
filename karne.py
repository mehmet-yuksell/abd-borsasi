"""Canlı karne: her işlem gününün adayları, sonradan ne yaptıkları ve aynı günlerin kıyası.

Üç CSV de "veri" dalında durur, gece.py yazar ve hepsine yalnızca satır EKLENİR (var olan baytlara dokunulmaz):
- karne.csv        o akşamın adayları; aday yoksa kod sütununda "aday yok" yazar
- karne_sonuc.csv  kapanan işlemlerin sonucu; işlem kapandığı gece bir kez yazılır
- karne_kiyas.csv  aday çıkan günlerde tüm S&P 500 hisselerinin aynı çıkış kuralıyla sonucu

Sonuç gecmis_test.islem_getirisi ile aynı kuraldır: ertesi açılış alış; kapanış 5 günlük ortalamanın üstüne
çıkınca ertesi açılışta, en geç 10. günün kapanışında satış; %0,2 maliyet.

Özete yalnızca 10 işlem günü DOLMUŞ günler girer (gecmis_test de böyle sayar). Kârlı işlemler erken kapanır;
kapananı hemen saymak kârlı oranını şişirirdi.
"""

import io
from pathlib import Path

import numpy as np
import pandas as pd

import skor
import veri

KAYIT, SONUC, KIYAS = "karne.csv", "karne_sonuc.csv", "karne_kiyas.csv"
SUTUNLAR = {
    KAYIT: ["tarih", "kod", "skor", "fiyat", "surum"],
    SONUC: ["tarih", "kod", "surum", "alis_tarihi", "alis", "satis_tarihi", "satis", "neden", "net"],
    KIYAS: ["tarih", "hisse", "arti", "ort"],
}
ADAY_YOK = "aday yok"
YETERLI_ISLEM = 100     # bundan az sonuçlanmış işlemle oranlar yorumlanmaz


class KarneHatasi(Exception):
    """Kaydın değişmezliğini bozacak işlem."""


# ---------------------------------------------------------------------------
# Dosyalar
# ---------------------------------------------------------------------------

def oku(yol: Path) -> pd.DataFrame:
    """Kayıt dosyası; yoksa boş tablo. Tarihler pd.Timestamp olur."""
    sutunlar = SUTUNLAR[yol.name]
    if not yol.exists():
        return pd.DataFrame(columns=sutunlar)
    t = pd.read_csv(io.BytesIO(yol.read_bytes()), dtype={"kod": str}, keep_default_na=False, na_values=[""])[sutunlar]
    for s in [s for s in sutunlar if s.endswith("tarihi") or s == "tarih"]:
        t[s] = pd.to_datetime(t[s])
    return t


def ekle(yol: Path, satirlar: pd.DataFrame) -> None:
    """Satırları dosyanın sonuna ekler. Var olan içerik okunup yeniden yazılmaz, bu yüzden değişemez."""
    if satirlar.empty:
        return
    t = satirlar[SUTUNLAR[yol.name]].copy()
    for s in [s for s in t.columns if s.endswith("tarihi") or s == "tarih"]:
        t[s] = pd.to_datetime(t[s]).dt.strftime("%Y-%m-%d")
    with yol.open("ab") as f:
        f.write(t.to_csv(index=False, header=f.tell() == 0, lineterminator="\n").encode("utf-8"))


# ---------------------------------------------------------------------------
# Günün kaydı
# ---------------------------------------------------------------------------

def gun_kaydi(r: dict) -> pd.DataFrame:
    """tara() sonucundan o günün satırları; aday yoksa tek "aday yok" satırı."""
    a = r["adaylar"]
    if a.empty:
        return pd.DataFrame([{"tarih": r["tarih"], "kod": ADAY_YOK, "skor": None, "fiyat": None, "surum": skor.KURAL_SURUMU}])
    return pd.DataFrame({"tarih": r["tarih"], "kod": a.index, "skor": a["skor"].to_numpy(),
                         "fiyat": a["fiyat"].round(4).to_numpy(), "surum": skor.KURAL_SURUMU})


def yazildi(kayit: pd.DataFrame, gun: pd.Timestamp) -> bool:
    return bool((kayit["tarih"] == gun).any())


def yeni_gun(kayit: pd.DataFrame, gun: pd.DataFrame) -> pd.DataFrame:
    """Eklenecek satırlar: gün zaten yazılmışsa boş. Kayıtlı son günden eski bir gün eklenemez."""
    tarih = gun["tarih"].iloc[0]
    if yazildi(kayit, tarih):
        return gun.iloc[:0]
    if len(kayit) and tarih < kayit["tarih"].max():
        raise KarneHatasi(f"{tarih:%Y-%m-%d} son kayıttan eski; geçmişe dönük kayıt yapılmaz.")
    return gun


# ---------------------------------------------------------------------------
# Sonuç
# ---------------------------------------------------------------------------

def islem(o: np.ndarray, c: np.ndarray, sma5: np.ndarray, i: int) -> dict:
    """i. günün kapanışında seçilen hissenin son durumu.

    durum: alis_bekliyor | acik | cikis_bekliyor (kapanış ortalamanın üstünde, ertesi açılış gelmedi) | kapandi.
    gun: sinyalden bu yana geçen işlem günü (kapandıysa satışa kadar). Alınmışsa alis; kapandıysa satis_i, satis,
    neden ("ortalama" | "sure") ve net; açıksa getiri (maliyet düşülmemiş).
    """
    n, son = len(c), i + skor.EN_FAZLA_GUN
    if i + 1 >= n:
        return {"durum": "alis_bekliyor", "gun": 0}
    alis = float(o[i + 1])
    for j in range(i + 1, min(son, n)):
        if c[j] > sma5[j]:
            if j + 1 < n:
                return _kapandi(alis, float(o[j + 1]), i, j + 1, "ortalama")
            return {"durum": "cikis_bekliyor", "gun": j - i, "alis": alis, "getiri": float(c[j] / alis - 1)}
    if son < n:
        return _kapandi(alis, float(c[son]), i, son, "sure")
    return {"durum": "acik", "gun": n - 1 - i, "alis": alis, "getiri": float(c[-1] / alis - 1)}


def _kapandi(alis: float, satis: float, i: int, satis_i: int, neden: str) -> dict:
    return {"durum": "kapandi", "gun": satis_i - i, "alis": alis, "satis_i": satis_i, "satis": satis, "neden": neden,
            "net": satis / alis - 1 - skor.MALIYET}


def ardisik_islemler(s: pd.DataFrame, acilis: pd.Series) -> list[dict]:
    """Bir hissede kuralın geçmiş işlemleri, aynı anda en çok bir tane (grafikteki alış/çıkış işaretleri).

    s: skor.hesapla çıktısı. Her öğe islem() sonucudur, ayrıca sinyal, skor ve varsa alis_tarihi, satis_tarihi.
    skor.acik_islem gibi, yeni sinyal çıkış koşulunun oluştuğu günden başlayarak aranır.
    """
    o, c, sma5, alim = acilis.to_numpy(float), s["Close"].to_numpy(float), s["sma5"].to_numpy(), s["alim"].to_numpy(bool)
    out, i = [], 0
    while i < len(s):
        if not alim[i]:
            i += 1
            continue
        x = {**islem(o, c, sma5, i), "sinyal": s.index[i], "skor": float(s["skor"].iloc[i])}
        if x["durum"] != "alis_bekliyor":
            x["alis_tarihi"] = s.index[i + 1]
        out.append(x)
        if x["durum"] != "kapandi":
            break
        j = x.pop("satis_i")
        x["satis_tarihi"] = s.index[j]
        i = j - 1 if x["neden"] == "ortalama" else j
    return out


def durum(df: pd.DataFrame | None, tarih: pd.Timestamp) -> dict:
    """Bir kaydın son durumu; hissenin o güne ait fiyatı yoksa {"durum": "veri_yok"}."""
    if df is None or tarih not in df.index:
        return {"durum": "veri_yok", "gun": 0}
    c, i = df["Close"], int(df.index.get_loc(tarih))
    s = islem(df["Open"].to_numpy(float), c.to_numpy(float), c.rolling(5).mean().to_numpy(), i)
    if s["durum"] != "alis_bekliyor":
        s["alis_tarihi"] = df.index[i + 1]
    if "satis_i" in s:
        s["satis_tarihi"] = df.index[s.pop("satis_i")]
    return s


def durumlar(kayit: pd.DataFrame, sonuc: pd.DataFrame, fiyatlar: dict[str, pd.DataFrame]) -> list[dict]:
    """Kayıtlı her aday için (en yeni önce) kayıt bilgisi + durum. Sonucu yazılmış işlem dosyadan okunur,
    yeniden hesaplanmaz."""
    yazili = {(s.tarih, s.kod): s for s in sonuc.itertuples()}
    out = []
    for k in kayit[kayit["kod"] != ADAY_YOK].itertuples():
        satir = {"tarih": k.tarih, "kod": k.kod, "skor": float(k.skor), "fiyat": float(k.fiyat), "surum": int(k.surum)}
        s = yazili.get((k.tarih, k.kod))
        if s is None:
            out.append({**satir, "yazili": False, **durum(fiyatlar.get(k.kod), k.tarih)})
        else:
            out.append({**satir, "yazili": True, "durum": "kapandi", "alis_tarihi": s.alis_tarihi, "alis": float(s.alis),
                        "satis_tarihi": s.satis_tarihi, "satis": float(s.satis), "neden": s.neden, "net": float(s.net)})
    return sorted(out, key=lambda x: (-x["tarih"].value, -x["skor"], x["kod"]))


def yeni_sonuclar(liste: list[dict]) -> pd.DataFrame:
    """Kapanmış ama sonucu henüz dosyaya yazılmamış işlemlerin satırları."""
    satirlar = [{**s, "alis": round(s["alis"], 4), "satis": round(s["satis"], 4), "net": round(s["net"], 6)}
                for s in reversed(liste) if s["durum"] == "kapandi" and not s["yazili"]]
    return pd.DataFrame(satirlar, columns=SUTUNLAR[SONUC])


def yeni_kiyas(kayit: pd.DataFrame, kiyas: pd.DataFrame, fiyatlar: dict[str, pd.DataFrame], kodlar: list[str]) -> pd.DataFrame:
    """10 günü dolan ve kıyası henüz yazılmamış aday günleri için tüm hisselerin aynı kuralla sonucu."""
    gunler = fiyatlar[veri.PIYASA].index
    satirlar = []
    for tarih in sorted(set(kayit.loc[kayit["kod"] != ADAY_YOK, "tarih"]) - set(kiyas["tarih"])):
        if tarih not in gunler or gunler.get_loc(tarih) + skor.EN_FAZLA_GUN >= len(gunler):
            continue
        net = []
        for kod in kodlar:
            df = fiyatlar.get(kod)
            if df is None or tarih not in df.index or df.index.get_loc(tarih) < skor.MIN_BAR:
                continue
            s = durum(df, tarih)
            if s["durum"] == "kapandi":
                net.append(s["net"])
        if net:
            net = np.array(net)
            satirlar.append({"tarih": tarih, "hisse": len(net), "arti": round(float((net > 0).mean() * 100), 2),
                             "ort": round(float(net.mean() * 100), 4)})
    return pd.DataFrame(satirlar, columns=SUTUNLAR[KIYAS])


def ozet(liste: list[dict], kiyas: pd.DataFrame, surum: int = skor.KURAL_SURUMU) -> dict:
    """Yürürlükteki kuralın 10 günü dolmuş işlemlerinin özeti.

    n, bekleyen (10 günü dolmamış aday), sonucsuz (10 günü doldu ama fiyatı bulunamadı); n > 0 ise arti (%),
    ort (%), en_kotu {kod, tarih, net}, kiyas_arti, kiyas_ort: her işlem, o günün tüm hisse ortalamasıyla eşlenir.
    """
    dolan = kiyas.set_index("tarih")
    l = [s for s in liste if s["surum"] == surum]
    biten = [s for s in l if s["tarih"] in dolan.index]
    sayilan = [s for s in biten if s["durum"] == "kapandi"]
    out = {"n": len(sayilan), "bekleyen": len(l) - len(biten), "sonucsuz": len(biten) - len(sayilan)}
    if sayilan:
        net = np.array([s["net"] for s in sayilan])
        k = dolan.loc[[s["tarih"] for s in sayilan]]
        kotu = sayilan[int(net.argmin())]
        out |= {"arti": float((net > 0).mean() * 100), "ort": float(net.mean() * 100),
                "en_kotu": {"kod": kotu["kod"], "tarih": kotu["tarih"], "net": kotu["net"]},
                "kiyas_arti": float(k["arti"].mean()), "kiyas_ort": float(k["ort"].mean())}
    return out
