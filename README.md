# ABD Kısa Vade Alım Paneli

S&P 500'de uzun vadeli trendi yukarı olup kısa sürede sert geri çekilen hisseleri bulur, 0-100 skor verir ve bu
skorun geçmişte ne yaptığını gösterir.

| Skor | 2021-2026 işlem | Kârla kapanan | İşlem başına ort. net |
|---|---|---|---|
| 40-50 | 7.591 | %63,5 | +%0,27 |
| 50-60 | 4.292 | %64,4 | +%0,42 |
| **60-75 (aday)** | 3.256 | %66,8 | +%0,69 |
| **75-100 (güçlü)** | 1.006 | %69,1 | +%0,92 |
| Rastgele hisse | 748.097 | %56,2 | -%0,03 |

Kural 2005-2020'de seçildi, 2021-2026'da bir kez sınandı. Maliyet gidiş-dönüş %0,2 sayıldı.

**Sınırlar:** Her üç işlemden biri zararla kapanır. 10 hisselik portföy olarak 2021-2026'da yılda ~%7,5 getirdi;
aynı dönemde S&P 500'ü (SPY) alıp tutmak %13,9 getirdi. Maliyet %0,5'e çıkarsa kazancın çoğu gider.

## Kurulum (VS Code terminali)

Python 3.14 gerekir; Streamlit 1.65 henüz Python 3.15 ile kurulmuyor (pyarrow sürüm sınırı).

```powershell
py -3.14 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python tara.py
streamlit run app.py
```

ABD kapanışından sonra çalıştırın (Türkiye saatiyle gece ya da ertesi sabah).

*Yatırım tavsiyesi değildir. Veriler Yahoo Finance'ten gecikmeli gelir.*
