"""NYSE takvimi: resmî tatil tablosu, beklenen veri günü, açılış saati."""

import pandas as pd
import pytest
from conftest import ny

import takvim

# nyse.com/markets/hours-calendars, 27.12.2026'da okundu (4 Temmuz: sayfadaki "Tuesday, July 5" 2028'de 4 Temmuz salıdır)
RESMI_TATIL = {
    2026: ["01-01", "01-19", "02-16", "04-03", "05-25", "06-19", "07-03", "09-07", "11-26", "12-25"],
    2027: ["01-01", "01-18", "02-15", "03-26", "05-31", "06-18", "07-05", "09-06", "11-25", "12-24"],
    2028: ["01-17", "02-21", "04-14", "05-29", "06-19", "07-04", "09-04", "11-23", "12-25"],
    2029: ["01-01", "01-15", "02-19", "03-30", "05-28", "06-19", "07-04", "09-03", "11-22", "12-25"],
}


@pytest.mark.parametrize("yil", RESMI_TATIL)
def test_resmi_nyse_tatilleri(yil):
    hafta_ici = pd.bdate_range(f"{yil}-01-01", f"{yil}-12-31")
    kapali = hafta_ici.difference(takvim.aralik(f"{yil}-01-01", f"{yil}-12-31"))
    assert [f"{g:%m-%d}" for g in kapali] == RESMI_TATIL[yil]


def test_onceki_sonraki_fark():
    per, pzt = pd.Timestamp("2026-12-24"), pd.Timestamp("2026-12-28")
    assert takvim.sonraki(per) == pzt and takvim.onceki(pzt) == per          # Noel ve hafta sonu atlanır
    assert takvim.sonraki(pd.Timestamp("2026-12-26")) == pzt                  # işlem günü olmayan günden de çalışır
    assert takvim.fark(per, per) == 0 and takvim.fark(per, pzt) == 1 and takvim.fark(per, pd.Timestamp("2027-01-04")) == 5


@pytest.mark.parametrize("an, kapanan, beklenen", [
    ("2026-12-24 14:00", "2026-12-23", "2026-12-23"),   # yarım gün kapandı ama 16:15'e kadar kesin sayılmaz
    ("2026-12-24 16:20", "2026-12-24", "2026-12-23"),   # kesin, ama gece işi daha çalışmadı: panel eski sayılmaz
    ("2026-12-24 20:30", "2026-12-24", "2026-12-24"),   # iki deneme de bitti: veri artık gelmiş olmalı
    ("2026-12-25 21:00", "2026-12-24", "2026-12-24"),   # Noel
    ("2026-12-27 12:00", "2026-12-24", "2026-12-24"),   # pazar
    ("2026-12-28 09:00", "2026-12-24", "2026-12-24"),
    ("2026-12-28 21:00", "2026-12-28", "2026-12-28"),
])
def test_beklenen_gun(an, kapanan, beklenen):
    assert takvim.son_kapanan(ny(an)) == pd.Timestamp(kapanan)
    assert takvim.beklenen_veri(ny(an)) == pd.Timestamp(beklenen)


def test_gun_new_yorka_gore_belirlenir():
    # Türkiye'de 25 Aralık 04:00, New York'ta hâlâ 24 Aralık 20:00
    assert takvim.son_kapanan(pd.Timestamp("2026-12-25 04:00", tz=takvim.TR)) == pd.Timestamp("2026-12-24")


def test_acilis_saati_yaz_ve_kis():
    kis, yaz = (takvim.acilis(pd.Timestamp(g)).tz_convert(takvim.TR) for g in ("2026-12-28", "2026-07-06"))
    assert f"{kis:%H:%M}" == "17:30" and f"{yaz:%H:%M}" == "16:30"
