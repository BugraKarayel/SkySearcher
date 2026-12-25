# SkySearcher TESS

[English](README.en.md) | **Türkçe**

Küçük ve soğuk yıldızların yaşanabilir bölgesinde Dünya boyutunda gezegen adayı arar. SkySearcher'ın [Kepler
için yazılan algoritmasının](../README.md), NASA'nın TESS teleskobunun ölçümlerine uyarlanmış sürümüdür.

Yöntem transit yöntemi: gezegen yıldızının önünden geçerken yıldızın ışığı çok az düşer. Düşüşün derinliği
gezegenin yarıçapını, tekrar süresi yörünge periyodunu verir. Gezegende yaşam olup olmadığını söylemez, bu
yüzden bulunan şeye "aday" denir.

## Sonuç

5.650 yıldız 4 çekirdekli bir bulut makinesinde yaklaşık 4,5 dakikada tarandı.

- Eşiği 69 sinyal geçti. Bunların 14'ü bilinen gezegen, 3'ü bilinen aday. İçlerinde yaşanabilir bölgedeki
  TOI-700 d ve e ile TOI-715 b de var. Arama bunların yerini önceden bilmiyordu.
- **TOI-2433.01.** NASA'nın aday listesinde periyodu boş. Arama periyodu 65,459 gün, yarıçapı 1,54 Dünya olarak buldu.
  2026'da yayımlanan bağımsız bir çalışma da 65,459 gün veriyor ([arXiv:2607.23781](https://arxiv.org/abs/2607.23781)).
- **Yeni bir gezegen kanıtlanmadı.** NASA listelerinde olmayan 44 sinyal var. Yalnızca gürültü olsaydı da yaklaşık 50 sinyal
  beklenirdi. İncelemeyi 13 zayıf sinyal geçti. 6'sının geçişleri aramada hiç kullanılmayan QLP ölçümlerine de düşüyor, hiçbiri orada
  güvenle görünmedi.
- **Eski ipuçları zayıfladı.** Önceki taramadaki yaşanabilir bölge ipucu TIC 441503832'nin 4 transitinden biri, birçok yıldızın aynı anda
  karardığı bir ana denk geliyormuş. TIC 219704346'nın yeni tam kare verisine düşen transiti yok. İkisi de artık ipucu sayılmıyor.

En dikkat çekici iki zayıf sinyal. İkisi de doğrulanmış değil, yalnızca yeniden gözlenmeye değer:

| Yıldız | Periyot | Yarıçap | Aldığı ışık | Transit | Zayıf yanı |
|---|---|---|---|---|---|
| TIC 286201103 (TOI-6008) | 7,22 gün | 0,94 Dünya | Dünya'nın 2,47 katı, fazla sıcak | 31 | Bağımsız yeni ölçüm yok |
| TIC 198207255 | 8,99 gün | 1,34 Dünya | Dünya'nın 1,64 katı, sıcak | 69 | Yeni ölçümde aynı yönde ama belirsiz: rastgele anlar da %7 olasılıkla aynı sonucu veriyor |

![Üst üste bindirilmiş transitler](results/sekiller/transitler.png)

![69 sinyalin inceleme sonucu](results/sekiller/inceleme.png)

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

Eşik, 1.000 `limit` yıldızının 10.000 karıştırılmış eğrisinde yalnızca %1'inin geçebildiği puana göre 10,6 seçildi.

| Grup | `dev` | `tune` | `test` | `final` | `limit` | `final2` | Ne işe yarar |
|---|---|---|---|---|---|---|---|
| `quiet` | 200 | 200 | 400 | 800 | 1.000 | 800 | Bilinen adayı olmayan yıldızlar. Yanlış alarm burada ölçülür, yapay gezegenler buraya eklenir. |
| `planet` | 7 | 0 | 13 | 0 | 0 | 0 | Yaşanabilir bölge yakınında bilinen gezegenler |
| `decoy` | 68 | 0 | 135 | 0 | 0 | 0 | Gezegen gibi görünen sahte sinyaller |

### Önceki sürümden bu sürüme

Ayar `dev` ve `tune` yıldızlarında yapıldı, sonra sürüm donduruldu ve hiç kullanılmamış 800 `final2` yıldızında bir kez
çalıştırıldı. Aynı yapay gezegenler dört kez arandı: eski ve yeni aramayla, eski veride (yalnızca 2 dakikalık) ve yeni veride (tam
kareyle birlikte). Her birinin eşiği `limit` yıldızlarında kendi %1 yanlış alarmına göre alındı. Sinyalin gücü hep 2 dakikalık veriden
hesaplandı.

| | Eski arama, eski veri | Yeni arama, eski veri | Eski arama, yeni veri | Bu sürüm |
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

![Sinyalin gücüne göre bulunan yapay gezegenler](results/sekiller/bulma_orani.png)

### İkinci sınav

Hızlı dönen yıldızların dalgalarını ayıklayan önceki sürüm, 800 `final` yıldızında ilk sürümle karşılaştırıldı: bulunan yapay gezegen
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

`test`, `final` ve `final2` artık görüldü. Algoritma değişirse bağımsız sınav için yeni yıldız gerekir.

```
python -m skysearcher.evaluate skysearcher.native:light --split dev --binaries 1
python -m skysearcher.audit
```

Denetimde sınavdaki 21 bilinen gezegenin 21'i de temizlenmiş eğride kataloğun verdiği anda 3 sigmanın üstünde
görünüyor. Ölçülen derinlik kataloğun ortanca %96'sı, gürültü NASA'nın değerinin ortanca %86'sı. Temizleme, eklenen
transitlerin derinliğinin %93'ünü koruyor. 40 yıldızda Python ve C++ sürümleri aynı adayları verdi, C++ yaklaşık 8 kat hızlı.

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
- Birinci sektörde teleskobun titrediği günler: [arXiv:1812.05881](https://arxiv.org/abs/1812.05881).
- İnceleme sınavlarının dayandığı yöntem: LEO-Vetter, [arXiv:2509.10619](https://arxiv.org/abs/2509.10619).
- Hızlı dönen yıldızlarda dalga ayıklama: [arXiv:2402.06835](https://arxiv.org/abs/2402.06835) ve
  [arXiv:2609.15493](https://arxiv.org/abs/2609.15493).
- TESS'in soğuk cüce adaylarının topluca yeniden incelenmesi: [arXiv:2607.23781](https://arxiv.org/abs/2607.23781).

## Lisans

Kod [MIT lisansı](../LICENSE) ile paylaşılıyor.
