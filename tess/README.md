# SkySearcher TESS

[English](README.en.md) | **Türkçe**

Küçük ve soğuk yıldızların yaşanabilir bölgesinde Dünya boyutunda gezegen adayı arar. SkySearcher'ın [Kepler
için yazılan algoritmasının](../README.md), NASA'nın TESS teleskobunun ölçümlerine uyarlanmış sürümüdür.

Yöntem transit yöntemi: gezegen yıldızının önünden geçerken yıldızın ışığı çok az düşer. Düşüşün derinliği
gezegenin yarıçapını, tekrar süresi yörünge periyodunu verir. Gezegende yaşam olup olmadığını söylemez, bu
yüzden bulunan şeye "aday" denir.

## Sonuç

5.650 yıldız 4 çekirdekli bir bulut makinesinde yaklaşık 4 dakikada tarandı.

- Eşiği 68 sinyal geçti. Bunların 14'ü bilinen gezegen, 3'ü bilinen aday. İçlerinde yaşanabilir bölgedeki
  TOI-700 d ve e ile TOI-715 b de var. Arama bunların yerini önceden bilmiyordu.
- **TOI-2433.01.** NASA'nın aday listesinde periyodu boş. Arama periyodu 65,460 gün, yarıçapı 1,57 Dünya olarak buldu.
  2026'da yayımlanan bağımsız bir çalışma da 65,459 gün veriyor ([arXiv:2607.23781](https://arxiv.org/abs/2607.23781)).
- Yeni bir gezegen kanıtlanmadı. İncelemeyi geçen ve NASA listelerinde olmayan 5 zayıf sinyal kaldı. İkisi (TIC 259902632 ve
  TIC 219704346) aramada kullanılmayan ölçümde görünmedi. TIC 122574885 (61,09 gün) tam sınırda: yıldızın karıştırılmış
  ölçümleri 1.000 denemenin 9'unda aynı puanı veriyor. Kalan ikisi de doğrulanmış değil, yalnızca yeniden gözlenmeye
  değer ipuçları:

| Yıldız | Periyot | Yarıçap | Aldığı ışık | Transit | Zayıf yanı |
|---|---|---|---|---|---|
| TIC 441503832 | 22,14 gün | 1,42 Dünya | Dünya'nın 0,78 katı, yaşanabilir bölgede | 4 | Yalnızca 4 transit var |
| TIC 286201103 (TOI-6008) | 7,22 gün | 0,94 Dünya | Dünya'nın 2,47 katı, fazla sıcak | 31 | Her transit tek başına gürültünün içinde |

![Üst üste bindirilmiş transitler](results/sekiller/transitler.png)

![68 sinyalin inceleme sonucu](results/sekiller/inceleme.png)

## Kurulum

```
cd tess                         deponun bu klasöründe çalış
python -m venv .venv
.venv\Scripts\activate          (Linux ve macOS: source .venv/bin/activate)
pip install -r requirements.txt
python -m pytest                veri indirmeden çalışır
python -m skysearcher.build     C++ çekirdeğini derler (Windows'ta önce: pip install ziglang)
python -m skysearcher.prepare   ışık eğrilerini indirir: 57.281 dosya, diskte 1,5 GB
```

İndirme, dosyaları NASA arşivinin açık Amazon kopyasından okur. Bulutta 13 dakika sürdü. Ham dosyalar
saklanmaz, her yıldızın yalnızca 10 dakikalık ortalamaları diske yazılır. Yalnızca sınavdaki yıldızları
indirmek için `--exam` ekle.

## Kullanım

```
python -m skysearcher.scan 150428135          TOI-700: d ve e gezegenlerini bulur
python -m skysearcher.scan --all --limit 0    listedeki bütün yıldızlar
python -m skysearcher.vet                     bulunanları inceler, sonuç results/vetted.csv
python -m skysearcher.recheck --tic 259902632 bir sinyali aramada kullanılmayan ölçümlerde sınar
python -m skysearcher.figures                 şekilleri çizer
```

## Kepler sürümünden farkı

TESS'in verisi Kepler'inkinden üç yönden zor: teleskop küçük olduğu için gürültü fazla, çoğu yıldız yıllar arayla
birer ay izleniyor ve bir piksel gökyüzünde 21 açı saniyesi, yani komşu yıldızların ışığı karışıyor.

