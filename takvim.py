"""NYSE işlem günleri: tatiller, açılış ve kapanış anları, "şu an hangi günün verisi olmalı" sorusu.

Günler saat dilimsiz gece yarısı pd.Timestamp, anlar New York saat dilimli pd.Timestamp'tır.
Kaynak: nyse.com/markets/hours-calendars (2027-2029 tablosu tests/test_takvim.py'de). Tatiller kuraldan hesaplanır;
önceden bilinemeyen kapanışlar (yas günü, kasırga) EK_KAPALI'ya elle eklenir.
"""

from functools import lru_cache

import pandas as pd
from pandas.tseries.holiday import (
    AbstractHolidayCalendar,
    GoodFriday,
    Holiday,
    USLaborDay,
    USMartinLutherKingJr,
    USMemorialDay,
    USPresidentsDay,
    USThanksgivingDay,
    nearest_workday,
    sunday_to_monday,
)

NY, TR = "America/New_York", "Europe/Istanbul"
ACILIS = pd.Timedelta(hours=9, minutes=30)
KAPANIS_KESIN = pd.Timedelta(hours=16, minutes=15)   # tara.kesin_mi ile aynı eşik
VERI_SON = pd.Timedelta(hours=20, minutes=30)        # gece işinin ikinci denemesi (23:30 UTC) + gecikme payı

EK_KAPALI = ["2004-06-11", "2007-01-02", "2012-10-29", "2012-10-30", "2018-12-05", "2025-01-09"]


class _Nyse(AbstractHolidayCalendar):
    rules = [
        Holiday("Yılbaşı", month=1, day=1, observance=sunday_to_monday),   # cumartesiye denk gelirse tatil olmaz
        USMartinLutherKingJr, USPresidentsDay, GoodFriday, USMemorialDay,
        Holiday("Juneteenth", month=6, day=19, start_date="2022-01-01", observance=nearest_workday),
        Holiday("Bağımsızlık Günü", month=7, day=4, observance=nearest_workday),
        USLaborDay, USThanksgivingDay,
        Holiday("Noel", month=12, day=25, observance=nearest_workday),
    ]


@lru_cache(maxsize=1)
def _gunler() -> pd.DatetimeIndex:
    bas, bit = pd.Timestamp("2002-01-01"), pd.Timestamp("2045-12-31")
    return pd.bdate_range(bas, bit).difference(_Nyse().holidays(bas, bit)).difference(pd.DatetimeIndex(EK_KAPALI))


def simdi() -> pd.Timestamp:
    return pd.Timestamp.now(tz=NY)


def islem_gunu(gun: pd.Timestamp) -> bool:
    return pd.Timestamp(gun) in _gunler()


def aralik(ilk: pd.Timestamp, son: pd.Timestamp) -> pd.DatetimeIndex:
    """İki gün arasındaki işlem günleri (ikisi de dahil)."""
    g = _gunler()
    return g[(g >= pd.Timestamp(ilk)) & (g <= pd.Timestamp(son))]


def sonraki(gun: pd.Timestamp) -> pd.Timestamp:
    """`gun`den sonraki ilk işlem günü."""
    g = _gunler()
    return g[g.searchsorted(pd.Timestamp(gun), side="right")]


def onceki(gun: pd.Timestamp) -> pd.Timestamp:
    """`gun`den önceki son işlem günü."""
    g = _gunler()
    return g[g.searchsorted(pd.Timestamp(gun), side="left") - 1]


def ileri(gun: pd.Timestamp, n: int) -> pd.Timestamp:
    """`gun`den sonraki n. işlem günü."""
    g = _gunler()
    return g[g.searchsorted(pd.Timestamp(gun), side="right") + n - 1]


def fark(ilk: pd.Timestamp, son: pd.Timestamp) -> int:
    """`ilk`ten sonra, `son` dahil kaç işlem günü var (aynı gün: 0)."""
    g = _gunler()
    return int(g.searchsorted(pd.Timestamp(son), side="right") - g.searchsorted(pd.Timestamp(ilk), side="right"))


def acilis(gun: pd.Timestamp) -> pd.Timestamp:
    """O işlem gününün açılış anı."""
    return _an(gun, ACILIS)


def _an(gun: pd.Timestamp, saat: pd.Timedelta) -> pd.Timestamp:
    # Saat, yerel saate eklenip sonra saat dilimi verilir: yaz saati geçişlerinde de duvar saati doğru kalır
    return (pd.Timestamp(gun).normalize() + saat).tz_localize(NY)


def _gecen(an: pd.Timestamp, saat: pd.Timedelta) -> pd.Timestamp:
    """Günlük `saat`i geçmiş son işlem günü."""
    an = an.tz_convert(NY)
    bugun = an.tz_localize(None).normalize()
    return bugun if islem_gunu(bugun) and an >= _an(bugun, saat) else onceki(bugun)


def son_kapanan(an: pd.Timestamp) -> pd.Timestamp:
    """Kapanışı kesinleşmiş son işlem günü."""
    return _gecen(an, KAPANIS_KESIN)


def beklenen_veri(an: pd.Timestamp) -> pd.Timestamp:
    """Panelde şu an görünmesi gereken son gün. Gece işi bitene kadar bir önceki gün beklenir."""
    return _gecen(an, VERI_SON)
