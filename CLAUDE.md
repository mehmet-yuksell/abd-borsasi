# ABD Kısa Vade Alım Paneli

Mehmet'in S&P 500 tarama projesi: hisse toparlanmadan önce, geri çekilmenin dibine yakın alım adayı bulur ve
skorunu geçmiş sonucuyla birlikte gösterir. Arayüz, yorumlar ve konuşma dili Türkçe. BIST için kardeş proje:
`..\analiz` (tasarım, takip listesi ve karne kodu oradan örnek alınabilir; o klasörde değişiklik yapma).
Canlı panel: https://abd-borsas.streamlit.app/ (`main`'e gelen kodu kendiliğinden yayınlar).

## Yapı
Gece işi (GitHub Actions) tarar ve sonucu `veri` dalına yazar; panel yalnızca okur. Hesap modülleri arayüzü bilmez.

- `skor.py`: kural, skor, süzgeç, geçmiş sonuç tablosu (`GECMIS`). Projenin kalbi.
- `veri.py`: S&P 500 listesi (`data/sp500.csv`, Aralık 2026), Yahoo'dan düzeltilmiş fiyatlar, bilanço tarihi.
- `takvim.py`: NYSE işlem günleri ve "şu an hangi günün verisi olmalı". Beklenmedik kapanış `EK_KAPALI`'ya eklenir.
- `tara.py`: `tara()` ve terminal taraması. `gece.py`: gece işi (`.github/workflows/gece.yml` çalıştırır).
- `karne.py`: canlı karne, işlem sonucu, kıyas. `depo.py`: `son.json`'un iki ucu (yaz/oku), yedekli okuma.
- `takip.py`: takip listesi modeli ve "bekle / çık" kararı.
- `app.py`: başlık, menü, uyarı; içerik `sayfalar/`. `ui/`: HTML bileşenleri (`parca.py`), CSS, Türkçe biçimler
  (`bicim.py`), tarayıcı köprüsü (`tarayici.py`: bağlantı tıklaması, arama listesi, localStorage), grafik.
- `gecmis_test.py`: `GECMIS` tablosunu üreten sınama. `tests/`: internete çıkmaz.

## Komutlar
Python 3.14 kullan (3.15 ile streamlit 1.65 kurulmuyor: pyarrow<26 istiyor, 3.15 paketi 26'dan başlıyor).
`python tara.py` · `streamlit run app.py` · `pytest -q` · `python gecmis_test.py` (ilk seferde ~240 MB indirir)

Yerel deneme: `python gece.py KLASOR` gerçek veriyle `KLASOR/son.json` üretir; `ABD_VERI` ortam değişkeni bu dosyayı
gösterirse panel onu okur. `son.json` biçimi değişirse `depo.SEMA` artar; push'tan sonra gece işi seans dışında
`yenile` seçeneğiyle elle çalıştırılmalı, yoksa panel eski biçimi okumaz.
Görünümü 390 ve 1440 px'te tarayıcıda kontrol et (`requirements-dev.txt`); seçiciler Streamlit 1.65'e göredir.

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
- Kötü yıllar: 2008, 2011, 2018, 2022 (işlem başına ortalama eksi). En kötü tek işlem 2021-2026'da -%24,
  2005-2020'de -%41.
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
6. Karneye yalnızca satır eklenir. `veri` dalını elle değiştirme, kaçan günü doldurma. Kapanış kesinleşmeden ya da
   ertesi açılıştan sonra kayıt yapılmaz.
7. Kapanışın kesin olup olmadığı fiyatın İSTENDİĞİ ana göre ölçülür (`tara.kesin_mi`), gösterildiği ana göre değil.

## Bilinen konular
- `skor.acik_islem`, 10. günde "yarın açılışta sat" der; sınanan kural 10. günün KAPANIŞINDA satar. Panel bunu
  "10. gün doldu" diye ayrı gösterir, karne kuralın kendisini uygular.
- Yahoo her hissenin son gününü ilk istekte vermeyebilir; `veri.indir` eksikleri yeniden ister. 24.12.2026 taramasında
  503 hisseden 500'ü kullanılabildi (gece işinin alt sınırı 480).
- Canlıda panel, Streamlit'in dış sayfasındaki bir iç çerçevede çalışır; adres ve geçmiş ikisinde ayrı tutulur. Geri tuşu
  hisse değişimi başına iki basış isteyebilir, bağlantıyla açılan hissede adres seyrek olarak `?kod=` olmadan kalır.
  Yerelde görünmez: adresle ilgili değişikliği canlıda da dene.
- Push'tan sonra canlıda sayfalar yenilenir ama içe aktarılan modüller (`ui/`, `skor.py`, `takvim.py` gibi) bellekte eski
  kalabilir. Modül değiştiyse sonucu canlıda dene; görünmüyorsa paneldeki Manage app > ⋮ > Reboot app.
- Aramayı Streamlit sıralar; tek harfli A, D, F, L kodları ilk sıralarda çıkmaz, şirket adıyla bulunur.
- `data/sp500.csv` elle güncellenir; endekse giren ve çıkan şirketler kendiliğinden gelmez.
