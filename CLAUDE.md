# ABD Kısa Vade Alım Paneli

Mehmet'in S&P 500 tarama projesi: hisse toparlanmadan önce, geri çekilmenin dibine yakın alım adayı bulur ve
skorunu geçmiş sonucuyla birlikte gösterir. Arayüz, yorumlar ve konuşma dili Türkçe. BIST için kardeş proje:
`..\analiz` (tasarım, takip listesi ve karne kodu oradan örnek alınabilir; o klasörde değişiklik yapma).

## Dosyalar
- `skor.py`: kural, skor, süzgeç, geçmiş sonuç tablosu (`GECMIS`). Projenin kalbi.
- `veri.py`: S&P 500 listesi (`data/sp500.csv`, Aralık 2026) ve Yahoo'dan düzeltilmiş fiyatlar.
- `tara.py`: terminal taraması. `app.py`: Streamlit paneli (aynı `tara()` işlevini kullanır).
- `gecmis_test.py`: `GECMIS` tablosunu üreten sınama. `tests/`: birim testleri.

## Komutlar
Python 3.14 kullan (3.15 ile streamlit 1.65 kurulmuyor: pyarrow<26 istiyor, 3.15 paketi 26'dan başlıyor).
`python tara.py` · `streamlit run app.py` · `pytest -q` · `python gecmis_test.py` (ilk seferde ~240 MB indirir)

## Kural (sürüm 1)
Süzgeç: kapanış 200 günlük ortalamanın en az %5 üstünde, açılış boşluğu > -%4, günlük düşüş < 3,5 standart sapma.
Skor 0-100: RSI(2) 20, 5 günlük düşüş/ATR 20, SPY'nin 5 günlük düşüşü 20, Bollinger konumu 16, kapanışın gün
içindeki yeri 12, 5 günlük düşüş 12. Skor 60+ aday, 75+ güçlü. Alış ertesi açılış; kapanış > 5 günlük ortalama
olunca ertesi açılışta, en geç 10. günde satış.

## Bilinen sonuçlar (işlem maliyeti %0,2)
- 2021-2026 sınavı, skor 60+: 4.262 işlem, %67,4 kârlı, ort. +%0,75, ort. 4,6 gün. Aynı günlerde rastgele üye
  hisse %63,1; tüm günlerde %56,2. Kuralın hisse seçimindeki payı işlem başına ~+%0,34.
- 10 hisselik portföy 2021-2026: yılda ~%7,5, en büyük düşüş -%16, paranın ortalama %28'i hissede.
  Aynı dönemde SPY al-tut yılda %13,9, en büyük düşüş -%25. Sistem SPY'yi GEÇMİYOR.
- Maliyet %0,5 olursa portföyün yıllık getirisi ~%2'ye iner.
- Kötü yıllar: 2008, 2011, 2018, 2022 (işlem başına ortalama eksi). En kötü tek işlem 2021-2026'da -%24.
- %5, %8, %12 sabit stop 2005-2020'de getiriyi düşürdü.
- Denenip rastgeleyi geçemeyenler: Bluetsman EMA 13/34 kesişimi, Bollinger sıkışması, birikim, MACD dönüşü,
  RSI 30 dönüşü, hacimli kırılım. Gradyan artırma modeli de basit skordan daha tutarsızdı.

## Değişmez ilkeler
1. 2021-2026 sonucuna bakarak kural, ağırlık ya da eşik DEĞİŞTİRME. Yeni fikir 2005-2020'de denenir. O yıllar
   artık bir kez görüldüğü için yeni kuralın gerçek kanıtı canlı kayıttır.
2. Kural değişirse `KURAL_SURUMU` artar, `GECMIS` `gecmis_test.py` ile yeniden üretilir.
3. Skor yalnızca o günün kapanışına kadarki veriyi kullanır; alış ertesi açılıştır.
4. Geçmişi bugünün S&P 500 listesiyle test etme: batan ve çıkan şirketler silinmiş olur, sonuç şişer.
5. Arayüzde "kesin yükselir" gibi ifade kullanma; oran her zaman örnek sayısı ve zarar ihtimaliyle verilir.

## Sıradaki işler (sırayla, birer birer; her birinden sonra Mehmet'e göster)
1. Yahoo verisiyle ilk gerçek çalıştırma: `python tara.py`. Bu kod yalnız kayıtlı veriyle denendi.
2. Canlı karne: her akşam adayları değiştirilemez bir CSV'ye ekle (`..\analiz\karne.py` ve GitHub Actions örneği).
3. Aday kartlarında "bilanço yakın" uyarısı (yfinance bilanço tarihi).
4. Hisse detay grafiği, takip listesi.
5. Streamlit Cloud'a yayın.
