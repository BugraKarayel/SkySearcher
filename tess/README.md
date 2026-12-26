# SkySearcher TESS

[English](README.en.md) | **Türkçe**

Küçük ve soğuk yıldızların yaşanabilir bölgesinde ve hemen içinde Dünya boyutunda gezegen adayı arar. SkySearcher'ın [Kepler
için yazılan algoritmasının](../README.md), NASA'nın TESS teleskobunun ölçümlerine uyarlanmış sürümüdür.

Yöntem transit yöntemi: gezegen yıldızının önünden geçerken yıldızın ışığı çok az düşer. Düşüşün derinliği
gezegenin yarıçapını, tekrar süresi yörünge periyodunu verir. Gezegende yaşam olup olmadığını söylemez, bu
yüzden bulunan şeye "aday" denir.

## Sonuç

5.650 yıldız 4 çekirdekli bir bulut makinesinde yaklaşık 6 dakikada tarandı. Arama, Dünya'nın aldığı ışığın 0,15 ile 6 katını alan
yörüngelere bakıyor (karşılaştırma: Venüs 1,9, Merkür 6,7). Bulunan her sinyale küçük bir [derin öğrenme ağı](#derin-öğrenme-ağı) bakıyor ve
gezegene mi, çift yıldıza veya gürültüye mi benzediğini söylüyor.

- Eşiği ve ağı 87 sinyal geçti. Bunların 37'si bilinen gezegen, 8'i bilinen aday. İçlerinde yaşanabilir bölgedeki
  TOI-700 d ve e ile TOI-715 b de var. Arama bunların yerini önceden bilmiyordu.
- Ağ, puan eşiğini geçen dört bilinen gezegeni yanlışlıkla eledi: TOI-1231 b, LHS 1140 c, TOI-789 c ve TOI-1266 c.
- **TOI-2433.01.** NASA'nın aday listesinde periyodu boş. Arama periyodu 65,459 gün, yarıçapı 1,57 Dünya olarak buldu.
  2026'da yayımlanan bağımsız bir çalışma da 65,459 gün veriyor ([arXiv:2607.23781](https://arxiv.org/abs/2607.23781)).
- **Yeni bir gezegen kanıtlanmadı.** NASA listelerinde olmayan 41 sinyal var (ağdan önce 73'tü). Yalnızca gürültü olsaydı da yaklaşık 50 sinyal
  beklenirdi. İncelemeyi 22 sinyal geçti, puanı 11'in altındakiler büyük olasılıkla gürültü.

Listelerde olmayan en dikkat çekici sinyaller. Hiçbiri doğrulanmış değil, yalnızca yeniden gözlenmeye değer. "Şüphe" ağın cevabı: sıfır
kararsız, eksi değer gezegene benziyor.

| Yıldız | Periyot | Yarıçap | Aldığı ışık (Dünya = 1) | Transit | Puan | Şüphe | Durumu |
|---|---|---|---|---|---|---|---|
| TIC 189017508 | 5,67 gün | 1,4 Dünya | 5,7, sıcak | 26 | 19,4 | -3,4 | En güçlüsü. Aynı sinyali Aralık 2026'da [Ronak Patel duyurdu](https://github.com/ronak14p/tic-189017508-super-earth-candidate). Işık yıldızın kendisinden azalıyor |
| TIC 437259912 | 11,54 gün | 1,2 Dünya | 3,4, sıcak | 6 | 13,7 | -1,1 | [Claybrook'un listesinde](https://github.com/AClaybrook/tess-planet-candidates) de var. Işık yıldızın kendisinden azalıyor. Gaia'da konumu beklenenden biraz fazla oynuyor (RUWE 1,45), görünmeyen bir eşi olabilir |
| TIC 20305594 | 2,63 gün | 1,0 Dünya | 4,4, sıcak | 33 | 13,4 | -0,5 | Baktığımız öteki listelerde yok. Işık yıldızın kendisinden azalıyor, ama çukur bu yörünge için biraz uzun |
| TIC 286201103 (TOI-6008) | 7,22 gün | 0,9 Dünya | 2,5, sıcak | 31 | 12,9 | -2,4 | Bilinen bir gezegeni olan yıldızda. 13 ve 14 açı saniyesi ötedeki iki sönük yıldız dışlanamadı |
| TIC 27305542 | 6,43 gün | 1,5 Dünya | 1,9, sıcak | 7 | 12,3 | -1,3 | Işık yıldızın kendisinden azalıyor. Yıldız yalnızca iki sektör izlenmiş |
| TIC 153065527 (TOI-406) | 21,54 gün | 1,1 Dünya | 1,4, yaşanabilir bölgenin iç kenarı | 9 | 11,4 | 0,4 | Zayıf, ağ da kararsız. 5 açı saniyesi ötedeki sönük komşusu dışlanamadı. [2024'teki çalışma](https://arxiv.org/abs/2409.11083) üçüncü transit bulamamıştı |

Işığın nereden azaldığı, transit sırasında kararan pikseller Gaia kataloğundaki komşularla karşılaştırılarak ölçüldü. Listedeki TIC 355815567 ve
TIC 417732194 de [başka](https://github.com/eumemic/exoplanets) [aramalarda](https://github.com/AClaybrook/tess-planet-candidates) duyuruldu.

![Üst üste bindirilmiş transitler](results/sekiller/transitler.png)

![Sinyallerin inceleme sonucu](results/sekiller/inceleme.png)

## Kurulum

```
cd tess                         deponun bu klasöründe çalış
python -m venv .venv
.venv\Scripts\activate          (Linux ve macOS: source .venv/bin/activate)
pip install -r requirements.txt
python -m pytest                veri indirmeden çalışır
python -m skysearcher.build     C++ çekirdeğini derler (Windows'ta önce: pip install ziglang)
python -m skysearcher.prepare   ışık eğrilerini indirir: 70.467 dosya, diskte 1,8 GB
```

İndirme, dosyaları NASA arşivinin açık Amazon kopyasından okur. Bulutta yaklaşık 20 dakika sürüyor. Ham dosyalar
saklanmaz, her yıldızın yalnızca 10 dakikalık ortalamaları diske yazılır. Yalnızca sınavdaki yıldızları
indirmek için `--exam` ekle. `data/raw` klasörün önceki sürümden kaldıysa sil ve yeniden indir, yoksa tam kare verisi eksik kalır.

## Kullanım

```
python -m skysearcher.scan 150428135          TOI-700: d ve e gezegenlerini bulur
python -m skysearcher.scan --all --limit 0    listedeki bütün yıldızlar
python -m skysearcher.vet                     bulunanları inceler, sonuç results/vetted.csv
python -m skysearcher.recheck --tic 259902632 bir sinyali aramada kullanılmayan ölçümlerde sınar
python -m skysearcher.shared                  ortak çukur anlarını yeniden hesaplar (liste hazır geliyor)
python -m skysearcher.figures                 şekilleri çizer
```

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

Puan eşiği 9,0 ve ağın sınırı birlikte seçildi: 1.000 `limit` yıldızının 10.000 karıştırılmış, yani gezegensiz eğrisinin %0,9'u ikisini birden
geçiyor. Ağ gürültünün çoğunu da tanıdığı için eşik önceki 10,6'dan aşağı inebildi.

| Grup | `dev` | `tune` | `test` | `final` | `limit` | `final2` | `final3` | `final4` | Ne işe yarar |
|---|---|---|---|---|---|---|---|---|---|
| `quiet` | 200 | 200 | 400 | 800 | 1.000 | 800 | 800 | 800 | Bilinen adayı olmayan yıldızlar. Yanlış alarm burada ölçülür, yapay gezegenler buraya eklenir. |
| `planet` | 7 | 0 | 13 | 0 | 0 | 0 | 0 | 0 | Yaşanabilir bölge yakınında bilinen gezegenler |
| `decoy` | 68 | 0 | 135 | 0 | 0 | 0 | 0 | 0 | Gezegen gibi görünen sahte sinyaller |

### Önceki sürümden bu sürüme

Ağ ve eşikler donduruldu, sonra hiç kullanılmamış 800 `final4` yıldızında bir kez sınandı. Aynı 9.600 soru iki kez arandı: önceki sürümle
(elle yazılmış biçim yoklaması, eşik 10,6) ve bu sürümle (derin öğrenme ağı, eşik 9,0).

| | Önceki sürüm | Bu sürüm |
|---|---|---|
| Gezegen sanılan komşu çift yıldız | 339/800 | **126/800** |
| Gezegen sanılan, biçimi gerçek bir çiftten alınmış tutulma | 358/800 | **246/800** |
| Gezegen sanılan sıyıran çift yıldız | **35/800** | 62/800 |
| Gezegen sanılan kısa periyotlu çift yıldız | 10/800 | 8/800 |
| Gezegensiz 1.600 eğride yanlış alarm | 19 | 12 |
| Yaşanabilir bölgede bulunan, rastgele 800 gezegen | %26,0 | %26,4 |
| Yaşanabilir bölgede bulunan, zor 1.600 gezegen (sinyali gürültünün 5-12 katı) | %51,2 | **%52,8** |
| Hemen içinde bulunan (1,5-6 kat ışık), rastgele 800 gezegen | %45,6 | %46,9 |
| Hemen içinde bulunan, zor 1.600 gezegen | %66,1 | **%70,4** |

- **Komşu çift yıldızların çoğu artık eleniyor.** Fark komşu çiftlerde 23 ile 30 puan, gerçek biçimlerde 11 ile 17 puan arasında (%95 güven
  aralığı). Bütün çiftler bir gezegen kadar sığ yapıldı, yani soru bilerek zor.
- **Toplamda gezegen kaybedilmedi, biraz kazanıldı.** Zor gezegenlerde kazanç yaşanabilir bölgede 0,1 ile 3,1, hemen içinde 2,8 ile 5,9 puan
  arasında. Kazanç zayıf sinyallerden geliyor. Çok güçlü sinyallerde ağ birkaç gezegeni yanlışlıkla eliyor.
- **Bedeli sıyıran çiftler.** Yıldızın kendisi çiftse eski yoklama daha iyiydi. `vet.py` içindeki eğri sınavlarından sonra bunlardan 59'u kalıyor
  (önceki sürümde 27). Dört tür birlikte sayılınca kalan çift sayısı 611'den 402'ye iniyor (3.200 içinde).
- **Gerçek sinyallerde.** Soğuk yıldızların çevresinde bilinen 27 sahte sinyalin 20'sini ağ eliyor (eski yoklama 1'ini), 248 gezegenin 10'unu
  yanlışlıkla atıyor (eski yoklama 7'sini). Bu sinyaller eğitimde kullanılmadı. Sahtelerin çoğunun periyodu aradığımız aralıktan kısa, sayı da az,
  bu yüzden asıl ölçü yukarıdaki sınav.

![Gezegen sanılan çift yıldızlar](results/sekiller/cift_yildizlar.png)

![Sinyalin gücüne göre bulunan yapay gezegenler](results/sekiller/bulma_orani.png)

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

İlk sürüm, 11,0 eşiğiyle, 548 `test` yıldızında bir kez çalıştırıldı.

| | `test` |
|---|---|
| Bulunan yapay gezegen, hepsi | %21 (%16-24) |
| Bulunan gerçek gezegen | 11/14 |
| Gezegen sanılan gerçek sahte sinyal | 4/135 |
| Gezegen sanılan yapay çift yıldız | sıyıran 15/400, kısa periyotlu 2/400 |
| En yüksek bellek | 259 MB |

Bulunan gerçek gezegenler: Gliese 12 b, TOI-700 d ve e, TOI-715 b, TOI-1231 b, TOI-1452 b, TOI-1468 c,
TOI-2094 b, TOI-5713 b, TOI-6002 b, LP 791-18 c. Kaçanlar: LP 890-9 c, TOI-1806.01, TOI-2285.01.

`test`, `final`, `final2`, `final3` ve `final4` artık görüldü. Algoritma değişirse bağımsız sınav için yeni yıldız gerekir.

```
python -m skysearcher.evaluate skysearcher.network:search --split dev --binaries 1 --near 1
python -m skysearcher.audit
```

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
- **Neyle eğitildi?** Gerçek yıldızların ham eğrilerine gezegenler ve çift yıldızlar eklendi (`binaries.py`), eğri temizlendi ve arandı. Ağa
  aramanın bulduğu adaylar gösterildi: 30.548 gezegen, 17.700 çift yıldız ve karıştırılmış eğrilerden
  çıkan 9.607 gürültü adayı. Yalnızca kendi yapay
  çiftleriyle eğitilen bir ağın gerçek sahte sinyallerde yazı tura kadar kaldığı [gösterildi](https://arxiv.org/abs/2610.42009). Bu yüzden
  tutulmaların bir bölümünün biçimi [TESS'in çift yıldız kataloğundaki](https://arxiv.org/abs/2110.13382) 696 gerçek çiftten alındı
  (`shapes.py`).
- **Ne kadar büyük?** Dört küçük ağın ortalaması, her biri 23.800 ağırlık, dosyası 0,4 MB. Eğitim PyTorch ister (`train.py`), kullanmak istemez:
  hesap numpy ile aday başına birkaç milisaniye sürer.
- **Cevabı ne demek?** `doubt` sütunu ağın şüphesidir: ln(gezegen değil / gezegen). Sıfır kararsızlık, eksi değer gezegene benzerlik demektir.
  Oranlar eğitim setine göredir, gökyüzündeki gerçek olasılık değildir.

## Adaylar nasıl inceleniyor?

`vet.py` her adaya sırayla şunları sorar ve ilk takıldığı yeri yazar:

1. NASA'nın gezegen ve aday listelerinde var mı?
2. Aynı sinyal, en çok üç piksel ötedeki bir yıldızın bilinen sinyali mi? Transitler aynı yıldızın bilinen başka bir gezegenine mi ait?
3. Aynı anda başka yıldızlarda da çukur var mı? Varsa kaynak yıldız değil teleskoptur.
4. Işık, yıldızın kendisinden mi yoksa komşusundan mı azalıyor?
5. Tek ve çift numaralı transitler aynı derinlikte mi? Değilse çift yıldız olabilir.
6. Yörüngenin başka yerinde benzer bir çukur var mı?
7. Derin öğrenme ağı adayı gezegene benzetiyor mu? Yıldızın bilinen öteki gezegenlerinin transitleri önce atılır.
8. Transitler veri boşluklarının kenarında mı? Kenarlarda temizleme hataya açıktır.
9. En güçlü transit çıkarılınca sinyal kalıyor mu?
10. Yıldızın kendi ölçümleri karıştırılınca aynı puan çıkıyor mu? Önce 100, bunu geçenler için 1.000 karıştırma yapılır.
    Bilinen öteki gezegenlerin transitleri önce atılır, yoksa karışınca kendileri yüksek puan üretir.

## Bilinen sınırlar

- **Listede olmayan zayıf sinyaller keşif değildir.** 5.650 yıldız tarandığında binde birlik bir şans olayı bile
  yaklaşık 6 kez beklenir.
- Transit yalnızca yarıçapı ve periyodu verir. Kütle, atmosfer ve yaşam hakkında bir şey söylemez.
- Yıldızların yarıçapı ve sıcaklığı TESS kataloğundan. Buradaki hata gezegenin yarıçapına aynen geçer.
- Yıldızın kenarına çok yakın geçen gerçek bir gezegen çift yıldız sanılıp elenebilir.
- İkinci tutulması görünmeyen, düz dipli bir komşu çift yıldız yalnızca eğriye bakarak gezegenden ayırt edilemez. Ağ da ayıramaz. Bunun için
  piksellere, Gaia ölçümlerine veya yeni gözlemlere bakmak gerekir.
- En az üç transit gerekir. Yalnızca iki transiti ölçülmüş bir gezegen, sinyali ne kadar güçlü olursa olsun listelenmez.
- Az gözlenen yıldızda periyodun katları birbirinden ayırt edilemeyebilir.
- Yalnızca en az bir sektörde 2 dakikalık ölçümü olan yıldızlar tarandı. Tam kare görüntülerdeki milyonlarca yıldız kapsam dışı.
- Tam kare eğrileri 27-81. sektörlerden alınıyor. Daha eskileri 30 dakikada bir ölçüldü, daha yenileri henüz açık kopyada yok.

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
| `cases.py`, `evaluate.py`, `audit.py` | Yapay gezegenler, sınav, setin denetimi |
| `build.py`, `native.py`, `speed.py` | C++ çekirdeğini derleme, çağırma, Python ile karşılaştırma |
| `detectors.py`, `report.py`, `figures.py` | Referans yöntemler, karşılaştırma, şekiller |
| `results/` | Tarama, inceleme ve sınav sonuçları |

## Kaynaklar

- Işık eğrileri: TESS, NASA. MAST arşivi ve açık Amazon kopyası. Tam kare eğrileri TESS-SPOC,
  [arXiv:2011.05495](https://arxiv.org/abs/2011.05495). QLP eğrileri MIT.
- Birçok sinyalle aynı ana düşen transitlere güvenmeme fikri: Kepler DR25 kataloğunun Skye sınavı,
  [arXiv:1710.06758](https://arxiv.org/abs/1710.06758).
- Bilinen gezegenler ve adaylar: NASA Exoplanet Archive.
- Derin öğrenme ağı: AstroNet-Triage-v2, [arXiv:2301.01371](https://arxiv.org/abs/2301.01371), ExoMiner++, [arXiv:2502.09790](https://arxiv.org/abs/2502.09790),
  RAVEN, [arXiv:2509.17645](https://arxiv.org/abs/2509.17645). Çift yıldız kataloğu: [arXiv:2110.13382](https://arxiv.org/abs/2110.13382).
- Birinci sektörde teleskobun titrediği günler: [arXiv:1812.05881](https://arxiv.org/abs/1812.05881).
- İnceleme sınavlarının dayandığı yöntem: LEO-Vetter, [arXiv:2509.10619](https://arxiv.org/abs/2509.10619).
- Hızlı dönen yıldızlarda dalga ayıklama: [arXiv:2402.06835](https://arxiv.org/abs/2402.06835) ve
  [arXiv:2609.15493](https://arxiv.org/abs/2609.15493).
- TESS'in soğuk cüce adaylarının topluca yeniden incelenmesi: [arXiv:2607.23781](https://arxiv.org/abs/2607.23781).

## Lisans

Kod [MIT lisansı](../LICENSE) ile paylaşılıyor.
