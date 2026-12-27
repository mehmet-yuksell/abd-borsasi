"""S&P 500 listesi ve Yahoo Finance'ten günlük, bölünme/temettü düzeltmeli fiyatlar, bilanço tarihleri."""

import hashlib
import os
import tempfile
import time
from pathlib import Path

import pandas as pd

LISTE = Path(__file__).parent / "data" / "sp500.csv"
PIYASA = "SPY"
PARCA = 100          # bir istekte indirilen hisse
TEKRAR_PARCA = 20    # ilk turda gelmeyenler daha küçük parçalarla yeniden istenir
BEKLEME = 5          # turlar arasında saniye
OHLC = ["Open", "High", "Low", "Close"]
WINDOWS = os.name == "nt"


class VeriHatasi(Exception):
    """Kullanıcıya gösterilecek hazır Türkçe mesajı taşır."""


def liste() -> pd.DataFrame:
    """kod (indeks), ad, sektor."""
    return pd.read_csv(LISTE, keep_default_na=False).set_index("kod")


def _sertifika_ayarla() -> None:
    """Windows'ta proje yolunda ASCII dışı harf varsa ("abd-borsası") curl, certifi'nin sertifika dosyasını
    açamaz ve her Yahoo isteği hata verir. Dosyanın kopyası ASCII bir yola konup curl'e o gösterilir."""
    import certifi

    asil = Path(certifi.where())
    if not WINDOWS or str(asil).isascii() or os.environ.get("SSL_CERT_FILE") or os.environ.get("CURL_CA_BUNDLE"):
        return
    icerik = asil.read_bytes()
    kopya = Path(tempfile.gettempdir()) / f"abd-borsasi-cacert-{hashlib.sha256(icerik).hexdigest()[:12]}.pem"
    if not kopya.exists():
        gecici = kopya.with_suffix(f".{os.getpid()}.tmp")
        gecici.write_bytes(icerik)
        os.replace(gecici, kopya)
    os.environ["CURL_CA_BUNDLE"] = str(kopya)


def _yfinance():
    """yfinance'i sertifika yolu ayarlandıktan sonra yükler (curl yolu ilk yüklemede okur)."""
    _sertifika_ayarla()
    import yfinance

    return yfinance


def ayikla(ham: pd.DataFrame, kodlar: list[str]) -> dict[str, pd.DataFrame]:
    """yf.download(group_by="ticker") çıktısını hisse başına temiz tabloya çevirir; eksik fiyatlı günler atılır."""
    out = {}
    for kod in kodlar:
        if kod not in ham.columns.get_level_values(0):
            continue
        df = ham[kod].dropna(subset=OHLC)
        if df.empty:
            continue
        idx = pd.DatetimeIndex(df.index)
        df.index = idx.tz_localize(None) if idx.tz is not None else idx
        out[kod] = df[~df.index.duplicated(keep="last")].sort_index()
    return out


def _parca_indir(kodlar: list[str], donem: str) -> dict[str, pd.DataFrame]:
    try:
        ham = _yfinance().download(kodlar, period=donem, auto_adjust=True, group_by="ticker", progress=False)
    except Exception:  # yfinance ağ, sınır ve ayrıştırma hataları için ortak bir sınıf sunmuyor
        return {}
    return {} if ham is None or ham.empty else ayikla(ham, kodlar)


def _eksikler(hepsi: list[str], gelen: dict[str, pd.DataFrame]) -> list[str]:
    """Hiç gelmeyen ya da son günü SPY'den eski olan kodlar."""
    if PIYASA not in gelen:
        return [k for k in hepsi if k not in gelen]
    son = gelen[PIYASA].index[-1]
    return [k for k in hepsi if k not in gelen or gelen[k].index[-1] < son]


def indir(kodlar: list[str], donem: str = "2y", tur: int = 3, bekleme: float = BEKLEME) -> dict[str, pd.DataFrame]:
    """Hisseler + SPY. SPY gelmezse skor hesaplanamaz: VeriHatasi.

    Gelmeyen ya da son günü eksik kalan hisseler toplam `tur` kez istenir; aralarda `bekleme` saniye (her turda
    artar) beklenir. Yahoo'ya hiç ulaşılamıyorsa (SPY'yi içeren ilk parça boş) o turun kalan parçaları denenmez.
    """
    hepsi = [PIYASA, *[k for k in dict.fromkeys(kodlar) if k != PIYASA]]
    out: dict[str, pd.DataFrame] = {}
    for t in range(tur):
        eksik = _eksikler(hepsi, out)
        if not eksik:
            break
        if t:
            time.sleep(bekleme * t)
        boy = PARCA if len(eksik) > PARCA else TEKRAR_PARCA
        for i in range(0, len(eksik), boy):
            for kod, df in _parca_indir(eksik[i:i + boy], donem).items():
                if kod not in out or df.index[-1] >= out[kod].index[-1]:
                    out[kod] = df
            if PIYASA not in out:
                break
    if PIYASA not in out:
        raise VeriHatasi("Yahoo Finance'ten veri alınamadı. İnternet bağlantını kontrol edip birkaç dakika sonra yeniden dene.")
    return out


def bilanco_tarihi(kod: str, gun: pd.Timestamp) -> dict | None:
    """`gun` ya da sonrasındaki ilk bilanço: {"tarih": New York günü, "tahmini": bool}; alınamazsa None.

    Yahoo tarihi kesinleşmemişse iki günlük bir aralık verir; erken olan alınır.
    """
    try:
        ham = _yfinance().Ticker(kod).get_info()
        anlar = [ham.get(a) for a in ("earningsTimestampStart", "earningsTimestamp", "earningsTimestampEnd")]
        gunler = [pd.Timestamp(a, unit="s", tz="UTC").tz_convert("America/New_York").tz_localize(None).normalize()
                  for a in anlar if a]
    except Exception:  # ağ hatası ya da beklenmeyen biçim: tarih "bilinmiyor" sayılır, tarama durmaz
        return None
    ilk = min((g for g in gunler if g >= gun), default=None)
    return None if ilk is None else {"tarih": ilk, "tahmini": bool(ham.get("isEarningsDateEstimate"))}
