# SkySearcher

[English](README.en.md) | **Türkçe**

Küçük ve soğuk yıldızların yaşanabilir bölgesinde Dünya boyutunda gezegen adayı arayan,
sıradan bir dizüstünde hızlı çalışan bir algoritma.

Yöntem transit yöntemi: gezegen yıldızının önünden geçerken yıldızın ışığı çok az düşer.
Düşüşün derinliği gezegenin yarıçapını, tekrar süresi yörünge periyodunu verir. Gezegende
yaşam olup olmadığını söylemez, bu yüzden bulunan şeye "aday" denir.

## Durum

- [x] 1. adım: veri seti ve ölçüt
- [x] 2. adım: BLS ve TLS referansı
- [x] 3. adım: hafif algoritma
- [x] C++ çekirdeği: temizlik ve arama
- [x] Çift yıldız elemesi: V biçimi ve periyot katı yoklamaları
- [x] Büyük tarama: 5.496 soğuk yıldızın tamamı ([rapor](survey/README.md))
- [x] Hızlı dönen lekeli yıldızlar için dalga ayıklama, üçte bir oranında kısalan temizlik
- [x] TESS sürümü: 5.650 yıldızın taraması ([tess klasörü](tess/README.md))
- [x] TESS: çift yıldızları ve gürültüyü ayıklayan derin öğrenme ağı
- [x] TESS: gezegeni bilinen 180 yıldızda ikinci gezegen araması
- [x] TESS: yaşanabilirlik şartlarının değerlendirilmesi
- [x] TESS: 11.192 yeni yıldızın taraması
- [x] TESS: zayıf sinyallerin aramaya girmemiş sektörlerde sınanması (12'sinden 3'ü desteklendi, hiçbiri doğrulanmadı)

Büyük taramada bilinen 39 küçük gezegen ve adayın 35'i bulundu. Kesin yeni bir gezegen çıkmadı. Dört zayıf sinyal,
başka bir veriyle bakılmaya değer olarak listelendi.

TESS'te iki taramada 16.842 yıldıza bakıldı. TOI-700 d ve e gibi bilinen gezegenler, yerleri verilmeden bulundu. Yeni bir gezegen
kanıtlanmadı: en güçlü yeni sinyalleri başka araştırmacılar daha önce duyurmuş, geri kalanların çoğu gürültüden ayırt edilemiyor.

Bu sayfa Kepler sürümünü anlatır. NASA'nın TESS teleskobuna uyarlanan sürüm `tess/` klasöründe kendi kodu, testleri,
sonuçları ve [açıklamasıyla](tess/README.md) duruyor.

## Kurulum

```
python -m venv .venv
.venv\Scripts\activate          (Linux ve macOS: source .venv/bin/activate)
pip install -r requirements.txt
python -m pytest                veri indirmeden çalışır
python -m skysearcher.prepare   ışık eğrilerini indirir: yaklaşık 11 GB trafik, diskte 720 MB
python -m skysearcher.audit     seti NASA kataloğuyla karşılaştırır
```

İndirme yarıda kesilirse aynı komut kaldığı yerden sürer. Cevap vermeyen dosya giderek uzayan aralarla beş kez istenir. İnmeyen yıldız
ötekileri durdurmaz, sonda bildirilir ve komut 1 koduyla biter. Yarım kalmış veya bozuk bir eğri dosyası silinip yeniden indirilir.

C++ çekirdeği isteğe bağlıdır ama taramayı 4-5 kat, çok çekirdekle daha da hızlandırır:

```
pip install ziglang             Windows'ta gerekli: derleyiciyi pip ile kurar
python -m skysearcher.build     çekirdeği bu bilgisayarın işlemcisine göre derler
python -m skysearcher.speed     Python ve C++ sürümlerini bu bilgisayarda karşılaştırır
```

`cpp/` klasöründeki kod çekirdek derlendikten sonra değiştiyse program bunu söyler. O zaman çekirdeği yeniden derle.

## Set

Kepler'in gözlediği 5.496 soğuk cüceden (4.200 K altı) seçilen 377 yıldız. Liste `data/stars.csv`
dosyasında, bilinen sinyaller `data/signals.csv` dosyasında.