| Konu | Kepler | TESS |
|---|---|---|
| Yıldızlar | 4.200 K altındaki 5.496 yıldız | 2 dakikalık ölçümü olan 84.192 soğuk cüceden, küçük bir gezegenin görülebileceği 5.650 yıldız |
| Ölçüm aralığı | 30 dakika | 2 dakikalık ölçümlerin 10 dakikalık ortalaması |
| Temizleme | Biweight parabol, hızlı dönen yıldızda önce dönme dalgaları çıkarılır | Aynı. TESS'te çok daha sık gerekiyor |
| Boşluklar | Az | Yıllarca sürebiliyor. C++ araması boş bölgeleri atlıyor |
| Puan | Tepenin zeminden yüksekliği | Sinyal/gürültü ve yükseklik birlikte. Süresi beklenenden uzak çukur puan kaybediyor |
| İnceleme | Katalog ve piksel | Bunlara ek olarak, birçok yıldızda aynı anda görülen teleskop kaynaklı çukurlar ayıklanıyor |

- **Yıldız seçimi.** NASA'nın her yıldız için ölçtüğü gürültü kullanıldı. 1,6 Dünya yarıçapında bir gezegen,
  yaşanabilir bölgenin iç kenarında en az 3 transit ve 7'nin üstünde sinyal/gürültü veremeyecekse yıldız
  taranmıyor. O yıldızlarda bulunacak bir şey yok.
- **Puan.** Az gözlenen yıldızda sinyal kendi periyodunun katlarında da yüksek görünüyor ve zemini yükseltiyordu.
  Zemin artık sinyal silindikten sonra ölçülüyor.
- **Hızlı dönen yıldızlar.** Soğuk cücelerin bir bölümü bir iki günde bir döner ve lekeleri parlaklığı dalgalandırır.
  Bu dalga çıkarılmadan önce 5.680 yıldızın %7,2'sinde gürültü NASA'nın değerinin 1,2 katını aşıyordu, şimdi %0,2'sinde aşıyor.

## Sınav

Eşik, `dev` ve `tune` yıldızlarında gezegensiz eğrilerin yalnızca %1'inin geçebildiği puana göre 10,8 seçildi.

| Grup | `dev` | `tune` | `test` | `final` | Ne işe yarar |
|---|---|---|---|---|---|
| `quiet` | 200 | 200 | 400 | 800 | Bilinen adayı olmayan yıldızlar. Yanlış alarm burada ölçülür, yapay gezegenler buraya eklenir. |
| `planet` | 7 | 0 | 13 | 0 | Yaşanabilir bölge yakınında bilinen gezegenler |
| `decoy` | 68 | 0 | 135 | 0 | Gezegen gibi görünen sahte sinyaller |

### İlk sürümden bu sürüme

Ayarda hiç kullanılmamış 800 `final` yıldızında bir kez çalıştırıldı. İki sürüm aynı 2.400 yapay gezegeni ve 3.200
gezegensiz eğriyi gördü, her birinin eşiği kendi %1 yanlış alarmına göre alındı.

| | İlk sürüm | Bu sürüm |
|---|---|---|
| Bulunan yapay gezegen, hepsi | %22,8 (547) | %24,5 (588) |
| Sinyali gürültünün 7-10 katı olanlar | %65 | %70 |
| Gürültüsü belirgin azalan 59 hızlı dönen yıldızda | 9/177 | 44/177 |
| Gezegen sanılan yapay çift yıldız | sıyıran 33/800, kısa periyotlu 7/800 | sıyıran 31/800, kısa periyotlu 4/800 |
| Temizlik ve arama, yıldız başına | 282 ms | 168 ms |

- **Kazanç gerçek ama küçük.** Fark 1,0 ile 3,0 puan arasında (%95 güven aralığı). Fazladan bulunan 41 gezegenin 35'i
  hızlı dönen yıldızlarda.
- **Oranın düşük görünmesi bilerek.** 2.400 gezegenin 1.464'ünün sinyali 5'in altında, yani görünmeyecek kadar zayıf.
- **Kaybedilen bir gezegen var.** TOI-5716 b eski taramada eşiği kıl payı geçiyordu (11,20). Transiti beklenenden kısa olduğu için
  yeni puanı 10,33, yani eşiğin altında.
- **Tarama daha temiz.** Eşiği geçen sinyal 95'ten 68'e indi. Bilinen gezegen ve aday sayısı 18'den 17'ye, geri kalanlar 77'den
  51'e düştü.

![Sinyalin gücüne göre bulunan yapay gezegenler](results/sekiller/bulma_orani.png)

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
Bu sürüm de `dev` ve `test` bölümlerindeki bilinen gezegenlerden aynı sayıda buluyor (17), sahte sinyallerden 5 yerine 4'ünü
gezegen sanıyor. O yıldızlar daha önce görüldüğü için bu, bağımsız kanıt sayılmaz.

`test` ve `final` artık görüldü. Algoritma değişirse bağımsız sınav için yeni yıldız gerekir.

```
python -m skysearcher.evaluate skysearcher.native:light --split dev --binaries 1
python -m skysearcher.audit
```

