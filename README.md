# ABD Kısa Vade Alım Paneli

**[▶ Canlı panel](https://abd-borsas.streamlit.app/)** (12 saat kullanılmadıysa uykuya geçer; uyanması biraz sürer)

S&P 500'de uzun vadeli yönü yukarı olup birkaç günde sert geri çekilen hisseleri bulur, 0-100 skor verir ve aynı
skorun geçmişte ne yaptığını zarar oranıyla birlikte gösterir.

> Yatırım tavsiyesi değildir. Fiyatlar Yahoo Finance'ten gelir; gecikmeli ya da hatalı olabilir.

## Geçmişte ne oldu?

2021-2026, işlem başına %0,2 maliyet (alış + satış):

| Skor | İşlem | Kârla kapanan | Zararla kapanan | Ortalama net |
|---|---|---|---|---|
| 40-50 | 7.591 | %63,5 | %36,5 | +%0,27 |
| 50-60 | 4.292 | %64,4 | %35,6 | +%0,42 |
| **60-75 (aday)** | 3.256 | %66,8 | %33,2 | +%0,69 |
| **75-100 (güçlü aday)** | 1.006 | %69,1 | %30,9 | +%0,92 |
| Aday çıkan günlerde tüm hisseler | 273.890 | %63,1 | %36,9 | +%0,41 |
| Tüm günlerde tüm hisseler | 748.097 | %56,2 | %43,8 | −%0,03 |

Kural 2005-2020'ye bakılarak seçildi, 2021-2026'da bir kez sınandı. Endeksten çıkan ve batan şirketler de hesaba
katıldı. "Aday çıkan günlerde" satırında her gün, o günün aday sayısı kadar ağırlık taşır.

**Sınırlar**

- **S&P 500 fonunu (SPY) alıp tutmayı geçmedi.** 10 hisselik portföy olarak 2021-2026'da yılda ~%7,5 getirdi; aynı
  dönemde SPY %13,9 getirdi. En büyük düşüşü daha küçüktü (−%16'ya karşı −%25).
- Yaklaşık her üç işlemden biri zararla kapandı. Tek işlemde en büyük kayıp 2021-2026'da %24, 2005-2020'de %41 oldu.
- Kazancın çoğu piyasanın toparlanmasından gelir. Hisse seçiminin payı işlem başına yaklaşık %0,34'tür.
- Maliyet %0,5'e çıkarsa portföyün yıllık getirisi ~%2'ye iner.

## Kural

1. Kapanış, 200 günlük ortalamanın en az %5 üstünde. Açılışta %4 ya da daha fazla boşlukla düşen ve bir günde olağan
   dışı düşen hisse elenir.
2. Skor günün kapanışıyla hesaplanır: 2 günlük RSI, 5 günlük düşüş, Bollinger konumu, kapanışın gün içindeki yeri ve
   SPY'nin 5 günlük düşüşü. 60 ve üstü adaydır.
3. Alış ertesi işlem gününün açılışındadır.
4. Kapanış 5 günlük ortalamanın üstüne çıkınca ertesi açılışta, olmazsa 10. işlem gününün kapanışında satılır.

## Ekranlar

- **Bugün:** alım adayları, açık işlemler, çıkış günü gelenler, yaklaşanlar (skor 40-60).
- **Hisse Detay:** mum grafiği, ortalamalar, kuralın geçmiş alış/çıkışları, skorun altı bileşeni, süzgeçler.
- **Takip Listem:** yalnızca senin tarayıcında saklanır; kâr/zarar ve kurala göre "bekle / çık".
- **Canlı Karne:** her akşam yazılan adaylar, sonuçları ve aynı günlerde tüm hisselerin sonucu.
- **Nasıl Çalışır:** kural, geçmiş tablo (kendi maliyetinle) ve sınırlar.

## Nasıl çalışıyor?

```
GitHub Actions                       "veri" dalı                Streamlit
hafta içi 21:45 ve 23:30 UTC   ->    son.json, karne*.csv  ->   app.py
gece.py: fiyat, tarama, karne                                   okur ve gösterir
```

İkinci çalışma ilkinin yedeğidir; gün yazıldıysa hiçbir şey değişmez. Kapanış kesinleşmediyse, son günü tam gelen
hisse 480'den azsa ya da ertesi seans başladıysa kayıt yapılmaz ve iş hatayla biter. Panel 500 hisseyi indirmez;
Yahoo'ya yalnızca Hisse Detay'da, seçilen hisse için gider.

**Canlı karne** geriye dönük doldurulmaz. Her adayın satırı alış anından önce yazılır, sonra değiştirilmez; kaçan gün
boşluk olarak görünür. Dosyalar `veri` dalındadır ve GitHub her değişikliğin tarihini saklar:

| Dosya | İçerik |
|---|---|
| `karne.csv` | O akşamın adayları: tarih, kod, skor, fiyat, kural sürümü. Aday yoksa "aday yok" |
| `karne_sonuc.csv` | Kapanan işlemlerin alışı, satışı ve net sonucu |
| `karne_kiyas.csv` | Aday çıkan günlerde tüm S&P 500 hisselerinin aynı çıkış kuralıyla sonucu |

## Kurulum

Python 3.14 gerekir; Streamlit 1.65 Python 3.15 ile kurulmuyor (pyarrow sürüm sınırı).

```powershell
py -3.14 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

| Komut | Ne yapar |
|---|---|
| `python tara.py` | Taramayı terminalde gösterir (1-2 dakika) |
| `streamlit run app.py` | Paneli açar; sonucu `veri` dalından okur |
| `pytest -q` | Testler; internete çıkmaz |
| `python gecmis_test.py` | Geçmiş tabloyu yeniden üretir; ilk seferde ~240 MB indirir |

`python tara.py`'yi ABD kapanışından sonra çalıştır (Türkiye saatiyle gece ya da ertesi sabah). Seans sürerken çıkan
sonuç ön sinyaldir.