| Grup | Yıldız | Ne işe yarar |
|---|---|---|
| `quiet` | 300 | Bilinen adayı olmayan, rastgele seçilmiş yıldızlar. Yanlış alarm burada ölçülür, yapay gezegenler buraya eklenir. |
| `planet` | 30 | Yaşanabilir bölge yakınında 35 gerçek gezegen veya güçlü aday (Kepler-186 f, Kepler-1649 c gibi). |
| `decoy` | 47 | Gezegen gibi görünen sahte sinyaller, çoğu birbirini örten çift yıldız. |

Bu 377 yıldızın yanına, çift yıldız elemesini ayarlamak ve sınamak için 369 yeni yıldız eklendi. Soğuk
yıldızlardaki sahte sinyallerin neredeyse tamamı ilk sette kullanıldığı için yeni sahteler ve gezegenler
5.000 K'ye kadar olan yıldızlardan geliyor. Yeni sakin yıldızlar yine 4.200 K altında.

Temizleme adımı değişince 765 yıldız daha eklendi (`tune2` ve `final`). Soğuk yıldızların tamamı büyük taramada
görüldüğü için `final` bölümündeki sakin yıldızların yarısı 4.200-4.500 K arasından seçildi: onlara daha önce hiç
bakılmamıştı. Yeni sahteler ve gezegenler 5.400 K'ye kadar olan yıldızlardan.

| Bölüm | Sakin | Gezegen | Sahte | Ne zaman kullanılır |
|---|---|---|---|---|
| `dev` | 100 | 10 | 16 | Ayar |
| `tune` | 0 | 5 | 51 | Ayar |
| `test` | 200 | 20 | 31 | İlk sınav. Görüldü, artık bağımsız değil. |
| `fresh` | 200 | 11 | 102 | Çift yıldız elemesinin sınavı. Bu da artık görüldü. |
| `tune2` | 200 | 0 | 40 | Ayar |
| `final` | 400 | 5 | 120 | Yeni temizleme adımının sınavı. Bu da artık görüldü. |

Yapay gezegenler 0,7-1,7 Dünya yarıçapında ve Dünya'nın aldığı ışığın 0,22-1,5 katını alacak uzaklıktadır.

**Kural:** ayar yaparken yalnızca `dev`, `tune` ve `tune2` kullanılır. Sınav bölümü en sonda bir kez çalıştırılır,
yoksa algoritma sınavı ezberler ve sonuç gerçeği göstermez. Algoritma yeniden değişirse yeni yıldız gerekir.

## Ölçüt

```
python -m skysearcher.evaluate skysearcher.detectors:bls --split dev --limit 4   hızlı deneme
python -m skysearcher.evaluate skysearcher.detectors:bls --split dev             tam sınav
python -m skysearcher.evaluate skysearcher.native:light --split dev --binaries 2 yapay çift yıldızlarla
```

- `recall`: gezegensiz eğrilerin yalnızca %1'inin geçebildiği eşikte, yapay gezegenlerin bulunan oranı.
  `recall_95` bunun %95 güven aralığıdır.
- `recall_by_snr`: aynı oran, sinyalin gürültüye göre gücüne ayrılmış halde.
- `alias_rate`: gezegeni gören ama periyodunun katını veya kesrini söyleyen durumlar.
- `real_planets_found`, `decoys_accepted`: gerçek gezegenlerden kaçı bulundu, sahtelerden kaçı yutuldu.
- `grazing_accepted`, `short_accepted`: yapay çift yıldızlardan kaçı gezegen sanıldı. İlki uzun periyotlu
  ve yıldızın kenarını sıyıranlar, ikincisi 0,2-2 gün periyotlu olanlar.
- `stars_per_hour_per_core`: tek çekirdekte saatte taranan yıldız.
- `peak_mb`, `search_mb`: arama sırasında bütün sürecin en yüksek belleği ve bunun aramaya düşen payı.

Uzun sınavlar yarıda kesilirse aynı komut kaldığı yerden sürer. Yöntemi değiştirdiysen `--fresh` ekle.
İki yöntemi aynı örneklerde yan yana koymak için:

```
python -m skysearcher.report results/bls_test.csv results/light_test.csv
```

`--limit` ile eşik birkaç eğriden hesaplanır, bu yüzden o sayılar yalnızca kodun çalıştığını gösterir.