Denetimde sınavdaki 21 bilinen gezegenin 21'i de temizlenmiş eğride kataloğun verdiği anda 3 sigmanın üstünde
görünüyor. Ölçülen derinlik kataloğun ortanca %95'i, gürültü NASA'nın değerinin ortanca %87'si. Temizleme, eklenen
transitlerin derinliğinin %94'ünü koruyor. 40 yıldızda Python ve C++ sürümleri aynı adayları verdi, C++ 7 kat hızlı.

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
4. **Yokla.** Transitler benzer derinlikte mi, yörüngenin geri kalanı sakin mi, yarıçap makul mü, çukurun biçimi
   sıyıran bir çift yıldıza mı benziyor?
5. **Çıkar, yeniden ara.** Bulunan sinyal silinir, altında kalan gezegenler aranır.

## Adaylar nasıl inceleniyor?

`vet.py` her adaya sırayla şunları sorar ve ilk takıldığı yeri yazar:

1. NASA'nın gezegen ve aday listelerinde var mı?
2. Transitler aynı yıldızın bilinen başka bir gezegenine mi ait?
3. Aynı anda başka yıldızlarda da çukur var mı? Varsa kaynak yıldız değil teleskoptur.
4. Işık, yıldızın kendisinden mi yoksa komşusundan mı azalıyor?
5. Tek ve çift numaralı transitler aynı derinlikte mi? Değilse çift yıldız olabilir.
6. Yörüngenin başka yerinde benzer bir çukur var mı?
7. Transitler veri boşluklarının kenarında mı? Kenarlarda temizleme hataya açıktır.
8. En güçlü transit çıkarılınca sinyal kalıyor mu?
9. Yıldızın kendi ölçümleri karıştırılınca aynı puan çıkıyor mu? Önce 100, bunu geçenler için 1.000 karıştırma yapılır.

## Bilinen sınırlar

- **Listede olmayan zayıf sinyaller keşif değildir.** 5.650 yıldız tarandığında binde birlik bir şans olayı bile
  yaklaşık 6 kez beklenir.
- Transit yalnızca yarıçapı ve periyodu verir. Kütle, atmosfer ve yaşam hakkında bir şey söylemez.
- Yıldızların yarıçapı ve sıcaklığı TESS kataloğundan. Buradaki hata gezegenin yarıçapına aynen geçer.
- Yıldızın kenarına çok yakın geçen gerçek bir gezegen sıyıran çift yıldız sanılıp elenebilir.
- En az üç transit gerekir. Yalnızca iki transiti ölçülmüş bir gezegen, sinyali ne kadar güçlü olursa olsun listelenmez.
- Az gözlenen yıldızda periyodun katları birbirinden ayırt edilemeyebilir.
- Yalnızca 2 dakikalık ölçümü olan yıldızlar tarandı. Tam kare görüntülerdeki milyonlarca yıldız kapsam dışı.

## Dosyalar

| Dosya | İçerik |
|---|---|
| `catalog.py` | Yıldız seçimi, NASA arşivlerinden indirme |
| `prepare.py` | Işık eğrilerini indirme ve 10 dakikaya indirgeme |
| `lightcurve.py` | FITS okuma, yıldızın kendi değişimini ayıklama |
| `light.py`, `cpp/` | Arama algoritması: okunması kolay Python sürümü ve hızlı C++ sürümü |
| `scan.py`, `vet.py`, `recheck.py` | Tarama, adayların incelenmesi, bağımsız ölçümle sınama |
| `cases.py`, `evaluate.py`, `audit.py` | Yapay gezegenler, sınav, setin denetimi |
| `build.py`, `native.py`, `speed.py` | C++ çekirdeğini derleme, çağırma, Python ile karşılaştırma |
| `detectors.py`, `report.py`, `figures.py` | Referans yöntemler, karşılaştırma, şekiller |
| `results/` | Tarama, inceleme ve sınav sonuçları |

## Kaynaklar

- Işık eğrileri: TESS, NASA. MAST arşivi ve açık Amazon kopyası. QLP eğrileri MIT.
- Bilinen gezegenler ve adaylar: NASA Exoplanet Archive.
- Birinci sektörde teleskobun titrediği günler: [arXiv:1812.05881](https://arxiv.org/abs/1812.05881).
- İnceleme sınavlarının dayandığı yöntem: LEO-Vetter, [arXiv:2509.10619](https://arxiv.org/abs/2509.10619).
- Hızlı dönen yıldızlarda dalga ayıklama: [arXiv:2402.06835](https://arxiv.org/abs/2402.06835) ve
  [arXiv:2609.15493](https://arxiv.org/abs/2609.15493).
- TESS'in soğuk cüce adaylarının topluca yeniden incelenmesi: [arXiv:2607.23781](https://arxiv.org/abs/2607.23781).

## Lisans

Kod [MIT lisansı](../LICENSE) ile paylaşılıyor.
