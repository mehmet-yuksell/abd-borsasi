"""Panelin tek veri dosyası (son.json): gece işi yazar, panel okur. Biçimin iki ucu da burada.

Panel dosyayı GitHub'daki "veri" dalından okur. Okuyamazsa bellekteki, o da yoksa diskteki son başarılı
kopyayı döndürür; kopya olduğu `Okuma.hata` ile bildirilir. ABD_VERI ortam değişkeni başka bir adres ya da
yerel dosya gösterir (geliştirme için); o veri diske yedeklenmez, sonradan gerçek sonuç sanılmasın.
"""

import json
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

import skor
import veri

DEPO = "mehmet-yuksell/abd-borsasi"
DAL = "veri"
DOSYA = "son.json"
URL = f"https://raw.githubusercontent.com/{DEPO}/{DAL}/{DOSYA}"
YEDEK = Path(__file__).parent / ".onbellek" / "son_basarili.json"

SEMA = 1                # biçim uyumsuz değişirse artar; panel tanımadığı biçimi okumaz
YENILE = 600            # başarılı okumadan sonra saniye
HATA_BEKLE = 60         # başarısız okumadan sonra saniye
ZAMAN_ASIMI = (4, 8)    # bağlanma, okuma
KARNE_SATIR = 200       # panele giden en yeni işlem sayısı (tamamı CSV'de)

ONDALIK = {"fiyat": 4, "sma5": 4, "skor": 1, "degisim": 3, "dusus5": 3, "rsi2": 1, "trend": 2, "bosluk": 2, "sok": 2,
           **{f"p_{b}": 1 for b in skor.BILESENLER}}
TABLO = ["ad", "sektor", "suzgec", "alim", "cikis", *ONDALIK]
TARIHLER = ("tarih", "sinyal", "alis_tarihi", "satis_tarihi")


# ---------------------------------------------------------------------------
# Yazma (gece işi)
# ---------------------------------------------------------------------------

def paketle(r: dict, bilanco: dict, karne: dict, uretildi: pd.Timestamp) -> str:
    """tara() sonucu + aday bilançoları {kod: {"tarih", "tahmini"} | None} + karne {"gunler", "islemler", "ozet"}."""
    t = r["tablo"].copy()
    for ad, basamak in ONDALIK.items():
        t[ad] = t[ad].round(basamak)
    tablo = {"kod": list(t.index)} | {ad: [_sade(x) for x in t[ad].tolist()] for ad in TABLO}
    return json.dumps({
        "sema": SEMA, "surum": skor.KURAL_SURUMU, "uretildi": uretildi.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tarih": _sade(r["tarih"]), "piyasa5": round(r["piyasa5"], 6), "eksik": r["eksik"], "tablo": tablo,
        "acik": _sade(r["acik"]), "bilanco": _sade(bilanco), "karne": _sade(karne),
    }, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _sade(x):
    """JSON'a yazılabilir hali: tarih "yyyy-aa-gg", eksik sayı null."""
    if isinstance(x, dict):
        return {k: _sade(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_sade(v) for v in x]
    if isinstance(x, pd.Timestamp):
        return x.strftime("%Y-%m-%d")
    if hasattr(x, "item"):      # numpy sayıları
        x = x.item()
    if isinstance(x, float):
        return None if x != x else round(x, 6)
    return x


# ---------------------------------------------------------------------------
# Okuma (panel)
# ---------------------------------------------------------------------------

def coz(metin: str) -> dict:
    """son.json içeriği; bozuk ya da tanınmayan biçimde ValueError. "tablo" DataFrame, tarihler Timestamp olur."""
    try:
        v = json.loads(metin)
        if v["sema"] != SEMA:
            raise ValueError(f"tanınmayan biçim: {v['sema']}")
        tablo = pd.DataFrame(v["tablo"]).set_index("kod")
        if tablo.empty or list(tablo.columns) != TABLO:
            raise ValueError("tablo eksik")
        return {**v, "tarih": pd.Timestamp(v["tarih"]), "uretildi": pd.Timestamp(v["uretildi"]), "tablo": tablo,
                "adaylar": tablo[tablo["alim"]], "acik": [_tarihli(a) for a in v["acik"]],
                "bilanco": {k: b and _tarihli(b) for k, b in v["bilanco"].items()},
                "karne": {"gunler": [(pd.Timestamp(g), n) for g, n in v["karne"]["gunler"]],
                          "islemler": [_tarihli(s) for s in v["karne"]["islemler"]],
                          "ozet": {k: _tarihli(x) if isinstance(x, dict) else x for k, x in v["karne"]["ozet"].items()}}}
    except (KeyError, TypeError, AttributeError) as h:
        raise ValueError(f"son.json okunamadı: {h!r}") from h


def _tarihli(satir: dict) -> dict:
    return {k: pd.Timestamp(v) if k in TARIHLER and v else v for k, v in satir.items()}


def getir(kaynak: str) -> str:
    """Adresten ya da yerel dosyadan metin."""
    if not kaynak.startswith(("http://", "https://")):
        return Path(kaynak).read_text(encoding="utf-8")
    import requests

    yanit = requests.get(kaynak, timeout=ZAMAN_ASIMI)
    yanit.raise_for_status()
    return yanit.content.decode("utf-8")


@dataclass
class Okuma:
    veri: dict
    hata: bool      # son deneme başarısız: gösterilen, daha önce okunmuş kopya


class Depo:
    """Süreç genelinde tek örnek (ui/panel.py st.cache_resource ile tutar); aynı anda tek indirme yapılır."""

    def __init__(self, kaynak: str, yedek: Path | None, getir=getir, saat=time.monotonic):
        self.kaynak, self.yedek, self._getir, self._saat = kaynak, yedek, getir, saat
        self._kilit = threading.Lock()
        self._son: dict | None = None
        self._hata, self._sonraki = False, float("-inf")

    @classmethod
    def ortamdan(cls) -> "Depo":
        ozel = os.environ.get("ABD_VERI")
        return cls(ozel, None) if ozel else cls(URL, YEDEK)

    def oku(self) -> Okuma:
        """Son veri; hiç okunamadıysa VeriHatasi."""
        # Veri eldeyken bir başka oturum indiriyorsa beklenmez, eldeki gösterilir
        if self._saat() >= self._sonraki and self._kilit.acquire(blocking=self._son is None):
            try:
                if self._saat() >= self._sonraki:
                    self._yenile()
            finally:
                self._kilit.release()
        if self._son is None:
            raise veri.VeriHatasi("Tarama sonuçlarına şu an ulaşılamıyor. Birkaç dakika sonra yeniden dene.")
        return Okuma(self._son, self._hata)

    def _yenile(self) -> None:
        try:
            metin = self._getir(self.kaynak)
            self._son, self._hata = coz(metin), False
        except (OSError, ValueError):       # requests hataları OSError'dır
            self._hata = True
            if self._son is None:
                self._son = self._yedekten()
        else:
            self._yedekle(metin)
        self._sonraki = self._saat() + (HATA_BEKLE if self._hata else YENILE)

    def _yedekle(self, metin: str) -> None:
        if self.yedek is None:
            return
        try:
            self.yedek.parent.mkdir(exist_ok=True)
            gecici = self.yedek.with_suffix(".parca")
            gecici.write_text(metin, encoding="utf-8")
            gecici.replace(self.yedek)
        except OSError:
            pass    # yedek yazılamazsa panel yine çalışır

    def _yedekten(self) -> dict | None:
        if self.yedek is None:
            return None
        try:
            return coz(self.yedek.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