Yeni bir yöntem denemek için `detector(lc, star)` biçiminde bir fonksiyon yaz ve `Candidate` listesi
döndür. Örnek: `skysearcher/detectors.py`.

## Setin denetimi

- Bilinen 52 gezegen ve adayın 52'si de temizlenmiş eğride kataloğun verdiği anda görünüyor (3 sigma üstü).
  Ölçülen derinlik kataloğun ortanca %92'si. Katalog en derin noktayı, bu ölçüm transitin ortalamasını verir.
- Yıldızların gürültüsü kataloğun değeriyle uyumlu: oran ortanca 0,85.
- Temizleme, eklenen transitlerin derinliğinin ortanca %89'unu koruyor.
- Yapay gezegenlerin %59'unun beklenen sinyal/gürültüsü 7'nin üstünde. Kalanı bilerek zor bırakıldı.

## Sonuç

### İlk sınav: BLS ve TLS ile karşılaştırma

Bu tablo, çift yıldız elemesi eklenmeden önceki sürümün sonucudur.

Hiç ayar yapılmamış 251 `test` yıldızında bir kez çalıştırıldı. 200 yapay gezegen, 400 gezegensiz eğri,
24 gerçek gezegen veya aday, 31 sahte sinyal. Tablo bir çekirdekte, bulut makinesinde ölçüldü.

| | Hafif algoritma | BLS | Hızlı TLS |
|---|---|---|---|
| Bulunan yapay gezegen, %1 yanlış alarmda | %54 (%46-60) | %54 (%44-60) | %52 (%44-58) |
| Bulunan gerçek gezegen | 22/24 | 17/24 | 19/24 |
| Gezegen sanılan sahte sinyal | 8/31 | 17/31 | 17/31 |
| Arama süresi, yıldız başına | 0,11 sn | 10,5 sn | 16,6 sn |
| Saatte taranan yıldız, yalnızca arama | 33.500 | 340 | 220 |
| En yüksek bellek | 202 MB | 224 MB | 265 MB |

- **Yapay gezegenlerde üç yöntem eşit.** Hafif algoritma ile BLS'nin farkı -2 ile +6 puan arasında,
  yani sıfırdan ayırt edilemiyor. Kazanç hızda: arama yaklaşık 100 kat kısa.
- **Eğriyi temizlemek de zaman alıyor.** Yıldız başına yaklaşık 0,2 saniye. O da sayılınca hafif
  algoritma saatte yaklaşık 11.500 yıldız tarıyor ve BLS'den yaklaşık 34 kat hızlı.
- **Sınırı sinyalin gücü çiziyor.** Sinyal/gürültüsü 10'un üstündeki gezegenlerin %96'sı bulunuyor,
  7-10 arasında %65'i, 7'nin altında yalnızca %5'i.
- **Gerçek gezegenlerdeki üstünlük küçük bir sayıya dayanıyor.** 24 sinyal kesin bir oran vermeye yetmez.
  Kaçan ikisi K00448.02 ve K08012.01.

### İkinci sınav: çift yıldız elemesi

Daha önce hiç kullanılmamış 313 `fresh` yıldızında, eşikler belirlendikten sonra bir kez çalıştırıldı. İki
sürüm aynı örnekleri gördü. Eşik ikisinde de aynı çıktı (%1 yanlış alarmda 9,63).

| | Eski sürüm | Yeni sürüm |
|---|---|---|
| Gezegen sanılan gerçek sahte sinyal | 8/102 | 2/102 |
| Gezegen sanılan yapay sıyıran çift yıldız | 204/400 (%51) | 14/400 (%3,5) |
| Gezegen sanılan yapay kısa periyotlu çift yıldız | 23/400 (%5,8) | 3/400 (%0,8) |
| Bulunan yapay gezegen | 232/400 (%58,0) | 226/400 (%56,5) |
| Bulunan gerçek gezegen | 12/12 | 12/12 |

- **Bedeli küçük.** Eski sürümün bulduğu her 100 yapay gezegenden 2-3'ü artık eleniyor. Bunların transiti
  kısa, yani onlar da yıldızın kenarına yakın geçiyor.
- **Yapay çift yıldızlar basitleştirilmiş bir model.** Eş karanlık bir disk, yörünge dairesel. Gerçek çiftlerde
  oran farklı olabilir. Gerçek sahtelerdeki 8'den 2'ye düşüş aynı yönde ama küçük bir sayı.
