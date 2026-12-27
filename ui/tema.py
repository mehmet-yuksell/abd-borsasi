"""Tasarım renkleri: CSS (ui/stil.py) ve Plotly (ui/grafik.py) aynı kaynağı kullanır; ..\\analiz ile ortak.

.streamlit/config.toml'daki tema renkleri bunlarla aynı tutulmalıdır (yerleşik öğeler onu kullanır).
Metin renklerinin kart zemini (#161A25) üstünde kontrastı en az 5,5:1'dir.
"""

YAZI = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"

ZEMIN = "#0B0E14"
KART = "#161A25"
KART_2 = "#1E2330"
CIZGI = "#262C3A"
CIZGI_GUCLU = "#343B4D"
IZGARA = "#1C212C"

METIN = "#E8EAF0"
METIN_2 = "#A3AAB8"
METIN_3 = "#8A92A3"

# Fiyat yönü: renge ek olarak her zaman ▲/▼ ve +/− da yazılır
ARTI = "#16C784"
EKSI = "#EA3943"            # yalnızca mum ve çubuk gibi işaretlerde
EKSI_METIN = "#F0616A"      # metinde kontrast için
UYARI = "#F0B429"

VURGU = "#2F6FEB"
VURGU_METIN = "#6EA8FE"

# Grafik çizgileri: renk körlüğü ayrımı ve koyu zemin kontrastı denetlendi
SMA5 = "#C98500"
SMA200 = "#9085E9"
