# SkySearcher TESS

[English](README.en.md) | **Türkçe**

Küçük ve soğuk yıldızların yaşanabilir bölgesinde ve hemen içinde Dünya boyutunda gezegen adayı arar. SkySearcher'ın [Kepler
için yazılan algoritmasının](../README.md), NASA'nın TESS teleskobunun ölçümlerine uyarlanmış sürümüdür.

Yöntem transit yöntemi: gezegen yıldızının önünden geçerken yıldızın ışığı çok az düşer. Düşüşün derinliği
gezegenin yarıçapını, tekrar süresi yörünge periyodunu verir. Gezegende yaşam olup olmadığını söylemez, bu
yüzden bulunan şeye "aday" denir.

## Sonuç

İki taramada toplam 16.842 yıldıza bakıldı. Bu bölüm ilk 5.650 yıldızı anlatır, [ikinci tarama](#ikinci-tarama-11192-yeni-yıldız) aşağıda. Taramalar 4 çekirdekli bir bulut makinesinde yapıldı. Arama, Dünya'nın aldığı ışığın 0,15 ile 6 katını alan
yörüngelere bakıyor (karşılaştırma: Venüs 1,9, Merkür 6,7). Bulunan her sinyale küçük bir [derin öğrenme ağı](#derin-öğrenme-ağı) bakıyor ve
gezegene mi, çift yıldıza mı, gürültüye mi benzediğini söylüyor.

- Sınırları 102 sinyal geçti. Bunların 40'ı bilinen gezegen, 8'i bilinen aday. İçlerinde yaşanabilir bölgedeki
  TOI-700 d ve e ile TOI-715 b de var. Arama bunların yerini önceden bilmiyordu.
- Ağ bilinen gezegenlerden yalnızca TOI-1231 b'yi yanlışlıkla eledi. Önceki sürümün elediği LHS 1140 c, TOI-789 c ve TOI-1266 c artık geçiyor.
- **TOI-2433.01.** NASA'nın aday listesinde periyodu boş. Arama periyodu 65,459 gün, yarıçapı 1,57 Dünya olarak buldu.
  2026'da yayımlanan bağımsız bir çalışma da 65,459 gün veriyor ([arXiv:2607.23781](https://arxiv.org/abs/2607.23781)).
- **Yeni bir gezegen kanıtlanmadı.** NASA listelerinde olmayan 53 sinyal var. Yalnızca gürültü olsaydı da yaklaşık 55 sinyal
  beklenirdi. İncelemeyi 22 sinyal geçti, puanı 11'in altındakiler büyük olasılıkla gürültü.
- **Son değişikliklerden sonra liste neredeyse aynı kaldı.** Bilinen gezegen ve adaylarda kazanç da kayıp da yok. İncelemeyi geçen zayıf sinyallere üçü eklendi,
  altısı çıktı. Hepsinin puanı 10,5'in altında.

Listelerde olmayan en dikkat çekici sinyaller. Hiçbiri doğrulanmış değil, yalnızca yeniden gözlenmeye değer. "Çift / gürültü" ağın iki cevabı: sıfır
kararsız, eksi değer gezegene benziyor.

| Yıldız | Periyot | Yarıçap | Aldığı ışık (Dünya = 1) | Transit | Puan | Çift / gürültü | Durumu |
|---|---|---|---|---|---|---|---|
| TIC 189017508 | 5,67 gün | 1,4 Dünya | 5,7, sıcak | 26 | 19,4 | -3,5 / -15,9 | En güçlüsü. Aynı sinyali Aralık 2026'da [Ronak Patel duyurdu](https://github.com/ronak14p/tic-189017508-super-earth-candidate). Işık yıldızın kendisinden azalıyor. Aramaya girmemiş 110. sektörde de beklenen anda görüldü |
| TIC 437259912 | 11,54 gün | 1,2 Dünya | 3,4, sıcak | 6 | 13,7 | -0,7 / -8,9 | [Claybrook'un listesinde](https://github.com/AClaybrook/tess-planet-candidates) de var. Işık yıldızın kendisinden azalıyor. Gaia'da konumu beklenenden biraz fazla oynuyor (RUWE 1,45), görünmeyen bir eşi olabilir |
| TIC 20305594 | 2,63 gün | 1,0 Dünya | 4,4, sıcak | 33 | 13,4 | -1,2 / -8,0 | Baktığımız öteki listelerde yok. Işık yıldızın kendisinden azalıyor, ama çukur bu yörünge için biraz uzun |
| TIC 286201103 (TOI-6008) | 7,22 gün | 0,9 Dünya | 2,5, sıcak | 31 | 12,9 | -2,6 / -8,8 | Bilinen bir gezegeni olan yıldızda. 13 ve 14 açı saniyesi ötedeki iki sönük yıldız dışlanamadı |
| TIC 27305542 | 6,43 gün | 1,5 Dünya | 1,9, sıcak | 7 | 12,3 | -1,5 / -5,8 | Işık yıldızın kendisinden azalıyor. Yıldız yalnızca iki sektör izlenmiş |
| TIC 153065527 (TOI-406) | 21,54 gün | 1,1 Dünya | 1,4, yaşanabilir bölgenin iç kenarı | 9 | 11,4 | -0,3 / -0,8 | Zayıf, ağ da kararsız. 5 açı saniyesi ötedeki sönük komşusu dışlanamadı. [2024'teki çalışma](https://arxiv.org/abs/2409.11083) üçüncü transit bulamamıştı. Sinyal başka aday listelerinde de var |

Işığın nereden azaldığı, transit sırasında kararan pikseller Gaia kataloğundaki komşularla karşılaştırılarak ölçüldü. Listedeki TIC 355815567 ve
TIC 417732194 de [başka](https://github.com/eumemic/exoplanets) [aramalarda](https://github.com/AClaybrook/tess-planet-candidates) duyuruldu.

![Üst üste bindirilmiş transitler](results/sekiller/transitler.png)

![Sinyallerin inceleme sonucu](results/sekiller/inceleme.png)

## İkinci tarama: 11.192 yeni yıldız

Aynı algoritma, hiçbir ayarı değiştirilmeden, daha önce taranmamış 11.192 soğuk cücede çalıştırıldı (`data/new`). Bunların 1.597'sinin 2 dakikalık ölçümü yok,
yalnızca tam kare görüntülerden çıkarılmış eğrisi var. Neyin aday sayılacağı sonuçlara bakılmadan yazıldı. **Yeni bir yaşanabilir gezegen bulunamadı.**

- Sınırları 121 sinyal geçti. Karıştırılmış, yani gezegensiz 3.000 eğrinin 30'u da geçiyor, bu yüzden yalnızca gürültüden yaklaşık 112 sinyal beklenir.
- Hızlı sınamalardan 61, 1.000'e varan karıştırmadan sonra 33 sinyal kaldı. En güçlüleri başka araştırmacılar bizden önce duyurmuş: 33'ün 10'u
  herkese açık aday listelerinde var. Arama bunları yerlerini bilmeden buldu, ama **keşif onlara ait**.
- Kalan 23 sinyalin 10'u için aramaya girmemiş yeterli QLP ölçümü var. Hiçbirinde beklenen çukur, rastgele anlardakinden ayrılmıyor. Ötekiler sınanamadı. Bu
  sinyallerin çoğu büyük olasılıkla gürültü.

Yaşanabilir bölgedeki iki güçlü sinyal. İkisi de doğrulanmamış aday ve bu boyda büyük olasılıkla kayalık değiller:

| Yıldız | Periyot | Yarıçap | Işık (Dünya = 1) | Transit | Puan | Bizden önce duyuran |
|---|---|---|---|---|---|---|
| TIC 38699429 | 11,72 gün | 2,8 Dünya | 0,66 | 36 | 36,6 | [Faschian, arXiv:2612.26493](https://arxiv.org/abs/2612.26493) ve başka listeler |
| TIC 230091879 | 133,11 gün | 2,1 Dünya | 0,36 | 7 | 13,3 | [Skydex kaydı](https://github.com/macrogrants/skydex/pull/1126), Aralık 2026 |

Daha sıcak olanların en güçlüsü TIC 32032816 (8,14 gün, 1,3 Dünya yarıçapı, 3,4 kat ışık). O da [Lastovka ve arkadaşlarının](https://arxiv.org/abs/2610.28518) aday
tablosunda var. TIC 434455902 (15,28 gün, 0,78 kat ışık) duyurulmamış ve umut verici görünüyordu, ama çukuru ne yeni QLP ölçümlerinde ne de ham görüntülerden
yaptığımız ölçümde çıktı.

**Eski sinyaller de yeni ölçümlerle sınandı.** Aramaya hiç girmemiş 110. sektörde TIC 189017508'in transitleri beklenen anlarda ve derinlikte görüldü: milyonda
1.605 ± 401, beklenen 1.626. İlk taramanın zayıf sinyallerinden TIC 43783348 ise görünmedi: 225 ± 332, beklenen 1.029.

Bütün sinyaller `results/new_vetted.csv` dosyasında. `reached` ve `scrambles`, kaç karıştırmanın kaçında aynı kanıta ulaşıldığını, `qlp_` sütunları QLP ölçümlerini,
`announced` sinyali daha önce duyuranı gösterir. Oranın %1'i aşacağı belirginleşince karıştırma durduruldu.

## Aramaya girmemiş sektörlerle sınama

`heldout.py`, iki taramada incelemeyi geçen 55 zayıf sinyali, aramanın hiç görmediği tam kare sektörlerinde sınar. 82-86. sektörlerin eğrileri NASA arşivinin
[kendisinde](https://archive.stsci.edu/hlsps/tess-spoc/) duruyor. 80 ve 81 ise ikinci taramanın dosya listesinde eksik kalmış. 55 yıldızın 15'inin böyle toplam 33 eğrisi var.
Kalan 40 sinyal sınanamadı.

İki soru soruldu. Çukur, yalnızca eski ölçümlerden hesaplanan anda yeni sektörde de var mı? Aynı arama, hiçbir ayarı değiştirilmeden, yeni sektörler eklenince
sinyali yine buluyor ve kabul ediyor mu? "Rastgele", rastgele başlangıç anlarının ne kadarının en az bu kadar belirgin çukur verdiğidir. Derinlikler milyonda bir:

| Yıldız | Periyot | Yeni sektör | Yeni geçiş | Beklenen | Ölçülen | Rastgele | Puan, eski → yeni | Sonuç |
|---|---|---|---|---|---|---|---|---|
| TIC 417732194 | 5,31 gün | 86 | 2 | 2.262 | 2.489 ± 631 | %0,0 | 11,7 → 11,7 | **desteklendi** |
| TIC 198207255 | 8,99 gün | 82, 83 | 6 | 2.920 | 4.556 ± 1.420 | %0,4 | 11,3 → 11,0 | **desteklendi**, sınırda |
| TIC 350733750 | 30,11 gün | 80, 81 | 2 | 915 | 1.525 ± 381 | %0,0 | 10,6 → 11,8 | **desteklendi** |
| TIC 229455248 | 7,54 gün | 80, 81, 84, 85 | 11 | 10.494 | 3.330 ± 2.294 | %8,9 | 10,5 → bulunamadı | kararsız |
| TIC 233128986 | 22,55 gün | 83 | 1 | 687 | -329 ± 579 | %73,2 | 10,5 → bulunamadı | kararsız |
| TIC 26432942 | 10,39 gün | 86 | 1 | 575 | 570 ± 275 | %1,8 | 10,2 → 11,0 | kararsız |
| TIC 233053168 | 5,28 gün | 82, 83 | 9 | 1.269 | -24 ± 760 | %51,8 | 10,2 → 10,0, elendi | kararsız |
| TIC 219773728 | 6,60 gün | 80, 81, 82, 83, 84, 85, 86 | 24 | 4.854 | 905 ± 1.278 | %21,4 | 10,2 → bulunamadı | kararsız |
| TIC 441723800 | 10,30 gün | 82 | 2 | 2.937 | 1.242 ± 2.961 | %35,8 | 10,0 → 8,9, elendi | kararsız |
| TIC 428888136 | 4,17 gün | 86 | 2 | 1.244 | -154 ± 915 | %51,4 | 9,8 → bulunamadı | kararsız |
| TIC 462619597 | 56,37 gün | 80, 81, 82, 83, 86 | 2 | 1.080 | -168 ± 428 | %65,0 | 9,7 → bulunamadı | beklenen çukur yok |
| TIC 103348849 | 21,10 gün | 86 | 1 | 446 | 73 ± 128 | %31,7 | 9,2 → bulunamadı | kararsız |
| TIC 230091879 | 133,11 gün | 80, 81, 83 | 0 | - | - | - | 13,3 → 13,8 | yeni geçiş yok |
| TIC 118391363 | 25,94 gün | 85 | 0 | - | - | - | 12,1 → 10,6 | yeni geçiş yok |
| TIC 456908559 | 48,72 gün | 84 | 0 | - | - | - | 11,3 → bulunamadı | yeni geçiş yok |

"Desteklendi" için hem ölçüm hatasına hem rastgele anlara göre şans 0,05 / 12'nin, yani %0,42'nin altında olmalı, çünkü 12 sinyal birden sınandı.
Tablodaki %0,0, denenen 4.000 anın hiçbiri demektir. Kural sonuç tabloları üretilmeden yazıldı, ama yöntem denenirken bu sinyallerin çoğunun ölçümü
görülmüştü. Bu yüzden kör bir sınav değil.

Aynı kural bilinen gezegenlere ve aynı yıldızlara eklenen yapay gezegenlere de uygulandı. Bilinen gezegenlerin 80-86. sektörleri bunun için aramadan saklandı.
Yapay gezegenler eski ölçümlerde kabul edilmiş ve puanları 9,2-11,6 arasında. "Hayalet", aynı yapay gezegenin yalnızca eski ölçümlere eklenmiş hâlidir, yani
tekrar etmeyen bir sinyal. Parantez içi %95 aralıktır ve aynı yıldızdaki yapay gezegenleri bağımsız sayar:

| | Sinyaller | Bilinen gezegenler | Yapay gezegenler | Hayaletler |
|---|---|---|---|---|
| Yeni geçişi ölçülmüş | 12 | 12 | 74 | 74 |
| Desteklendi | 3, %25 (%5-57) | 12, %100 (%74-100) | 26, %35 (%24-47) | 0, %0 (%0-5) |
| Beklenen çukur yok | 1, %8 (%0-38) | 0, %0 (%0-26) | 2, %3 (%0-9) | 23, %31 (%21-43) |
| Yeni sektörlerle de kabul ediliyor | 4, %33 (%10-65) | 12, %100 (%74-100) | 65, %88 (%78-94) | 37, %50 (%38-62) |
| Derinlik / beklenen, hepsi birlikte | 0,50 ± 0,11 | 1,03 ± 0,03 | 0,98 ± 0,05 | -0,02 ± 0,05 |

- **Sınanan sinyallerin bir bölümü büyük olasılıkla sahte.** Hepsi gerçek gezegen olsaydı 12'sinden 10 veya 11'i kabul edilmeye devam ederdi, 4'ü etti. Yapay gezegenlerin
  eski kanıtı biraz daha güçlü, ama kanıtı 14'ün altında kalan 44'ünde de oran %84. Çukurların ortak derinliği de beklenenin yarısı (bu oran kuralda yoktu, sonradan hesaplandı).
- **Hiçbiri doğrulanmadı.** Desteklenen üç sinyalde çukur tekrar ediyor, ama bir çift yıldız da tekrar eder. Işığın azaldığı yer bu sektörlerde ölçülmedi. TIC 417732194 ve TIC 350733750'yi
  başkaları daha önce duyurmuştu.
- **İki karar sınırda.** TIC 198207255'in payı %0,40, sınır %0,42. Bütün anlar yarım dakika arayla denenince pay %0,36. TIC 462619597'de derinliğin üst sınırı 536,
  beklenenin yarısı 540: biraz daha büyük bir hata onu "kararsız" yapardı.
- **Rastgele anlar bağımsız değil.** Birbirine binerler: TIC 417732194'te yaklaşık 150, TIC 198207255'te 180, TIC 350733750'de 330 ayrı geçiş penceresi var. Bu yüzden
  pay tek başına %0,42 kadar küçük bir şansı gösteremez. Asıl dayanak derinliğin hatasına oranı: sırayla 3,9, 3,2 ve 4,0. Hatalar doğru görünüyor: bu üç
  yıldızda rastgele anlardaki oranların dağılımı 0,91-1,04, doğru hatayla 1 olmalı.
- **TIC 350733750'nin çukuru QLP eğrisinde daha belirsiz.** Aynı iki geçiş orada 693 ± 365 veriyor, rastgele payı %7,4.
- **Zayıf sinyalde bu sınama çoğu zaman karar veremiyor.** Yapay gezegenlerin de yalnızca %35'i desteklendi: beklenen derinlikleri ortanca olarak
  hatanın 1,9 katı, sınırı geçmek için ise 2,6 katı gerekiyor. "Kararsız" bu yüzden ret değildir.
- **Yeni sektörlerle yeniden kabul edilmek tek başına kanıt değil.** Hayaletlerin yarısı da kabul edilmeye devam ediyor: eski ölçümlerdeki çukurları puanı taşıyor.
  Tersi de oluyor: TIC 456908559'un yeni geçişi yok ama arama onu yeni sektörle artık bulmuyor. Bu orana bakarak sinyallerin
  ne kadarının gerçek olduğu da iyi bilinemiyor: sahtelerin hepsi düşüyorsa %37 (%14-69), sahteler hayaletler gibi davranıyorsa %0 (%0-31). Bu yüzden asıl ölçü derinlik sınaması.
- Bilinen gezegenlerin sinyali bu listedekilerden güçlü (eski puanları 13,6-45,6). Onlar yöntemin doğru anı bulduğunu gösterir, zayıf sinyaldeki gücünü değil.

Sonuçlar `results/heldout.csv`, denetimler `results/heldout_controls.csv` dosyasında. `expected`, geçiş anının hatası yüzünden kaçması beklenen pay çıkarılmış derinlik, `timing_hours` o hata,
`table_share` ise an düzeltilmeden, tablodaki periyotla bulunan rastgele paydır. Arama, dosya listeleri ve yayımlanan tablolar değişmedi.

## Gezegeni bilinen yıldızlarda derin arama

`hosts.py`, NASA'nın listelerinde gezegeni veya adayı olan 180 soğuk cücede ikinci bir gezegen arar. 59'u ilk taramada yoktu. Bilinen 247 sinyalin
yeri önce eğriden düzeltilir, sonra transitleri temizlikten önce atılır. Bir aday, kendi yıldızının karıştırılmış eğrilerinin en çok %1'inin ulaştığı bir kanıt ister.

Yöntem, gerçek sonuca bakılmadan 1.435 yapay ikinci gezegenle ayarlandı (sinyali gürültünün 5-12 katı). Aynı kuralla:

| | Taramanın yolu | Derin arama |
|---|---|---|
| Bulunan ikinci gezegen, yaşanabilir bölgede | %39,7 | **%43,5** |
| Bulunan ikinci gezegen, hemen içinde (1,5-6 kat ışık) | %54,2 | **%58,3** |

Ayrı karıştırmalarda yanlış alarm yıldız başına %0,8, yani 180 yıldızda yaklaşık 1,4 sahte sinyal. **Yeni bir gezegen kanıtlanmadı.** Kalan altı sinyal:

| Yıldız | Periyot | Yarıçap | Işık (Dünya = 1) | Transit | Puan | Şans | Durumu |
|---|---|---|---|---|---|---|---|
| Gliese 12 (TIC 52005579) | 9,648 gün | 0,68 Dünya | 2,8 | 8 | 10,8 | 1/1.000 | Taramada da vardı. Çevresinde bu çukuru yapabilecek Gaia yıldızı yok. Başka aday listelerinde de var |
| TOI-6008 (TIC 286201103) | 7,220 gün | 0,93 Dünya | 2,5 | 30 | 12,1 | 0/1.000 | Taramada da vardı. Yakınında bu çukuru yapabilecek sönük yıldızlar var |
| TOI-406 (TIC 153065527) | 21,536 gün | 1,08 Dünya | 1,4 | 9 | 12,0 | 1/1.000 | Taramada da vardı |
| TOI-6002 (TIC 102734241) | 6,010 gün | 1,19 Dünya | 4,1 | 30 | 12,1 | 0/1.000 | Taramada da vardı. QLP eğrisi çukuru beklenenin üçte biri kadar gösteriyor, bu yüzden şüpheli |
| TOI-1215 (TIC 453260209) | 23,052 gün | 1,4 Dünya | 2,6 | 8 | 9,2 | 5/1.000 | Zayıf. NASA'nın boru hattı (SPOC) da aynı periyotta işaretlemiş, ama aynı ölçümlerden: bağımsız bir gözlem değil. 3,2 açı saniyesi ötede neredeyse eşit parlaklıkta bir yıldız var: hangisinin karardığı ve yarıçap belirsiz |
| TOI-406 (TIC 153065527) | 7,809 gün | 0,90 Dünya | 5,3 | 20 | 10,3 | 4/1.000 | Yeni, zayıf |

QLP, aynı görüntülerden başka bir yöntemle çıkarılan eğridir. Yani bağımsız bir gözlem değil, yalnızca işleme hatasını yakalar. Bu yıldızların bütün sektörleri aramada
kullanıldı. Yıldız listesi 2026-12-30 tarihli NASA tablolarından.

## Yaşanabilirlik değerlendirmesi

Arama yalnızca ışığa ve yarıçapa bakar. `habitability.py`, bilinen gezegen ve adaylarla incelemeyi geçen sinyallere öteki şartları da sorar. Aramayı ve
puanları değiştirmez, kimseyi listeden silmez: bir gezegenin koşulları uygun olsa da sinyal gürültü olabilir.

| Şart | Nasıl bakılıyor | Türü |
|---|---|---|
| Sıvı suya uygun ışık | Sınırlar yıldızın sıcaklığına göre ([arXiv:1404.5292](https://arxiv.org/abs/1404.5292)). Yıldızın ölçüm hataları hesaba katılıp olasılık verilir | Ölçüm |
| Kayalık yapı | Yarıçap 1,6 Dünya'nın altında mı ([arXiv:1407.4457](https://arxiv.org/abs/1407.4457))? Kütlesi ölçülmüşse yoğunluğuna bakılır | Yarıçaptan tahmin |
| Atmosferi tutma | Gezegenin çekimi, yıldızın ömür boyu X ve morötesi ışınımına yetiyor mu ([arXiv:2504.01182](https://arxiv.org/abs/2504.01182))? | Kuramsal tahmin |
| Sakin yıldız | 2 dakikalık eğrilerde 10³⁴ erg'den güçlü parlamalar sayılır. Günde 0,4'ü geçerse ozon tabakası yok olabilir ([arXiv:1901.00443](https://arxiv.org/abs/1901.00443)) | Ölçüm |
| Yörüngenin biçimi | Transit, dairesel yörünge için fazla uzunsa gereken en küçük dış merkezlik. Sınır 0,6 ([arXiv:1604.06091](https://arxiv.org/abs/1604.06091)) | Yalnızca alt sınır |
| Gerçek atmosfer, su, çoğunda kütle | Transit verisi bunları göstermez, tabloda `unknown` sütununda yazar | Bilinmiyor |

198 yıldızdaki 265 sinyalin 12'sinin ışığı ve boyu uygun: 5 bilinen gezegen, 2 bilinen aday ve kanıtlanmamış 5 yeni sinyal. 241'i fazla sıcak, çünkü
listenin çoğu yıldızına çok yakın bilinen gezegenler. "Olasılık", sinyal gerçekse ışığının ve boyunun uygun olma olasılığıdır, sinyalin gerçek olma olasılığı değildir.
NASA'nın aday listesi dört gezegeni eski bir periyotla, gerçeğinin tam katıyla bir kez daha yazıyor. Bu dört satır sayılmadı.

| Sinyal | Periyot | Yarıçap | Işık (Dünya = 1) | Olasılık | Atmosfer tahmini |
|---|---|---|---|---|---|
| TIC 288953054, zayıf, büyük olasılıkla gürültü | 10,07 gün | 0,94 Dünya | 0,82 | %100 | kaçmış olabilir |
| TOI-700 d | 37,42 gün | 1,15 Dünya | 0,89 | %100 | belirsiz |
| TOI-2095.03, aday | 57,69 gün | 1,19 Dünya | 0,75 | %100 | belirsiz |
| TIC 207492082, zayıf, büyük olasılıkla gürültü | 44,14 gün | 0,52 Dünya | 0,58 | %100 | kaçmış olabilir |
| LP 890-9 c | 8,46 gün | 1,37 Dünya | 0,91 | %100 | kaçmış olabilir |
| TIC 233128986, yeni ve zayıf | 22,55 gün | 1,11 Dünya | 1,19 | %92 | belirsiz |
| TOI-700 e | 27,81 gün | 0,92 Dünya | 1,32 | %79 | kaçmış olabilir |
| TOI-715 b | 19,29 gün | 1,55 Dünya | 0,73 | %70 | belirsiz |
| TOI-406, kanıtlanmadı | 21,54 gün | 1,08 Dünya | 1,38 | %68 | belirsiz |
| LHS 1140 b | 24,74 gün | 1,73 Dünya | 0,47 | %67 | tutabilir |
| TOI-6714.01, aday | 4,77 gün | 1,04 Dünya | 1,36 | %67 | kaçmış olabilir |
| TIC 118391363, kanıtlanmadı | 25,94 gün | 1,56 Dünya | 1,04 | %63 | tutabilir |

- **Beş yeni sinyalin hiçbiri kanıtlanmadı.** TIC 288953054 ve TIC 207492082'nin çukuru QLP eğrisinde yarısından sığ çıkıyor, oysa bilinen gezegenlerde ortanca
  0,86 katı. TOI-406 ve TIC 118391363 sinyallerini başkaları da duyurdu. Beşinden yalnızca TIC 233128986 için yeni ölçüm var, o da karar vermeye yetmiyor.
  [Yeni sektör](#aramaya-girmemiş-sektörlerle-sınama) eklenince arama onu artık bulmuyor.
- **En zor şart atmosfer.** Yarıçapı 1,6 Dünya'dan küçük 157 sinyalin yalnızca 2'si bu tahmine göre atmosferini tutabilir. Küçük yıldızlar gençken uzun süre
  güçlü ışınım yayar. Kuram henüz sınanmadığı için bu tahmin kimseyi elemez.
- **Yıldızlar sakin.** Hiçbiri parlama sınırına yaklaşmıyor, en yükseği günde 0,01. Bu yöntem 120 yıldıza eklenen yapay parlamalarla denendi: 10³⁴ erg'lik
  kısa parlamaların %97'si görüldü. Bir saati bulan parlamaların enerjisi ise yaklaşık %20 düşük ölçülüyor.

## Geçiş tahmini

Zayıf sinyalleri doğrulamanın yolu, geçişi başka bir teleskopla zamanında beklemektir. Bunun için periyodun ve geçiş anının hatası bilinmeli: hata her
geçişte birikir. `ephemeris.py`, incelemeyi geçen 55 sinyalin periyodunu ve anını hatalarıyla ölçer ([ephemerides.csv](results/ephemerides.csv)) ve gelecek
geçişleri listeler. Aramayı, ağı ve listeyi değiştirmez.

**Bu sinyaller doğrulanmadı, çoğu gürültü olabilir.** Tahmin, sinyal gerçekse geçişin ne zaman olacağını söyler. Geçişin olacağını söylemez.

- **Zaman.** Listedeki an, ışığın Dünya'ya vardığı UTC anıdır. Işık eğrilerinin zamanı Güneş sisteminin ağırlık merkezine göredir (BJD_TDB). Aradaki fark yıl içinde
  8,3 dakikaya kadar iki yöne oynar, buna saat farkı olan yaklaşık 69 saniye eklenir. İkisi de hesaba katılır, `bjd_tdb` sütununda çevrilmemiş an da yazar.
- **Hata.** `error_minutes` 1 sigmadır. Temmuz 2027'de 55 sinyalin ortancası 0,28 saat, en küçüğü 0,04, en büyüğü 0,90 saat.
- **28 sinyalde bu hataya güvenilmez.** `note` sütunu nedenini yazar. 23 sinyalde veri başka bir periyoda da neredeyse aynı derecede uyuyor. Beşinde öteki periyot
  daha bile iyi uyuyor. Örneğin TIC 102028746'nın ölçülen dört geçişi, iki kat uzun bir periyotla da tamamen açıklanıyor. 9 sinyalde seçilen periyodun
  yakınında ikinci bir değer var, 2 sinyalde yalnızca üç geçiş ölçüldü.
- **Bilinen gezegenlerde sınandı.** Taramanın bulduğu 42 bilinen gezegenin Temmuz 2027 tahmini NASA'nın değerleriyle karşılaştırıldı
  ([ephemeris_check.csv](results/ephemeris_check.csv)). Farkın hataya oranı 0,96 (karekök ortalama, doğrusu 1). 32'si 1 sigma, 40'ı 2 sigma içinde. En kötüsü
  TOI-1266 b: 3,0 sigma. Farkın ortancası 0,060 saat, taramanın yazdığı değerlerle 0,152 saatti. NASA'daki değerlerin bir bölümü aynı TESS ölçümlerinden
  geliyor, yani sınama tam bağımsız değil.
- **Yapay gezegenlerde de sınandı.** Bilinen gezegenler güçlü, listedeki sinyaller zayıf. Bu yüzden aynı 55 yıldızın ham eğrilerine 220 yapay geçiş dizisi eklendi
  ve değişmemiş arama çalıştırıldı ([ephemeris_injected.csv](results/ephemeris_injected.csv)). Arama 166'sını puan sınırının üstünde buldu, ölçüm onun yazdığı değerlerden başladı.
  4'ünde periyot yanlıştı (iki veya üç katı), dördü de uyarı aldı. Periyodu doğru olanlarda farkın hataya oranı, sinyal/gürültüsü 10'un altındaki 52 uyarısız
  gezegende 1,10, 19 uyarılı gezegende 1,41. 10 ve üstündeki 87 uyarısız gezegende 0,90, 4 uyarılı gezegende 0,44. En kötüsü 3,2 sigma. Yani uyarı almak
  periyodun yanlış olduğunu göstermez, ama zayıf sinyalde hata daha büyüktür.
- **Gözlem yeri.** `--lat` ve `--lon` verilirse yalnızca ortası gece (Güneş ufkun 12 derece altında) olan ve yıldızı 30 derecenin üstünde duran geçişler
  kalır. `whole`, başının ve sonunun da görülüp görülmediğini söyler.
- **Derinlik.** 55 sinyalin 43'ü %0,5'ten sığ. Küçük bir teleskopun bunu ölçüp ölçemeyeceği hesaplanmadı.

## Kurulum

```
cd tess                         deponun bu klasöründe çalış
python -m venv .venv
.venv\Scripts\activate          (Linux ve macOS: source .venv/bin/activate)
pip install -r requirements.txt
python -m skysearcher.scan 150428135    ilk deneme: TOI-700'ün eğrisini indirir ve tarar
```

Bu komut yalnızca bir yıldızın 37 sektörünü indirir (diskte 1 MB) ve bulduğu beş sinyali ekrana yazar. Dördü bilinen gezegenlerdir:
16,05, 9,98, 37,42 ve 27,81 günlük periyotlarla TOI-700 c, b, d ve e. Beşinciyi ağ gezegene benzetmez (`accepted` sütunu `False`).

Testler, C++ çekirdeği ve bütün yıldızlar:

```
python -m pytest                veri indirmeden çalışır
python -m skysearcher.build     C++ çekirdeğini derler (Windows'ta önce: pip install ziglang)
python -m skysearcher.prepare   ışık eğrilerini indirir: 90.511 dosya, diskte 2,4 GB
```

İndirme, dosyaları NASA arşivinin açık Amazon kopyasından okur. Bulutta yaklaşık 20 dakika sürüyor. Ham dosyalar
saklanmaz, her yıldızın yalnızca 10 dakikalık ortalamaları diske yazılır. Yalnızca sınavdaki yıldızları
indirmek için `--exam` ekle. `data/raw` klasörün önceki sürümden kaldıysa sil ve yeniden indir, yoksa tam kare verisi eksik kalır.

İndirme yarıda kesilirse aynı komut kaldığı yerden sürer. Cevap vermeyen dosya giderek uzayan aralarla beş kez istenir. Yine inmezse
yıldız eksik haliyle saklanmaz, komut 1 koduyla biter ve sonraki çalıştırmada o yıldız yeniden indirilir. Arşivde olmayan sektör bildirilir ve atlanır.

`cpp/` klasöründeki kod çekirdek derlendikten sonra değiştiyse program bunu söyler. O zaman çekirdeği yeniden derle.

## Kullanım

```
python -m skysearcher.scan 150428135          numarası verilen yıldızlar, eğrisi yoksa indirilir
python -m skysearcher.scan --all --limit 0    listedeki bütün yıldızlar
python -m skysearcher.vet                     bulunanları inceler, sonuç results/vetted.csv
python -m skysearcher.recheck --tic 259902632 bir sinyali aramada kullanılmayan ölçümlerde sınar
python -m skysearcher.prepare --data data/new      ikinci taramanın yıldızlarını indirir: 74.464 dosya
python -m skysearcher.scan --all --limit 0 --data data/new --out results/new_candidates.csv
python -m skysearcher.vet --data data/new --input results/new_candidates.csv --out results/new_checked.csv
python -m skysearcher.recheck --tic 32032816 --data data/new --input results/new_vetted.csv
python -m skysearcher.heldout --prepare       zayıf sinyallerin sınanması için gereken eğrileri indirir
python -m skysearcher.heldout                 onları aramaya girmemiş sektörlerde sınar (2 çekirdekte 10 dakika), sonuç results/heldout.csv
python -m skysearcher.hosts --prepare         gezegeni bilinen 180 yıldızın eğrilerini indirir
python -m skysearcher.hosts                   onlarda derin arama (20 dakika), sonuç results/hosts.csv
python -m skysearcher.habitability            sinyalleri yaşanabilirlik şartlarına göre değerlendirir, sonuç results/habitability.csv
python -m skysearcher.habitability --prepare  önce kütleleri ve yıldız parlamalarını yeniden ölçer (1 dakika)
python -m skysearcher.ephemeris               incelemeyi geçen sinyallerin gelecek 30 gündeki geçişleri, zaman hatasıyla
python -m skysearcher.ephemeris --from 2027-07-01 --days 60 --lat 37 --lon 30.5     verilen tarihte ve yerde görülebilenler
python -m skysearcher.ephemeris --refit       periyotları ve hatalarını yeniden ölçer, sonuç results/ephemerides.csv
python -m skysearcher.ephemeris --check       bu ölçümü bilinen ve yapay gezegenlerde sınar
python -m skysearcher.shared                  ortak çukur anlarını yeniden hesaplar (liste hazır geliyor)
python -m skysearcher.real --prepare          NASA'nın gerçek sinyallerinin eğrilerini indirir (6.874 dosya)
python -m skysearcher.real                    ağı bu gerçek sinyallerde sınar, sonuç results/real.csv
python -m skysearcher.real --centroid --out results/real_centroid.csv     ağdan sonra ışığın azaldığı yere de bakar
python -m skysearcher.figures                 şekilleri çizer
```

`scan` sonucu ekrana yazar. `results/candidates.csv` dosyasını yalnızca `--all` ile, listedeki bütün yıldızların eğrisi yerindeyse değiştirir,
çünkü `vet`, `hosts` ve `figures` bu dosyayı okur. Başka bir dosyaya yazmak için `--out` ekle. Eğrisi olmayan yıldızlar taranmaz ve bildirilir.

## Kepler sürümünden farkı

TESS'in verisi Kepler'inkinden üç yönden zor: teleskop küçük olduğu için gürültü fazla, çoğu yıldız yıllar arayla
birer ay izleniyor ve bir piksel gökyüzünde 21 açı saniyesi, yani komşu yıldızların ışığı karışıyor.

| Konu | Kepler | TESS |
|---|---|---|
| Yıldızlar | 4.200 K altındaki 5.496 yıldız | 2 dakikalık ölçümü olan 84.192 soğuk cüceden, küçük bir gezegenin görülebileceği 5.650 yıldız |
| Ölçüm aralığı | 30 dakika | 2 dakikalık ölçümlerin 10 dakikalık ortalaması. 2 dakikalık ölçüm yoksa tam kare görüntülerden çıkarılan eğri |
| Temizleme | Biweight parabol, hızlı dönen yıldızda önce dönme dalgaları çıkarılır | Aynı. TESS'te çok daha sık gerekiyor |
| Boşluklar | Az | Yıllarca sürebiliyor. C++ araması boş bölgeleri atlıyor |
| Teleskop kaynaklı çukurlar | Yalnızca NASA'nın kalite işaretleri | Kalite işaretlerine ek olarak birçok yıldızın aynı anda karardığı anlar aramadan önce atılıyor |
| Puan | Tepenin zeminden yüksekliği | Sinyal/gürültünün o periyottaki zemini ne kadar aştığı. Süresi beklenenden uzak çukur puan kaybediyor |

- **Yıldız seçimi.** NASA'nın her yıldız için ölçtüğü gürültü kullanıldı. 1,6 Dünya yarıçapında bir gezegen,
  yaşanabilir bölgenin iç kenarında en az 3 transit ve 7'nin üstünde sinyal/gürültü veremeyecekse yıldız
  taranmıyor. O yıldızlarda bulunacak bir şey yok.
- **Tam kare verisi.** TESS 56. sektörden sonra soğuk cücelerin çoğunu artık 2 dakikada bir ölçmüyor, ama gökyüzünün tam
  görüntüleri inmeye devam ediyor. NASA'nın bu görüntülerden çıkardığı eğriler (TESS-SPOC) 2.213 yıldıza 13.186 sektör daha
  ekliyor. Bilinen 87 sinyalde ölçülen transit derinliği, 2 dakikalık verinin ortanca 0,99 katı.
- **Ortak çukurlar.** Bir gezegen yalnızca kendi yıldızını karartır. Onlarca yıldızın aynı anda karardığı 570 an bulundu
  (`shared.py`). Bu anlar verinin %2'si, ama derin çukurların %30'u onlarda. Hiçbir yıldızda kullanılmıyorlar.
- **Puan.** Puan = (sinyal/gürültü - zemin + 5) + 0,2 × yükseklik - 2 × |ln(süre / beklenen süre)|. Zemin, o periyotta
  gürültünün kendi başına ulaştığı değer. Yükseklik, sinyal silindikten sonra ölçülen zeminden kaç sigma yukarıda olduğu.
- **Hızlı dönen yıldızlar.** Soğuk cücelerin bir bölümü bir iki günde bir döner ve lekeleri parlaklığı dalgalandırır.
  Bu dalga çıkarılmadan önce 5.680 yıldızın %7,2'sinde gürültü NASA'nın değerinin 1,2 katını aşıyordu, şimdi %0,2'sinde aşıyor.

## Sınav

Bir sinyalin gezegen sayılması için üç koşul var: puanı 8,5'in, kanıtı (puan - ağın gürültü cevabı) 9,1'in üstünde, ağın çift yıldız cevabı en çok
0,7 olmalı. Sınırlar birlikte seçildi: 1.000 `limit` yıldızının 30.000 karıştırılmış, yani gezegensiz eğrisinin %1,0'ı hepsini birden geçiyor.

| Grup | `dev` | `tune` | `test` | `final` | `limit` | `final2` | `final3` | `final4` | `final5` | `final6` | Ne işe yarar |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `quiet` | 200 | 200 | 400 | 800 | 1.000 | 800 | 800 | 800 | 800 | 1.200 | Bilinen adayı olmayan yıldızlar. Yanlış alarm burada ölçülür, yapay gezegenler buraya eklenir. |
| `planet` | 7 | 0 | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | Yaşanabilir bölge yakınında bilinen gezegenler |
| `decoy` | 68 | 0 | 135 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | Gezegen gibi görünen sahte sinyaller |

### Önceki sürümden bu sürüme

Önceki sürümde ağın tek cevabı vardı: gezegen değil. Ara sürüm bu cevabı ikiye ayırdı, biri çift yıldız için, biri gürültü için. Bu sürümde sayılar ağa
kutulara bölünmüş olarak da veriliyor ve ışığın azaldığı yer komşu yıldızlarla karşılaştırılıyor. Kod, ağ ve sınırlar donduruldu, planı önceden yazıldı
ve üç sürüm hiç taranmamış 1.200 `final6` yıldızında bir kez sınandı. Arama üçünde de aynı, bu yüzden 16.800 soruda aynı adaylara üç kural uygulandı.

| | Önceki sürüm | Ara sürüm | Bu sürüm | Öncekinden fark, puan (%95 güven aralığı) |
|---|---|---|---|---|
| Bulunan zor gezegen (sinyali gürültünün 5-12 katı), 4.800 | %41,8 | %43,5 | **%44,3** | +2,5 (+1,8 ile +3,2) |
| - yaşanabilir bölgede, 2.400 | %28,0 | %29,5 | %30,9 | +2,8 (+2,0 ile +3,7) |
| - hemen içinde (1,5-6 kat ışık), 2.400 | %55,6 | %57,5 | %57,8 | +2,2 (+1,2 ile +3,1) |
| Bulunan rastgele gezegen, yaşanabilir bölgede, 1.200 | %4,4 | %4,7 | %4,7 | +0,3 (-0,1 ile +0,7) |
| Bulunan rastgele gezegen, hemen içinde, 1.200 | %14,8 | %15,8 | %15,7 | +0,9 (+0,2 ile +1,7) |
| Gezegen sanılan çift yıldız, hepsi | 749/4.800 | 692/4.800 | **680/4.800** | -1,4 (-2,1 ile -0,8) |
| - komşu çift yıldız | 222/1.200 | 210/1.200 | 195/1.200 | -2,3 (-3,7 ile -0,8) |
| - biçimi gerçek bir çiftten alınmış tutulma | 411/1.200 | 378/1.200 | 382/1.200 | -2,4 (-3,9 ile -0,9) |
| - sıyıran çift yıldız | 104/1.200 | 87/1.200 | 85/1.200 | -1,6 (-2,7 ile -0,5) |
| - kısa periyotlu çift yıldız | 12/1.200 | 17/1.200 | 18/1.200 | +0,5 (-0,1 ile +1,1) |
| Gezegensiz 4.800 eğride yanlış alarm | 53 | 62 | 68 | +0,3 (0,0 ile +0,6) |

- **Son değişikliğin kazancı küçük.** Bu sürüm ara sürümden 0,85 puan daha çok zor gezegen buluyor (güven aralığı 0,4 ile 1,3). Bütün çiftlerde ise ikisi
  arasında fark görülmedi: -0,25 puan, aralık -0,7 ile +0,2.
- **Yanlış alarm biraz arttı.** Önceki sürümde %1,1, bu sürümde %1,4. Sınavdan sonra baktık: yanlış alarm sayısı eşitlenseydi zor gezegenlerdeki kazanç
  2,5 yerine 1,7 puan olurdu.
- **Oranlar önceki sınavlardan düşük.** Bu yıldızlar tarama sınırının altında kalanlar, `final5` yıldızlarından da biraz daha gürültülü. Karşılaştırma aynı
  yıldızlarda yapıldığı için geçerli, ama taranan yıldızlarda oranlar daha yüksektir.

Ağdan sonra ışığın azaldığı yere de bakılıyor. Yapay çiftlerin pikselleri olmadığı için bu ölçüm benzetildi: çiftler gerçek Gaia komşularının yerine kondu,
ölçüm hatası gerçek adaylarda görülen kadar alındı.

| Ağdan ve ışığın yerinden sonra geçenler | Önceki sürüm | Ara sürüm | Bu sürüm |
|---|---|---|---|
| Gerçek bir komşuya konan çift yıldız, 1.354 | %7,5 | %7,6 | **%3,0** |
| Yıldıza çok yakın, ayrı görünmeyen bir eşteki çift yıldız, 2.400 | %25,2 | %23,3 | %22,7 |
| Zor gezegen, 4.800 | %40,1 | %41,7 | **%42,4** |

Komşu çiftlerdeki azalma 3,9 ile 5,5 puan arasında (ara sürüme göre, %95 güven aralığı). Işığın yerine bakmak her üç sürümde de zor gezegenlerin
yaklaşık 2 puanına mal oluyor. Yıldızla aynı yerde görünen bir çifti bu ölçüm de ayıramaz.

![Gezegen sanılan çift yıldızlar](results/sekiller/cift_yildizlar.png)

![Sinyalin gücüne göre bulunan yapay gezegenler](results/sekiller/bulma_orani.png)

### Gerçek sahte sinyallerde

Yukarıdaki çiftler yapay. `real.py` ağı NASA'nın listesindeki gerçek sinyallere de bakarak ölçer: doğrulanmış gezegenler ve sonradan sahte olduğu
anlaşılmış adaylar. Hiçbiri eğitimde kullanılmadı, ama yöntem seçilirken bu sinyallere birkaç kez bakıldı. Yani bu tablo bağımsız bir sınav değil.
(Tek istisna TOI-2119.01: yıldızından eğitim için bir tutulma biçimi alınmıştı. Arama onu bulmadığı için tabloda yok.)
Aramanın bulduğu sinyallerden elenenler:

| | Önceki sürüm, ağ | Bu sürüm, ağ | Bu sürüm, ağ ve ışığın yeri | Son sütunun güven aralığı (%95) |
|---|---|---|---|---|
| Soğuk yıldız, sahte | 16/21 | 16/21 | **19/21** | %70-99 |
| Soğuk yıldız, gezegen (yanlışlıkla) | 7/207 | 5/208 | 5/208 | %1-6 |
| Sıcak yıldız (4.500-7.500 K), sahte | 78/125 | 89/125 | **121/125** | %92-99 |
| Sıcak yıldız, gezegen (yanlışlıkla) | 18/283 | 9/283 | 10/283 | %2-6 |

- **Işığın yeri gerçek ölçüm.** Bu tabloda benzetim yok, kararan yer NASA'nın piksellerinden ölçüldü. Önceki sürümlerde sabit bir uzaklık sınırı vardı.
  Ara sürümün ağıyla birlikte o sınır sıcak yıldızlarda 119 sahte ve 18 gezegen eliyordu, yeni kural 121 sahte ve 10 gezegen eliyor.
- **Bilinen gezegeni olan yıldızda sınır gevşiyor.** Böyle bir yıldızdaki yeni sinyal, yaklaşık 20 kat daha büyük olasılıkla gerçektir
  ([arXiv:2103.12538](https://arxiv.org/abs/2103.12538)). `vet.py` orada ağın çift yıldız sınırını ln 20, yani 3 artırıyor. Listedeki 146 gerçek
  sahtenin yalnızca biri böyle bir yıldızda, onu da ağ yine eliyor. Bu kural olmasa 20 gezegen daha elenirdi.
- **Soğuk yıldızda sahte sayısı az.** NASA'nın listesindeki 102 sahtenin 80'ini arama zaten bulmuyor, çoğunun çukuru küçük bir gezegen için fazla
  derin. Geriye 21 sinyal kalıyor, bu yüzden aralık geniş.
- **Sıcak yıldızlar aramanın hedefi değil** ve ağ öyle yıldızlarla eğitilmedi. Yine de gerçek sahtelerin onda yedisini tek başına tanıyor.

### Altıncı sınav

Cevabın üçe ayrılması 800 `final5` yıldızında bir kez, 9.600 soruyla sınandı.

| | Önceki sürüm (tek cevap) | Ara sürüm (üç cevap) |
|---|---|---|
| Gezegen sanılan çift yıldız, hepsi | 473/3.200 | **423/3.200** |
| Gezegensiz 1.600 eğride yanlış alarm | 19 | 20 |
| Yaşanabilir bölgede bulunan, zor 1.600 gezegen | %33,9 | **%36,1** |
| Hemen içinde bulunan, zor 1.600 gezegen | %60,0 | **%61,0** |

Zor gezegenlerde kazanç 1,0 ile 2,2 puan, bütün çiftlerde azalma 0,9 ile 2,2 puan arasındaydı. `final6` sınavı ikisini de doğruladı.

### Beşinci sınav

Derin öğrenme ağının ilk sürümü 800 `final4` yıldızında bir kez sınandı. Aynı 9.600 soru, elle yazılmış biçim yoklamasıyla (eşik 10,6) ve ağla
(eşik 9,0) arandı.

| | Elle yazılmış yoklama | Ağın ilk sürümü |
|---|---|---|
| Gezegen sanılan komşu çift yıldız | 339/800 | **126/800** |
| Gezegen sanılan, biçimi gerçek bir çiftten alınmış tutulma | 358/800 | **246/800** |
| Gezegen sanılan sıyıran çift yıldız | **35/800** | 62/800 |
| Gezegen sanılan kısa periyotlu çift yıldız | 10/800 | 8/800 |
| Gezegensiz 1.600 eğride yanlış alarm | 19 | 12 |
| Yaşanabilir bölgede bulunan, zor 1.600 gezegen | %51,2 | **%52,8** |
| Hemen içinde bulunan, zor 1.600 gezegen | %66,1 | **%70,4** |

Bedeli sıyıran çiftlerdi: yıldızın kendisi çiftse eski yoklama daha iyiydi.

### Dördüncü sınav

Aralığın genişletilmesi 800 `final3` yıldızında bir kez sınandı. Aynı yapay gezegenler iki kez arandı: dar aralıkla (en çok 2,5 kat
ışık) ve geniş aralıkla (en çok 6 kat).

| | Dar aralık | Geniş aralık |
|---|---|---|
| Yaşanabilir bölge, rastgele 800 gezegen | %27,6 | %27,4 |
| Yaşanabilir bölge, zor 1.600 gezegen (sinyali gürültünün 5-12 katı) | %49,4 | %49,4 |
| Hemen içi (1,5-6 kat ışık), rastgele 800 gezegen | %12,1 | **%44,5** |
| Hemen içi, zor 1.600 gezegen | %21,6 | **%63,3** |
| Gezegensiz 1.600 eğride yanlış alarm | 19 | 17 |
| Gezegen sanılan yapay çift yıldız, sıyıran | 19/800 | 43/800 |
| Gezegen sanılan yapay çift yıldız, kısa periyotlu | 7/800 | 13/800 |

- **Yaşanabilir bölgede kayıp yok.** Rastgele gezegenlerde fark -1,6 ile +1,0 puan arasında (%95 güven aralığı).
- **Bedeli çift yıldızlar.** İki tutulması birbirine benzeyen bir çift yıldız, gerçek periyodunun yarısında tek bir gezegen gibi görünür.
  Geniş aralık bu yarı periyotları da içeriyor. Ağ bu yüzden iki katı periyoda da bakıyor.

### Üçüncü sınav

Ayar `dev` ve `tune` yıldızlarında yapıldı, sonra sürüm donduruldu ve hiç kullanılmamış 800 `final2` yıldızında bir kez
çalıştırıldı. Aynı yapay gezegenler dört kez arandı: eski ve yeni aramayla, eski veride (yalnızca 2 dakikalık) ve yeni veride (tam
kareyle birlikte). Her birinin eşiği `limit` yıldızlarında kendi %1 yanlış alarmına göre alındı. Sinyalin gücü hep 2 dakikalık veriden
hesaplandı.

| | Eski arama, eski veri | Yeni arama, eski veri | Eski arama, yeni veri | Yeni arama, yeni veri |
|---|---|---|---|---|
| Bulunan yapay gezegen, rastgele 800 | %22,9 | %25,5 | %25,4 | **%27,8** |
| Zor bölge: sinyali gürültünün 5-12 katı olan 1.600 | %41,7 | %46,9 | %46,8 | **%52,8** |
| Gezegensiz 1.600 eğride yanlış alarm | 21 | 18 | 21 | 20 |
| Gezegen sanılan yapay çift yıldız, sıyıran | 31/800 | 24/800 | 27/800 | 25/800 |
| Gezegen sanılan yapay çift yıldız, kısa periyotlu | 7/800 | 5/800 | 7/800 | 8/800 |

- **Kazanç rastlantı değil.** Rastgele gezegenlerde fark 3,3 ile 6,5 puan, zor bölgede 9,2 ile 13,1 puan arasında (%95 güven aralığı).
  Zor bölgede 210 gezegen kazanıldı, 33 gezegen kaybedildi. Kazancın yaklaşık yarısı yeni aramadan, yarısı yeni veriden geliyor.
- **Yanlış alarm bu yıldızlarda %1,25 çıktı** (1.600 eğride 20). Dört seçenekte de benzer olduğu için karşılaştırmayı etkilemiyor.
- **Oranın düşük görünmesi bilerek.** Rastgele 800 gezegenin 489'unun sinyali 5'in altında, yani görünmeyecek kadar zayıf.
- **Yoklamaları gevşetmek işe yaramadı.** Ayar yıldızlarında, sinyali gürültünün 7 katını geçtiği hâlde kaçan 98 gezegenin 48'ini kendi
  yoklamalarımız eliyordu. Yoklamalar tek tek gevşetildi. Yanlış alarmlar da arttığı için eşik yükseliyor ve kazanç siliniyor. Bu yüzden
  aynı bırakıldılar. Kazanç puanın zemine göre ölçülmesinden ve ortak çukurların atılmasından geliyor.

### İkinci sınav

Hızlı dönen yıldızların dalgalarını ayıklayan daha eski bir sürüm, 800 `final` yıldızında ilk sürümle karşılaştırıldı: bulunan yapay gezegen
%22,8'den %24,5'e çıktı, süre yıldız başına 282 milisaniyeden 168 milisaniyeye indi.

### İlk sınav

İlk sürüm 548 `test` yıldızında bir kez çalıştırıldı. Aşağıdaki sayılar sınavın kendi %1 yanlış alarm eşiğinde, yani 10,85'te. Sürümün sabit
eşiği olan 11,0'da yapay gezegenlerin %20'si bulunuyor, gerçek gezegen, sahte sinyal ve çift yıldız sayıları değişmiyor.

| | `test` |
|---|---|
| Bulunan yapay gezegen, hepsi | %21 (%16-24) |
| Bulunan gerçek gezegen | 11/14 |
| Gezegen sanılan gerçek sahte sinyal | 4/135 |
| Gezegen sanılan yapay çift yıldız | sıyıran 15/400, kısa periyotlu 2/400 |
| En yüksek bellek | 259 MB |

Bulunan gerçek gezegenler: Gliese 12 b, TOI-700 d ve e, TOI-715 b, TOI-1231 b, TOI-1452 b, TOI-1468 c,
TOI-2094 b, TOI-5713 b, TOI-6002 b, LP 791-18 c. Kaçanlar: LP 890-9 c, TOI-1806.01, TOI-2285.01.
TOI-2285.01'in sınavdaki periyodu (27,27 gün) eskimiş: yayımlanan gezegen 13,64 günde dönüyor. Tarama onu bu periyotta buldu.

`test`, `final`, `final2`, `final3`, `final4`, `final5` ve `final6` artık görüldü. Algoritma değişirse bağımsız sınav için yeni yıldız gerekir.

```
python -m skysearcher.evaluate skysearcher.network:search --split dev --binaries 1 --near 1
python -m skysearcher.audit
```

- **Ağ kendi sabit sınırlarıyla ölçülür.** `evaluate.py` ona ikinci bir eşik koymaz, geçen gezegensiz eğrileri `false_alarms` olarak yazar. Eskiden ağın
  sonuçlarına da %1 eşiği konuyordu: depodaki `final6` cevaplarında yaşanabilir bölgenin zor gezegenleri o hesapla %30,9 yerine %29,2 çıkıyor.
  Yukarıdaki ağ tabloları sabit sınırlarla hesaplanmıştı, değişmediler. Ağsız arama, BLS ve TLS için %1 eşiği sürüyor.
- **Eski sınavlar bu komutla tekrarlanamaz.** `limit` ve `final2`-`final6` yıldızları seçilebilir, ama hepsi görüldü. Üçüncü sınavdan başlayarak
  zor gezegen, komşu çift ve gerçek tutulma biçimi sorularını soran kod depoda yok. Cevaplar `results/` içinde.
- **Tablolar denetleniyor.** `tests/test_results.py` sınav tablolarını bu cevaplardan yeniden hesaplar ve iki dildeki README ile karşılaştırır. Önceki sürümün
  gerçek sinyallerdeki sonucu ve sınırların seçildiği 30.000 eğri depoda olmadığı için denetlenemiyor.
- **Ağın sınav yıldızları (`final4`, `final5`, `final6`) eğitimde yok, bir ayrıntı dışında.** `final6` yıldızı TIC 124199788, eğitimde kullanılan 696 tutulma biçiminden birinin de kaynağı.
  Arama o yıldızın 14 sorusunun hiçbirinde aday bulmadı, bu yüzden bulunan gezegen, çift yıldız ve yanlış alarm sayıları onsuz da aynı.

Denetimde sınavdaki 29 bilinen gezegenin 28'i temizlenmiş eğride kataloğun verdiği anda 3 sigmanın üstünde
görünüyor. Görünmeyen LP 791-18 d'nin katalogdaki periyodu bizim bulduğumuzdan biraz farklı. Ölçülen derinlik
kataloğun ortanca %96'sı, gürültü NASA'nın değerinin ortanca %86'sı. Temizleme, eklenen transitlerin derinliğinin %93'ünü koruyor.
24 yıldızda Python ve C++ sürümlerinin eşiği geçen adayları aynı, C++ yaklaşık 9 kat hızlı.

## Hafif algoritma nasıl çalışıyor?

Kod: `skysearcher/lightcurve.py` (temizlik) ve `skysearcher/light.py` (arama), aynı işin hızlı sürümü `cpp/`.

**Temizlik.** Uç değerlere aldırmayan kayan bir parabol yıldızın yavaş değişimini izler ve eğri ona bölünür. Pencere 3 günden
0,8 güne doğru kısaltılır, kısaltmak işe yaramadığı anda durulur. Hızlı dönen lekeli yıldızda hiçbir pencere yetmez. Öyle bir
eğriden önce en çok altı düzenli dalga çıkarılır ve sonuç yalnızca gürültü belirgin azalıyorsa kullanılır.

**Arama.**

1. **Bir kez puanla.** Eğrinin her noktası için "transit burada olsaydı ne kadar belirgin olurdu?" sorusu tek
   geçişte yanıtlanır.
2. **Topla.** Her periyot için bu hazır puanlar üst üste eklenir. Klasik yöntem (BLS) her periyotta bütün eğriyi
   yeniden katlar. Hız farkının kaynağı bu.
3. **İncelt.** Yalnızca en iyi periyotlar ince adımlarla yeniden ölçülür. Yıldızın ortasından geçen bir transitten belirgin uzun
   çukurlar denenmez.
4. **Yokla.** Transitler benzer derinlikte mi, yörüngenin geri kalanı sakin mi, yarıçap makul mü?
5. **Çıkar, yeniden ara.** Bulunan sinyal silinir, altında kalan gezegenler aranır.
6. **Ağa sor.** Bulunan her adaya küçük bir derin öğrenme ağı bakar.

## Derin öğrenme ağı

Birbirini örten iki yıldız, küçük bir gezegen kadar sığ çukurlar yapabilir. Çift, yıldızımızın kendisi de olabilir, aynı piksellere düşen
sönük bir komşusu da. Önceki sürümde bunu elle yazılmış bir biçim yoklaması ayıklıyordu: çukur V biçimli ve bu yörünge için fazla kısa mı?
O yoklama yıldızın kendisi çiftse iyi çalışıyor, komşudaki çiftlerin çoğunu geçiriyordu. Yerini `network.py` içindeki ağ aldı.

- **Ne görüyor?** Bir uzmanın bakacağı şekilleri (`views.py`): bütün transitler üst üste, derin ve sığ transitler ayrı ayrı, yörüngenin geri
  kalanındaki en belirgin çukur, yarım periyot sonrası ve bütün yörünge. Yanında süre, derinlik, transit sayısı gibi 17 sayı var. Şekillerin
  yatay ekseni gün değil, o yörüngede yıldızın ortasından geçen bir gezegenin transit süresi. Fikir
  [AstroNet-Triage-v2](https://arxiv.org/abs/2301.01371) ve [ExoMiner++](https://arxiv.org/abs/2502.09790) ağlarından.
- **Sayılar nasıl veriliyor?** İki biçimde: olduğu gibi ve 16 kutuya bölünmüş olarak ([arXiv:2203.05556](https://arxiv.org/abs/2203.05556)). Böylece ağ
  bir sayının değişik aralıklarına ayrı ayrı bakabiliyor.
- **Neyle eğitildi?** Gerçek yıldızların ham eğrilerine gezegenler ve çift yıldızlar eklendi (`binaries.py`), eğri temizlendi ve arandı. Ağa
  aramanın bulduğu adaylar gösterildi: 30.548 gezegen, 17.700 çift yıldız ve karıştırılmış eğrilerden
  çıkan 9.607 gürültü adayı. Yalnızca kendi yapay
  çiftleriyle eğitilen bir ağın gerçek sahte sinyallerde yazı tura kadar kaldığı [gösterildi](https://arxiv.org/abs/2610.42009). Bu yüzden
  tutulmaların bir bölümünün biçimi [TESS'in çift yıldız kataloğundaki](https://arxiv.org/abs/2110.13382) 696 gerçek çiftten alındı
  (`shapes.py`).
- **Ne kadar büyük?** Dört küçük ağın ortalaması, her biri yaklaşık 29.400 ağırlık, dosyası 0,4 MB. Eğitim PyTorch ister (`train.py`), kullanmak istemez:
  hesap numpy ile aday başına birkaç milisaniye sürer.
- **Cevabı ne demek?** İki sayı verir. `binary` ln(çift yıldız / gezegen), `noise` ln(gürültü / gezegen). Sıfır kararsızlık, eksi değer gezegene
  benzerlik demektir. Oranlar eğitim setine göredir, gökyüzündeki gerçek olasılık değildir.
- **Neden iki sayı?** Güçlü bir sinyal gürültü olamaz ama çift yıldız olabilir. Bu yüzden `noise` aramanın puanıyla birleşir (kanıt = puan - `noise`),
  `binary` ise kendi sınırını korur. İkisini de puanla tek sayıda toplamak denendi: gezegen sanılan çiftler %14'ten %34'e çıktı.
- **Komşu yıldızlar nerede hesaba giriyor?** Ağ yalnızca eğriye bakar. `vet.py` transit sırasında ışığın azaldığı yeri ölçer ve Gaia'daki komşularla
  karşılaştırır (`neighbours.py`). Bu yer, çukuru yapabilecek kadar parlak bir komşuya uyuyorsa çift yıldız cevabına eklenir ve toplam yine 0,7 ile
  karşılaştırılır. Yakında komşu olması tek başına kimseyi elemez.

## Adaylar nasıl inceleniyor?

`vet.py` her adaya sırayla şunları sorar ve ilk takıldığı yeri yazar:

1. NASA'nın gezegen ve aday listelerinde var mı?
2. Aynı sinyal, en çok üç piksel ötedeki bir yıldızın bilinen sinyali mi? Transitler aynı yıldızın bilinen başka bir gezegenine mi ait?
3. Aynı anda başka yıldızlarda da çukur var mı? Varsa kaynak yıldız değil teleskoptur.
4. Işık, yıldızın kendisinden mi yoksa komşusundan mı azalıyor? Ölçülen yer, Gaia'nın o çevrede bildiği ve bu çukuru yapabilecek kadar parlak
   yıldızlarla karşılaştırılır (`neighbours.py`). Sonuç ağın çift yıldız cevabına eklenir. Yıldızın kendisi Gaia'da bulunamadıysa bu soru sorulamaz ve
   `elsewhere` boş kalır.
5. Tek ve çift numaralı transitler aynı derinlikte mi? Değilse çift yıldız olabilir.
6. Yörüngenin başka yerinde benzer bir çukur var mı? Bilinen öteki gezegenlerin transitleri sayılmaz. Periyodu adayla aynı olan bilinen sinyal
   sayılır, çünkü aday onun ikinci tutulması olabilir.
7. Derin öğrenme ağı adayı gezegene benzetiyor mu? Yıldızın bilinen öteki gezegenlerinin transitleri önce atılır. Yıldızın bilinen bir gezegeni varsa
   çift yıldız sınırı gevşetilir.
8. Transitler veri boşluklarının kenarında mı? Kenarlarda temizleme hataya açıktır.
9. En güçlü transit çıkarılınca sinyal kalıyor mu?
10. Yıldızın kendi ölçümleri karıştırılınca aynı kanıt çıkıyor mu? Önce 100, bunu geçenler için 1.000 karıştırma yapılır.
    Bilinen öteki gezegenlerin transitleri önce atılır, yoksa karışınca kendileri yüksek puan üretir.

## Bilinen sınırlar

- **Listede olmayan zayıf sinyaller keşif değildir.** 5.650 yıldız tarandığında binde birlik bir şans olayı bile
  yaklaşık 6 kez beklenir.
- Transit yalnızca yarıçapı ve periyodu verir. Kütle, atmosfer ve yaşam hakkında bir şey söylemez.
- Yıldızların yarıçapı ve sıcaklığı TESS kataloğundan. Buradaki hata gezegenin yarıçapına aynen geçer.
- Yıldızın kenarına çok yakın geçen gerçek bir gezegen çift yıldız sanılıp elenebilir.
- İkinci tutulması görünmeyen, düz dipli bir komşu çift yıldız yalnızca eğriye bakarak gezegenden ayırt edilemez. Ağ da ayıramaz. Bunun için
  piksellere, Gaia ölçümlerine veya yeni gözlemlere bakmak gerekir.
- Son değişikliğin (sayıların kutulara bölünmesi) kazancı küçük: zor gezegenlerde bir puandan az.
- Sınavda ışığın azaldığı yer ölçülmedi, benzetildi. Gerçek piksellerle yalnızca NASA'nın listesindeki 146 sahte sinyalde sınandı.
- En az üç transit gerekir. Yalnızca iki transiti ölçülmüş bir gezegen, sinyali ne kadar güçlü olursa olsun listelenmez.
- Az gözlenen yıldızda periyodun katları birbirinden ayırt edilemeyebilir.
- Taranan yıldızların çoğunun en az bir sektörde 2 dakikalık ölçümü var. Tam kare görüntülerdeki milyonlarca yıldızın yalnızca 1.597'sine bakıldı.
- İlk tarama tam kare eğrilerini 27-81. sektörlerden alıyor, ikincisi 27-79'dan: onun dosya listesinde 80 ve 81 yok. Daha eskileri 30 dakikada bir ölçüldü. 82-86. sektörler
  Amazon kopyasında yok ama arşivin kendisinde var. Aramaya katılmadılar, yalnızca [sınamada](#aramaya-girmemiş-sektörlerle-sınama) kullanıldılar.

## Dosyalar

| Dosya | İçerik |
|---|---|
| `catalog.py` | Yıldız seçimi, NASA arşivlerinden indirme |
| `prepare.py` | Işık eğrilerini indirme ve 10 dakikaya indirgeme |
| `shared.py` | Birçok yıldızda aynı anda görülen çukurların listesi (`data/shared.csv`) |
| `lightcurve.py` | FITS okuma, yıldızın kendi değişimini ayıklama |
| `light.py`, `cpp/` | Arama algoritması: okunması kolay Python sürümü ve hızlı C++ sürümü |
| `network.py`, `views.py` | Adayları ayıklayan derin öğrenme ağı ve gördüğü şekiller. Ağırlıklar `data/network.npz` |
| `binaries.py`, `shapes.py`, `train.py` | Eğitim örnekleri, gerçek çift yıldızların tutulma biçimleri (`data/shapes.npz`), eğitim |
| `scan.py`, `vet.py`, `recheck.py` | Tarama, adayların incelenmesi, bağımsız ölçümle sınama |
| `heldout.py` | Zayıf sinyalleri aramaya girmemiş sektörlerde sınama (`data/heldout`) |
| `hosts.py` | Gezegeni bilinen yıldızlarda derin arama (`data/hosts`) |
| `habitability.py` | Yaşanabilirlik şartlarının değerlendirilmesi (`data/habitability`) |
| `ephemeris.py` | Sinyallerin periyodu ve anı, hatalarıyla. Gelecekteki geçişler |
| `neighbours.py` | Komşu yıldızlar (Gaia DR3, `data/neighbours.npz`): çukuru onlardan biri mi yapıyor? |
| `real.py` | Ağı NASA'nın gerçek gezegenlerinde ve sahte sinyallerinde sınama (`data/real`) |
| `cases.py`, `evaluate.py`, `audit.py` | Yapay gezegenler, sınav, setin denetimi |
| `build.py`, `native.py`, `speed.py` | C++ çekirdeğini derleme, çağırma, Python ile karşılaştırma |
| `detectors.py`, `report.py`, `figures.py` | Referans yöntemler, karşılaştırma, şekiller |
| `data/new/` | İkinci taramanın yıldızları, dosya listesi ve komşuları |
| `results/` | Tarama, inceleme ve sınav sonuçları |

## Kaynaklar

- Işık eğrileri: TESS, NASA. MAST arşivi ve açık Amazon kopyası. Tam kare eğrileri TESS-SPOC,
  [arXiv:2011.05495](https://arxiv.org/abs/2011.05495). QLP eğrileri MIT.
- Birçok sinyalle aynı ana düşen transitlere güvenmeme fikri: Kepler DR25 kataloğunun Skye sınavı,
  [arXiv:1710.06758](https://arxiv.org/abs/1710.06758).
- Bilinen gezegenler ve adaylar: NASA Exoplanet Archive.
- Derin öğrenme ağı: AstroNet-Triage-v2, [arXiv:2301.01371](https://arxiv.org/abs/2301.01371), ExoMiner++, [arXiv:2502.09790](https://arxiv.org/abs/2502.09790),
  RAVEN, [arXiv:2509.17645](https://arxiv.org/abs/2509.17645). Çok gezegenli yıldızların güvenilirliği: [arXiv:2103.12538](https://arxiv.org/abs/2103.12538). Çift yıldız kataloğu: [arXiv:2110.13382](https://arxiv.org/abs/2110.13382).
- Birinci sektörde teleskobun titrediği günler: [arXiv:1812.05881](https://arxiv.org/abs/1812.05881).
- İnceleme sınavlarının dayandığı yöntem: LEO-Vetter, [arXiv:2509.10619](https://arxiv.org/abs/2509.10619).
- Hızlı dönen yıldızlarda dalga ayıklama: [arXiv:2402.06835](https://arxiv.org/abs/2402.06835) ve
  [arXiv:2609.15493](https://arxiv.org/abs/2609.15493).
- TESS'in soğuk cüce adaylarının topluca yeniden incelenmesi: [arXiv:2607.23781](https://arxiv.org/abs/2607.23781).
- Yaşanabilirlik: şartların kaynakları kendi tablosunda. Küçük yıldızların gezegenlerinde kütle ve yarıçap ilişkisi: [Parviainen ve ark. 2024](https://www.aanda.org/10.1051/0004-6361/202449911).

## Lisans

Kod [MIT lisansı](../LICENSE) ile paylaşılıyor.