- **Kalan 2 sahte:** 3962728 ve 6675056.
- İlk sınavda gezegen sanılan 8 sahtenin 7'si de artık eleniyor (kalan: 5513833), 24 gerçek gezegenin yine
  22'si bulunuyor. Bu yıldızlar yoklamaların fikir kaynağı olduğu için bağımsız kanıt sayılmaz.

### Üçüncü sınav: yeni temizleme adımı

525 `final` yıldızında bir kez çalıştırıldı. Eski ve yeni sürüm aynı 1.200 yapay gezegeni ve 1.600 gezegensiz eğriyi gördü.
Arama aynı, yalnızca temizlik değişti. Eşik ikisinde de aynı çıktı (%1 yanlış alarmda 9,53).

| | Eski temizlik | Yeni temizlik |
|---|---|---|
| Bulunan yapay gezegen | 501/1.200 (%41,8) | 503/1.200 (%41,9) |
| Gezegen sanılan gerçek sahte sinyal | 2/120 | 2/120 |
| Gezegen sanılan yapay sıyıran çift yıldız | 11/400 | 11/400 |
| Gezegen sanılan yapay kısa periyotlu çift yıldız | 1/400 | 1/400 |
| Bulunan gerçek gezegen | 4/5 | 4/5 |
| Temizlik süresi, yıldız başına | 36 ms | 26 ms |

- **Kepler'de kazanç yalnızca hızda.** Bulma oranı değişmedi, çünkü bu 400 yıldızın hiçbirinde dalgaları çıkarmak gürültüyü
  %20'den fazla azaltmadı. Yeni adım hızlı dönen lekeli yıldızlar için, onlar da Kepler'de seyrek.
- **Oranın önceki sınavlardan düşük çıkması yıldızlardan.** 4.200-4.500 K arasındaki yıldızlar daha büyük, aynı gezegen
  onlarda daha sığ bir iz bırakıyor. Soğuk yarıda oran %58, sıcak yarıda %26.
- **Eşik biraz gevşek.** 9,2 puanı `final` yıldızlarında gezegensiz eğrilerin %2,1'i, 4.200 K altındakilerin %1,6'sı
  geçiyor. Büyük taramadaki oran da %1,5'ti. Tam %1 için 9,5 kullanılmalı.

## Hafif algoritma nasıl çalışıyor?

Kod: `skysearcher/lightcurve.py` (temizlik) ve `skysearcher/light.py` (arama).

**Temizlik.** Yıldızın kendi parlaklığı lekeleri ve dönmesi yüzünden değişir. Uç değerlere aldırmayan kayan bir parabol
bu yavaş değişimi izler ve eğri ona bölünür. Pencere 3 günden 0,8 güne doğru kısaltılır, kısaltmak işe yaramadığı anda
durulur. Bir iki günde bir dönen lekeli yıldızda hiçbir pencere yetmez. Öyle bir eğriden önce en çok altı düzenli dalga
çıkarılır ve sonuç yalnızca gürültü belirgin azalıyorsa kullanılır.

**Arama.**

1. **Bir kez puanla.** Eğrinin her noktası için "transit burada olsaydı ne kadar belirgin olurdu?"
   sorusu tek geçişte yanıtlanır.
2. **Topla.** Her periyot için bu hazır puanlar üst üste eklenir. BLS ise her periyotta bütün eğriyi
   yeniden katlar. Hız farkının asıl kaynağı bu.
3. **İncelt.** Yalnızca en iyi 100 periyot ince adımlarla yeniden ölçülür.
4. **Yokla.** Transitler benzer derinlikte mi, yörüngenin geri kalanı sakin mi, sinyal içteki daha
   hızlı bir gezegenin periyodunun katı mı, yarıçap 4 Dünya yarıçapından küçük mü?
5. **Çift yıldızı ayıkla.** Üç ipucu var. Çukur, ortadan geçen bir gezegenin transitinden çok kısaysa ve
   V biçimine benziyorsa sıyıran çift yıldızdır. Transitler arasında 0,2 güne kadar inen bir periyotla tekrar eden
   çukurlar varsa sinyal kısa periyotlu bir çiftin katıdır. Silinen bir sinyalin periyodunda ikinci bir çukur
   çıkıyorsa ikinci tutulmadır, ilk sinyal de geri alınır.
