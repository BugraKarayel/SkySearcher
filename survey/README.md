# Kepler'in soğuk yıldızlarında büyük tarama

[English](README.en.md) | **Türkçe**

Kepler'in gözlediği 4.200 K altındaki 5.496 cücenin tamamı SkySearcher ile tarandı. Aranan şey, yıldızından
Dünya'nın aldığı ışığın 0,15-2,5 katını alan, 4 Dünya yarıçapından küçük gezegenler.

**Sonuç: kesin yeni bir gezegen çıkmadı.** Bilinen küçük gezegen ve adayların 39'undan 35'i bulundu. Katalogda
olmayan 4 sinyal öne çıkıyor, ama o puanda yalnızca gürültüden de yaklaşık 2 sinyal bekleniyor. Bunlar doğrulanmış
gezegen değil, başka bir veriyle bakılmaya değer zayıf sinyaller.

## Sayılarla

| | |
|---|---|
| Listedeki yıldız | 5.496 |
| Eğrisi inen | 5.495 (2439250'nin arşivde verisi yok) |
| Aranabilen | 5.339 (kalan 156'sında üç transite yetecek kadar uzun gözlem yok) |
| Puanı 9,2'yi geçen sinyal | 133 (125 yıldızda) |
| Bilinen gezegen / aday / sahte | 29 / 8 / 3 |
| İncelemede elenen | 24 |
| Gürültüden ayırt edilemeyen zayıf sinyal | 65 |
| Öne çıkan yeni sinyal | 4 |

## Öne çıkan dört sinyal

| KIC | Periyot (gün) | Yarıçap | Işık | Transit | Sinyal/gürültü | Puan | Yıldızda şansa çıkma olasılığı |
|---|---|---|---|---|---|---|---|
| 4172805 | 46,69 | 1,17 | 1,07 | 22 | 6,8 | 11,1 | 0,00025 |
| 6803555 | 92,76 | 1,27 | 0,29 | 15 | 6,9 | 11,4 | 0,0001 |
| 3966801 | 118,20 | 1,00 | 0,30 | 9 | 6,8 | 11,2 | 0,005 |
| 1720670 | 210,01 | 1,75 | 0,19 | 6 | 7,0 | 11,1 | 0,0004 |

Yarıçap ve ışık Dünya = 1. Son sütun, o yıldızın karıştırılmış eğrilerinde aynı puanın ne sıklıkta aşıldığı
(ilk ikisinde 40.000, diğerlerinde en çok 5.000 deneme).
5.339 yıldız tarandığı için bu olasılığın yeni bir gezegen saymaya yetmesi, yaklaşık 0,00001'in altına inmesini
gerektirir. Hiçbiri bunu sağlamıyor.

Hiçbirinde Kepler'in kendi taraması sinyal bildirmemişti. Bunun olası nedeni, hepsinin Kepler'in 7,1'lik
sinyal/gürültü eşiğinin altında kalması.

- **KIC 4172805** (KOI-4427). Yıldızda 147,7 günlük bilinen bir gezegen adayı var. Bilinen gezegeni olan bir yıldızda
  ikinci bir gezegen beklemek daha makul. Taranan 174 gezegenli veya adaylı yıldızda bu olasılıkla şansa beklenen sinyal
  sayısı yaklaşık 0,04. Bu gruba sonuçları gördükten sonra bakıldığı için bu kanıt değil, ama dördünün en ilginci bu.
- **KIC 3966801** (Kepler-577). Yıldızda 25,7 günlük doğrulanmış bir gezegen var. O gezegenin transitleri geniş payla
  silindiğinde de sinyal aynı kalıyor. Ancak yıldızın karıştırılmış eğrileri bu puanı 200'de 1 geçiyor.
- **KIC 6803555.** En yüksek puanlısı, ama çukur beklenen transit süresinin yalnızca %42'si.
- **KIC 1720670.** Yaşanabilir bölgenin soğuk sınırının biraz dışında. Kararan kaynak hedeften 1 yay saniyesi kaymış
  görünüyor. Bu, eleme sınırının altında ama temiz de değil.

Dördünün de çukuru ortadan geçen bir transitin %42-55'i kadar sürüyor. Rastgele yönlü bir yörüngede bu kadar kısası
altıda bir ihtimal. Dördünün birden kısa çıkması, bir kısmının gürültü olduğunu düşündürüyor.

![KIC 4172805](figures/KIC4172805.tr.png)
![KIC 6803555](figures/KIC6803555.tr.png)
![KIC 3966801](figures/KIC3966801.tr.png)
![KIC 1720670](figures/KIC1720670.tr.png)

## Gürültüden ne kadar sinyal beklenir?

![Yanlış alarmlar](figures/false_alarms.tr.png)

Aynı tarama, içinde gezegen sinyali olamayacak iki tür eğride de çalıştırıldı:

- **Karıştırılmış:** eğrinin parçaları yer değiştirir. Haftalar boyu düzenli tekrar eden sinyal bozulur, gürültü kalır.
- **Ters çevrilmiş:** çukurlar tepe olur, yani gerçek transit çukur olarak görünmez. Yıldızın kendi periyodik değişimi
  yerinde kalır.

| Puan eşiği | Katalogda olmayan | Elemeden sonra kalan | Ters çevrilmiş | Karıştırılmış |
|---|---|---|---|---|
| 9,2 | 92 | 69 | 77 | 79 |
| 10 | 17 | 11 | 18 | 15,8 |
| 11 | 7 | 4 | 1 | 2,4 |
| 11,5 | 1 | 0 | 0 | 0,6 |

9,2 ile 10 arasındaki sinyallerin sayısı gürültüden beklenenle aynı. Bu yüzden listedeki 65 zayıf sinyalin
neredeyse tamamı büyük olasılıkla gürültü. 9,2 eşiği `dev` yıldızlarında %1 yanlış alarma göre seçilmişti,
bütün yıldızlarda oran yaklaşık %1,5 çıktı. "Öne çıkan" sayılmak için gürültüden beklenen sayı en çok 2 olmalı.

## Bir sinyal neden elendi?

| Neden | Sinyal |
|---|---|
| Sinyal tek bir çukura dayanıyor | 13 |
| Kararan yıldız hedef değil | 8 |
| Temizlik ayarı değişince zayıflıyor | 2 |
| Üçten az transit | 1 |

En yüksek puanlı yeni sinyal bu elemede düştü: **KIC 7269798**, 21,44 gün, puan 12,8. Piksel görüntüleri kaybolan
ışığın hedefte değil, yaklaşık 2 yay saniyesi yanında olduğunu gösteriyor. Sinyal gerçek (piksellerde
sinyal/gürültü 16, aynı ölçüm yörüngenin başka anlarında en çok 3), ama kaynağı büyük olasılıkla arkadaki bir
çift yıldız. 3545291 de benzer durumda: kaynak 3,6 yay saniyesi uzakta.

### Piksel yoklaması güvenilir mi?

Soğuk yıldızlardaki bilinenlerle sınandı. Yandaki bir yıldızdan geldiği bilinen 14 sahte sinyalin 11'ini yakaladı,
rastgele seçilen 59 gerçek gezegen ve adayın hiçbirini elemedi. Kaçırdığı üçünde kaynak hedefe 1,4 yay saniyesinden yakındı. Kepler'in bir pikseli 4 yay saniyesi.

## Tarama neleri kaçırır?

![Bulma oranı](figures/sensitivity.tr.png)

Aranabilen her yıldıza bir yapay gezegen eklendi (0,7-1,7 Dünya yarıçapı, yaşanabilir bölgede). %41'i bulundu.
Dünya boyutundakilerde (0,8-1,25) oran %35. Sınırı sinyalin gücü çiziyor: sinyal/gürültüsü 10'un üstündekilerin
%94'ü, 7-10 arasındakilerin %70'i, 5-7 arasındakilerin %26'sı bulundu.

Buradan, taranan yıldızlarda Dünya benzeri gezegen olmadığı sonucu çıkmaz. Gezegenlerin çoğu yıldızının önünden
bizim göreceğimiz biçimde geçmez, geçenlerin de yarısından fazlası bu gürültüde kaybolur.

![Gezegenler](figures/planets.tr.png)

Bilinen gezegenlerde: arama aralığında, 4 Dünya yarıçapından küçük 39 gezegen ve adayın 35'i bulundu. Kaçanlar
Kepler-159 c, K05387.01, K05879.01 ve K08012.01. Algoritmayı ayarlarken kullanılan yıldızlar çıkarılınca oran 28'de 24.

## Sınırlar

- Yıldız yarıçapları Kepler DR25 kataloğundan. Yarıçap yanlışsa gezegenin yarıçapı ve aldığı ışık da değişir.
- Sinyaller aynı Kepler verisiyle elendi ve değerlendirildi. Doğrulamak için bağımsız gözlem gerekir.
- Hedefe 2 yay saniyesinden yakın bir çift yıldız, piksel yoklamasından kaçabilir.
- 577 yıldız daha önce algoritmanın ayarında veya sınavında kullanılmıştı.
- İki eleme kuralı, taramanın ilk sonuçları görüldükten sonra değiştirildi. Uzun transitlerin kısa temizlik penceresinde
  zayıflaması artık eleme nedeni değil, çünkü bilinen Kepler-440 b eleniyordu. Piksel yoklaması da 3 sigmaya ek olarak
  en az 2 yay saniyesi uzaklık istiyor. İkinci kural olmasaydı KIC 1720670 elenirdi.

## Dosyalar

| Dosya | İçerik |
|---|---|
| `candidates.csv` | Eşiği geçen 133 sinyal, ölçümler, katalogdaki karşılığı, karar ve eleme nedeni |
| `stars.csv` | 5.496 yıldız: veri miktarı, gürültü, en yüksek puan |
| `summary.json` | Bu sayfadaki sayılar |

`candidates.csv` içindeki zamanlar BKJD (BJD - 2454833), süreler gün, derinlik milyonda bir.

## Yeniden üretmek

```
python -m skysearcher.build
python -m skysearcher.survey     yaklaşık 28 GB indirir, diskte 2 GB tutar; 4 çekirdekte yaklaşık 45 dakika
python -m skysearcher.vet        katalog karşılaştırması ve yoklamalar, yaklaşık 50 dakika
python -m skysearcher.publish    tablolar
python -m skysearcher.figures    grafikler
```

Bütün komutlar yarıda kesilirse yeniden çalıştırılabilir, `survey` kaldığı yerden sürer.