6. **Çıkar, yeniden ara.** Açıklanan sinyalin verisi silinir, altında kalan gezegenler aranır.

Yıldız taramak için:

```
python -m skysearcher.scan 8120608       Kepler-186: e ve f gezegenlerini bulur
```

Eğrisi olmayan yıldız indirilir. İnmezse bir satırla bildirilir, verilen öteki yıldızlar yine taranır ve komut 1 koduyla biter.

Puanı 9,2'yi geçenler listelenir. Gezegensiz eğrilerin `dev` yıldızlarında %1'i, bütün soğuk yıldızlarda %1,5'i bu
puanı geçiyor, yani listeye giren her şey gezegen değildir. Yarıçap, eklenen gezegenlerde ortanca %3 küçük ölçüldü.
Gerçek yıldızlarda buna yıldızın kendi yarıçapındaki hata eklenir.

## C++ çekirdeği

Klasör: `cpp/`. Temizlik ve aramanın tamamı C++'ta. İndirme, tablolar ve sınav Python'da kalıyor, çünkü
tarama sırasında zaman almıyorlar. Çekirdek derliyse `scan` komutu onu kendiliğinden kullanır.

Çift yıldız elemesinden önce ölçüldü. 94 yıldızın ortalaması, 4 çekirdekli bulut makinesinde:

| Yıldız başına | Python | C++ |
|---|---|---|
| Temizlik | 191 ms | 27 ms |
| Arama | 162 ms | 52 ms |
| Toplam, tek çekirdek | 353 ms | 79 ms |
| Okuma dahil, 4 çekirdek | | 22 ms (saatte yaklaşık 160.000 yıldız) |

Temizliğin kısa pencereleri atlayan yeni sürümü `final` yıldızlarında 36 yerine 26 ms sürüyor.

Python sürümünün döngüleri zaten numba ile makine koduna çevriliyordu. Kazanç dilden çok, işlemciye uygun
yazmaktan geliyor:

- **Temizlikte ortanca, sıralamak yerine sayarak bulunuyor.** Komşu pencerenin ortancası iyi bir tahmin.
  "Bundan küçük kaç değer var?" sorusunu işlemci sekizer sekizer yanıtlıyor.
- **Aramada 16 bitlik tam sayılar toplanıyor.** Tek komuta sekiz yerine on altı sayı sığıyor. Birim her
  yıldız için taşma olmayacak biçimde seçiliyor.
- **Komşu 32 periyot birlikte işleniyor.** Hepsi belleğin aynı küçük bölümünü okuduğu için veri işlemcinin
  en hızlı önbelleğinde kalıyor.
- **İncelten adımda yan yana başlangıç anları birlikte ölçülüyor.**

Sonuçlar aynı: 377 yıldızın hepsinde eşiği geçen adaylar Python sürümüyle örtüşüyor. `dev` yıldızlarından
üretilen 1.026 sınav örneğinde de aynı gezegenler bulundu, yalnızca birinin puanı belirgin değişti (14,0 yerine
13,5). Bu yüzden ilk sınavın sonuçları C++ sürümü için de geçerli. Çift yıldız elemesi
eklendikten sonra 682 `dev` ve `tune` örneğinin 681'inde iki sürüm aynı adayları verdi, kalan birinin puanı tam eşikteydi (9,2003).
İkinci sınav C++ sürümüyle yapıldı.

Testler her değişiklikte GitHub'da hem Linux hem Windows makinesinde çalışır ve orada derlenen çekirdeği Python
sürümüyle karşılaştırır (`.github/workflows/tests.yml`). Çekirdek orada derlenemezse testler başarısız olur.
Windows derlemesi ayrıca 21 yıldızda Wine ile denendi.

### Bilinen zayıflıkları

- Yıldızın kenarına çok yakın geçen gerçek bir gezegen, sıyıran çift yıldızdan ayırt edilemiyor ve elenebiliyor.
- Yoklama transit süresini yıldızın yarıçap ve kütlesinden bekliyor. Katalogdaki yarıçap olduğundan büyükse
  gerçek bir gezegenin transiti de fazla kısa görünür.
- Çok basık yörüngeli bir gezegenin transiti de beklenenden kısa olabilir.

## Referanslardan öğrenilenler (`dev`)

- **BLS ile TLS arasında anlamlı fark yok** (fark -6 ile +2 puan arasında). TLS makalesindeki üstünlük
  (%93'e %76) burada görünmüyor. Olası neden, birkaç saatlik transitin yarım saatlik ölçümlerde yalnızca
  6-12 noktayla temsil edilmesi: yuvarlak dip ile kutu ayırt edilemiyor.
- **Hızlı TLS güvenilir bir vekil.** TLS'nin asıl biçimi yıldız başına yaklaşık 60 saniye sürüyor.
  76 örnekte ikisi de aynı sayıda gezegeni buldu, puanları neredeyse aynı (korelasyon 0,999).
- **Puanlama belirleyici.** BLS'nin ham sinyal/gürültü puanıyla oran %28'de kalıyor. Tepeyi periyot
  tablosunun geri kalanıyla kıyaslayan SDE puanı bunu %51'e çıkarıyor.
- **İç gezegenler dış gezegenleri gizliyor.** BLS'nin kaçırdığı 4 gerçek gezegenin 4'ünde de iç gezegenin
  periyodunun tam 2, 3 veya 4 katında daha güçlü bir tepe vardı (Kepler-186, 26 ve 283).

## Dosyalar

| Dosya | İçerik |
|---|---|
| `catalog.py` | Yıldız seçimi, NASA arşivinden indirme |
| `lightcurve.py` | FITS okuma, yıldızın kendi değişimini ve dönme dalgalarını ayıklama |
| `cases.py` | Yapay transit, karıştırılmış eğri, sınav örnekleri |
| `evaluate.py` | Doğru cevabı tanıma, eşik, bulma oranı, süre, bellek |
| `light.py` | Hafif algoritma, okunması kolay Python sürümü |
| `cpp/clean.cpp`, `cpp/search.cpp` | Aynı işin C++ sürümü: temizlik ve arama |
| `cpp/simd.hpp`, `cpp/api.cpp` | Vektör yazmaçları, Python'dan çağrılan işlevler |
| `build.py`, `native.py`, `speed.py` | C++ çekirdeğini derleme, çağırma, Python ile karşılaştırma |
| `scan.py` | Yıldız tarama komutu |
| `survey.py`, `vet.py`, `pixels.py` | Büyük tarama, adayların incelenmesi, piksel yoklaması |
| `publish.py`, `figures.py` | `survey/` klasöründeki tablolar ve grafikler |
| `survey/` | Büyük taramanın raporu, aday listesi ve grafikleri |
| `detectors.py` | Referans yöntemler: BLS ve TLS |
| `report.py` | Yöntemleri aynı örneklerde karşılaştırma |
| `audit.py` | Setin denetimi |

## Bilinen sınırlar

- Yapay transitler Kepler'in kendi düzeltmesinden sonraki veriye ekleniyor. Uzay aracı kaynaklı
  hataların düzeltilmesi sırasında oluşan küçük kayıplar ölçülmüyor.
- Yıldızların yarıçap ve kütlesi Kepler DR25 kataloğundan. Bazıları sonradan düzeltildi, örneğin
  Kepler-1649. Arama aralığı bu yüzden yaşanabilir bölgeden biraz geniş tutuldu.
- Sınavdaki sahte sinyallerden yalnızca ışık eğrisinden anlaşılabilenler alındı. Komşu yıldızdan bulaşan ışığı
  `scan` komutu ayırmaz, bunun için görüntü verisi kullanan `pixels.py` var.
- Bütün soğuk Kepler yıldızları artık tarandı. Algoritma yeniden değişirse bağımsız sınav için 4.200 K'den sıcak, yeni
  yıldızlar gerekir.
- [Büyük taramanın raporu](survey/README.md) eski temizleme adımıyla üretildi. Yeni adım yalnızca çok az sayıda oynak yıldızı
  değiştirdiği için tarama yinelenmedi.
- "Gezegensiz" eğrilerin bir bölümünde henüz bilinmeyen gerçek bir gezegen olabilir. Bu, yanlış alarmı
  olduğundan biraz yüksek gösterir.

Veri: NASA Exoplanet Archive (Kepler DR25) ve MAST.

## Lisans

Kod [MIT lisansı](LICENSE) ile paylaşılıyor.
