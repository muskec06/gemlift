# Kendi modelin

gemlift'te örneği olmayan bir ONNX modelini kullanmak için. Örnek olarak
YOLOX yazarlarının yayımladığı YOLOX-nano işleniyor:
`examples/yolox-nano/gemlift.yaml`. [English](../en/own-model.md)

> Derleme PC'de denendi. Buradaki hiçbir şey henüz gerçek bir kartta
> denenmedi; bkz. [STATUS](../STATUS.md).

## Kendi sınıflarını öğret

Henüz modelin yok, yalnız fotoğrafların mı var? Her sınıf için bir klasöre koy; her
birinde en az 10, daha iyisi 100 tane, sonra da kullanılacak kamera ve ışıkla çekilmiş:

```text
photos/good/1.jpg
photos/scratch/2.jpg
```

[`training/classify.py`](../../training/classify.py) bu sınıfları MobileNet v2'ye öğretir. Tek dosyadır, gemlift
olmadan çalışır. [Kaggle](https://www.kaggle.com/code) ya da
[Colab](https://colab.research.google.com/) üzerinde, GPU'su ve interneti açık bir not
defterinde, fotoğraflarını yükledikten sonra:

```text
!pip install -q torch torchvision onnx onnxscript
!wget -q https://raw.githubusercontent.com/muskec06/gemlift/main/training/classify.py
!python classify.py /kaggle/input/my-photos --out trained
!zip -qr trained.zip trained
```

`trained.zip` dosyasını indirip aç. İçinde model, sınıf adları, kalibrasyon ve sınama
fotoğrafları vardır. Model, tümünün beşte biri olan sınama fotoğraflarından öğrenmemiştir:

```bash
uv run gemlift model init trained/model.onnx --like examples/mobilenet-v2/gemlift.yaml --license Apache-2.0 --labels trained/labels.txt --labels-license Apache-2.0 --images trained/calibration --test-images trained/test --name my-classes --folder my-classes
```

`--like`, fotoğrafların nasıl okunduğunu ve derleyici ayarlarını eğitimin başladığı
örnekten alır. `--license` senin modelinin lisansıdır: istediğini seç. 2. adımla, "Hızlandırıcı neyi
alabilir, bak" ile sürdür. GPU'suz bir PC'de denendi:
her biri sağlam ya da kusurlu dört tür devre kartı, öğrenmek için 512, sınamak için 128
fotoğraf. CPU'da %92,2, derlenmiş halde emülasyonda %90,6 doğru; 100 düğümün hepsi
hızlandırıcıya gidebilir. Betik Kaggle'da GPU ile de çalıştı, orada başka
fotoğraflarla.

`--no-flip`, ok gibi sağı solu önemli sınıflar içindir. Aynı videodan kesilen
fotoğraflar birbirine benzer: sınama o zaman gerçekte olduğundan iyi gösterir, bu yüzden
videoları bütün olarak ayır.

## Kendi nesnelerini öğret

Nesnelerin nerede olduğunu bulmak için fotoğraflara etiket gerekir: her nesnenin
çevresine bir kutu. YOLO biçiminde yazan bir programla etiketle: her `photo.jpg` için bir
`photo.txt`, üzerinde bir şey yoksa boş. En az 100 fotoğraf; nesneler sonra olacağı
büyüklükte ve sayıda olsun.

[`training/detect.py`](../../training/detect.py) bu nesneleri, yazarlarının ağırlıklarından başlayarak YOLOX-tiny'ye öğretir:

```text
!pip install -q torch torchvision onnx onnxscript opencv-python-headless loguru thop tqdm
!wget -q https://raw.githubusercontent.com/muskec06/gemlift/main/training/detect.py
!python detect.py /kaggle/input/my-photos --classes screw nut --out trained
!zip -qr trained.zip trained
```

`--classes`, etiket dosyalarındaki 0, 1, 2 ... sayılarının adlarıdır. Sonra PC'de:

```bash
uv run gemlift model init trained/model.onnx --like examples/yolox-tiny/gemlift.yaml --license Apache-2.0 --labels trained/labels.txt --images trained/calibration --test-images trained/test --name my-objects --folder my-objects
```

Kaggle'da GPU ile, [BCCD](https://github.com/Shenggan/BCCD_Dataset) kan hücresi fotoğraflarıyla (MIT) denendi: öğrenmek için
291, sınamak için 73 fotoğraf, üç sınıf, 7 dakika.

| 73 fotoğrafta mAP@0.5 | CPU | 8 bite derlenmiş, emülasyon |
| --- | --- | --- |
| `--network tiny` (varsayılan), 60 epoch | 0,929 | 0,923 |
| `--network nano`, 25 epoch, bilgisayarda | 0,938 | kanal başına ölçekle 0,784, katman başına ölçekle 0,058 |

Nano derlemeden önce aynı derecede iyi, ama derlenince çok daha fazla kaybediyor; nedeni:
[Cevapları kontrol et](#4-cevapları-kontrol-et). Betik, ağın iki parçasını aynı sayıları veren
başka bir biçimde yazar; böylece tiny'nin 273 düğümünün tümü hızlandırıcıya gidebilir.

## PyTorch'tan dışa aktar

```python
torch.onnx.export(
    model.eval(),
    (torch.zeros(1, 3, 224, 224),),
    "model.onnx",
    input_names=["images"],
    opset_version=18,
    external_data=False,
)
```

- `opset_version=18`: güncel sürümlerin varsayılanı 20'dir; TI araçları en çok
  19'u okur.
- `external_data=False`: yoksa ağırlıklar ikinci bir dosyaya yazılır, gemlift ise
  tek dosya alır.
- `dynamic_shapes` verme: hızlandırıcı sabit boyut ister.

PyTorch 2.14 ile denendi. Bu aktarıcının kullandığı, derleyicinin ise kabul
etmediği iki biçimi gemlift kendisi çevirir: yükseklik ve genişlik üzerinden
ortalama ile `Reshape` içindeki `allowzero`. Değerler aynı kalır. MobileNet v3
önceden, arada CPU olmak üzere 11 parçaya bölünüyordu, şimdi ikiye.

| torchvision modeli | Hızlandırıcıya giden düğüm | Not |
| --- | --- | --- |
| ResNet-18 | 49/49 | |
| LRASPP MobileNet v3 large (segmentasyon) | 146/146 | |
| MobileNet v3 small | 121/122 | 8 bitte işe yaramaz (100 cevaptan 0'ı aynı), `tensor_bits: 16` ile 95'i aynı |

İlk ikisinin ağırlıkları rastgeleydi; onlarda yalnızca düğüm sayısı anlamlıdır.

## 1. Modeli tanımla

```bash
uv run gemlift model init model.onnx --images photos --folder my-model
```

`my-model/gemlift.yaml` dosyasını yazar. Girdiyi ve SHA256 değerini dosyadan okur,
dosyada olmayanı sorar: modelin görevi, eğitimde kullanılan piksel değerleri ve
lisans. `https://` adresi de verebilirsin. `photos`, tipik görüntülerin
olduğu klasördür. Kontrol edip değiştirebileceğin alanlar:

| Alan | Anlamı |
| --- | --- |
| `source.url`, `sha256`, `license` | Modelin kaynağı. Yerel dosya da olur: `file:///home/me/model.onnx`. Özeti `sha256sum model.onnx` yazar |
| `input` | Model girişinin adı, boyutu ve türü; yığın (batch) boyutu 1 |
| `preprocessing` | Modelin eğitildiği ön işleme: değer = (piksel - mean) * scale. Yanlış değer hiçbir hata vermeden doğruluğu düşürür |
| `preprocessing.antialias` | Görüntülerin nasıl küçültüldüğü. OpenCV ile eğitilmiş modellerde (YOLOX, MMDetection'ın çoğu) `false`, torchvision ve Pillow ile `true` (varsayılan). Doğrusu, üç YOLOX modelimize 0,005 ile 0,012 arası mAP@0.5 kazandırdı |
| `target.sdk` | Karttaki Edge AI sürümü, güncel imaj için `11.0` |
| `calibration_set` | En az 10, tercihen 20 tipik görüntü içeren klasör; derleyici 8 bit aralıklarını bunlarla seçer |

```bash
uv run gemlift model check examples/yolox-nano/gemlift.yaml
```

```bash
uv run gemlift model fetch examples/yolox-nano/gemlift.yaml
```

## 2. Hızlandırıcı neyi alabilir, bak

```bash
uv run gemlift model support examples/yolox-nano/gemlift.yaml
```

Bu modelde iki şey şüpheli görünür: adımı 2 olan dilimlemeler (Slice) ve 3x3'ten
büyük çekirdekli havuzlamalar (MaxPool). Rapor bir beklentidir, garanti değildir.

## 3. Derle

```bash
uv run gemlift compile examples/yolox-nano/gemlift.yaml
```

Derleyici şüphelerin çoğunu doğrular: 367 düğümün 9'u CPU'da kalır (6 dilimleme,
3 havuzlama) ve hızlandırılan bölüm ikiye ayrılır. Veri gidip geldiği için her
ayrılma zaman kaybettirir. Ne yapılabilir:

- Modelin hızlandırıcılar için hazırlanmış bir türünü ara. YOLOX-nano-lite
  böyledir: 280 düğümünün tamamı hızlandırıcıda çalışır.
- Ya da katmanı yeniden yaz: adımı 1 olan 5x5 bir en büyük havuzlama, art arda
  iki 3x3 havuzlamayla birebir aynı değerleri verir; 9x9 için dört, 13x13 için
  altı tane gerekir. Yeniden eğitim gerekmez. YOLOX-nano-lite'ta yalnızca
  3x3 havuzlama vardır, on iki tane.

## 4. Cevapları kontrol et

Önce birkaç görüntüye kendin bak. `try`, nesneleri veya sınıfları adıyla yazar;
`--draw` kutuları çizilmiş kopyalar kaydeder:

```bash
uv run gemlift try examples/yolox-nano-lite/gemlift.yaml artifacts/yolox-nano-lite/<key> --image photo.jpg --draw
```

Bu PC'de emülasyonda çalışır. `--on cpu` derlemenin etkilemediği cevabı,
`--on board` kartın cevabını gösterir.

`compile` çıktısının son satırları emülasyonu düz CPU ile karşılaştırır. Bu
modelde en düşük korelasyon 0,80'dir ve `compile` uyarır. Durum göründüğünden
kötüdür: etiketli 100 görüntüde modelin mAP@0.5 değeri CPU'da 0,49, derlenmiş
hâliyle 0,008'dir. **Bu model varsayılan ayarlarla kullanılamaz**; neye bakman
gerektiğini gösteren bir örnektir.

Neden ağırlıklarda. Derleyici varsayılan olarak her katmana tek bir 8 bit ölçek
verir. İlk depthwise evrişimde (`Conv_44`) bir kanalın en büyük ağırlığı 0,03,
bir başkasınınki 11,4'tür; küçük kanallar yok olur. Denediklerimiz:

| `compile.options` ayarı | Sonuç |
| --- | --- |
| `accuracy_level: 0` | Düzelme yok |
| `advanced_options:quantization_scale_type: 4`, kanal başına bir ölçek | Daha iyi, mAP@0.5 0,15; yine de kullanılamaz |
| `tensor_bits: 16` | mAP@0.5 0,48; CPU'daki 0,49'a çok yakın |

Çoğu zaman başka bir model daha iyi çözümdür. YOLOX-tiny'de (`examples/yolox-tiny`)
derinlemesine (depthwise) katman yoktur: aynı 100 COCO görüntüsünde mAP@0.5 CPU'da 0,567,
8 bitte, emülasyonda 0,569. İşi nano'nun yaklaşık altı katıdır; karttaki hızı ölçülmedi.

16 bit bu modeli kurtarıyor ama derleme çok daha uzun sürüyor: 20 kalibrasyon
görüntüsüyle 18 dakikada bitmemişti, durdurduk; gemlift 30 dakikada keser.
`calibration_set` olarak 4 görüntülük bir klasör ve şu ayarlarla bitti:

```yaml
compile:
  options:
    tensor_bits: 16
    "advanced_options:calibration_iterations": 3
```

Bu sonuç her model için geçerli değildir. Bir sınıflandırma modeli olan
MobileNet v2'de iki ayar da işe yarar, derleme de iki dakikadan kısa sürer
(`examples/mobilenet-v2/gemlift.yaml`):

| Ayar | En düşük korelasyon | CPU ile aynı en iyi sınıf, 100 görüntü |
| --- | --- | --- |
| Katman başına bir ölçek | 0,76 | 48 |
| Kanal başına bir ölçek | 0,96 | 88 |
| `tensor_bits: 16`, katman başına bir ölçek | 0,996 | 92 |

16 bitin kartta ne kadar zaman aldığı ölçülmedi. Sınıflandırma modelinde aynı
kalan cevapları kendin say; etiket gerekmez:

```bash
uv run gemlift agreement artifacts/mobilenet-v2/<key> --images examples/datasets/coco-test.yaml
```

En az 100 görüntü kullan: on görüntüde en kötü ayar ikinciden iyi görünmüştü.

`tune` bu üçünü modelinde dener ve `gemlift.yaml` için gereken satırları yazar;
`compile` süresinin üç katını ayır. Etiketli `test_set`i olan tespit modelini mAP
ile değerlendirir:

```bash
uv run gemlift tune examples/mobilenet-v2/gemlift.yaml
```

İşe yaramazsa hızlandırıcılar için eğitilmiş bir tür kullan. Buradaki
karşılığı YOLOX-nano-lite: 83 emin kutunun 82'si korunur.

Kutu ve etiket döndüren tespit modelleri için
`examples/yolox-nano-lite/gemlift.yaml` dosyasındaki gibi `detection` ve
`test_set` bölümlerini ekle, doğruluğu PC'de hem CPU'da hem emülasyonda ölç:

```bash
uv run gemlift accuracy examples/yolox-nano-lite/gemlift.yaml artifacts/yolox-nano-lite/<key> --on cpu
```

Karta geçmeden önce ikisini karşılaştır. Fark varsa önce derleyici
ayarlarındaki skor eşiğine bak: örnekte mAP@0.5 farkının tamamı oradan gelir.

Sınıflandırma modelinde `accuracy`, doğru sınıfın ne sıklıkta ilk cevap (`top_1`)
veya ilk beş cevaptan biri (`top_5`) olduğunu sayar. `test_set` olarak kendi
fotoğraflarını ver: her sınıf için bir klasör; adı sınıfın adı, etiket dosyasındaki
sırası (0'dan başlar) veya WordNet numarası:

```text
photos/tench/1.jpg
photos/tench/2.jpg
photos/207/dog.jpg
```

gemlift böyle bir küme vermez: yaygın olanı, ImageNet, başkasına aktarılamaz.

Kendi tespit modelin için `test_set`, görüntüler ve YOLO biçiminde etiketler içeren
bir klasör olabilir: `photo.jpg` için `photo.txt`, her nesneye bir satır
`class x y width height`, görüntünün oranı olarak. İkisi yan yana, iki ayrı
klasörde ya da `images/` ve `labels/` altında durabilir. Metin dosyası olmayan
görüntü boş sayılır.

### İnsanların eklemleri ve her pikselin sınıfı

İki örnek daha, `compile`'dan `package`'a kadar aynı komutlarla çalışır:

| Örnek | Ne bulur | `accuracy` ne yazar |
| --- | --- | --- |
| `examples/yolox-pose-tiny-lite` | İnsanları ve her birinin 17 eklemini | `pose_map_50`, `pose_map_50_95`: mAP gibi, eklemlerin yakınlığına göre |
| `examples/deeplabv3plus-mobilenetv2` | Her pikselin sınıfını, 20 tür nesne | `miou`: etiketli bölgelerle örtüşme, sınıfların ortalaması; `pixel_accuracy` |

Duruş modeli, noktaları da olan bir tespit modelidir: `task: keypoint`; `detection`
içinde `format: boxes_points`, noktaların adları (`points`) ve aralarına çizilecek
çizgiler (`lines`). Modelin tek çıktısında kişi başına bir satır vardır: x1, y1, x2,
y2, skor, etiket, sonra nokta başına x, y, skor. Segmentasyon modelinde `task:
segmentation` ve `classes` listesini içeren `segmentation` bölümü vardır, listede ilk
sırada arka plan durur; tek çıktısı her pikselin sınıfı ya da sınıf başına bir skordur.

İkisi de PC'de, 100 görüntüyle:

| Örnek | CPU, derlenmemiş | Emülasyon |
| --- | --- | --- |
| Duruş, `pose_map_50` / `pose_map_50_95` | 0,774 / 0,428 | 0,781 / 0,410 |
| Segmentasyon, `miou` / `pixel_accuracy` | 0,493 / 0,861 | 0,473 / 0,863 |

Model listesi kendi, daha büyük kümesinde 0,578 ortalama IoU verir; başka 300 görüntüde
biz 0,523 bulduk. Görüntü az olunca nadir bir sınıf, sık görülen kadar ağırlık taşır.

`accuracy` bu ikisi için COCO etiketleri ister: `labels` içeren bir görüntü listesi
(`examples/datasets/coco-pose-test.yaml`). Kendi görüntülerinde modelin ne bulduğunu
`try --draw` gösterir.

### Yakın ve uzak

`examples/midas-small`, tek kameradan neyin yakın neyin uzak olduğunu gösterir; metre
vermez: sayılar yalnız aynı görüntü içinde karşılaştırılabilir. `try --draw` görüntüyü renkli
kaydeder, parlak olan yakındır. Kendi modeliniz için `task: depth` ve büyük sayı daha yakın
demekse (1 / uzaklık) `depth.larger: near`, değilse `far` yazın.

`accuracy`, her `photo.png` yanında ölçülmüş uzaklıkları içeren bir `photo_depth.npy`
bulunan bir klasör alır; isterseniz geçerli yerlerde 1 olan bir `photo_depth_mask.npy`
de olabilir. [DIODE](https://diode-dataset.org/) (MIT) böyle gelir; 40'ar fotoğraf, PC'de:

| `delta_1` / `abs_rel` | CPU, derlenmemiş | Emülasyon |
| --- | --- | --- |
| İç mekân | 0,857 / 0,112 | 0,853 / 0,115 |
| Dış mekân | 0,593 / 0,353 | 0,585 / 0,364 |

`delta_1`, hatası %25'ten az olan piksellerin payı; `abs_rel`, uzaklığa göre ortalama
hatadır. İkisi de her fotoğrafa ölçek ve kayma uydurulduktan sonra hesaplanır.

Modelin lisansı MIT'dir. Yazarları onu yaklaşık on veri kümesiyle eğitti; saydıklarından
en az biri (DIML) ticari kullanımı yasaklar. gemlift modeli dağıtmaz, ama paketiniz
onu içerir: bununla bir şey satmadan önce kontrol edin.

### Farklı görüneni bul

`examples/mobilenet-v2-odd` etiket ve eğitim istemez: yalnız sağlam parçaları
fotoğraflarsınız, yeni fotoğraflardan hangisinin farklı olduğunu söyler. MobileNet v2'nin
içindeki özellik haritalarını karşılaştırır; `compile.outputs` bunları modelin kendi
cevabının yerine dışarı verir. Diğer modellerden yalnız kullanımı farklıdır: `accuracy`,
`test_set` olarak içinde `good` klasörü (en az 20 fotoğraf) ve `scratch` gibi başka
klasörler olan bir klasör alır. Her ikinci sağlam fotoğraftan öğrenir, kalanlarla sınar.

| [VisA](https://github.com/amazon-science/spot-diff) fotoğrafları, PC'de, ortalamalar | `auroc` | `odd_found` | `false_alarms` |
| --- | --- | --- | --- |
| 8 ürün, fotoğrafta bir tane: CPU | 0,940 | 0,82 | 0,10 |
| Aynısı, emülasyon | 0,943 | 0,85 | 0,12 |
| 4 ürün, fotoğrafta birkaç dağınık parça: CPU | 0,784 | 0,40 | 0,08 |
| Aynısı, emülasyon | 0,771 | 0,34 | 0,09 |

Her kusurlu fotoğraf her sağlamdan daha farklı görünüyorsa `auroc` 1, tahminde 0,5'tir.
Yani tek parça aynı yerde ve aynı ışıkta duruyorsa işe yarar; dağınık parçalardaki
küçük kusurları kaçırır: devre kartı ve kaju evet, kapsül ve makarna hayır. Hiçbir
şeyi kaçırmaması gereken bir kontrolün yerini tutmaz. Ürün başına: öğrenmek için 50
sağlam, sınamak için 50 sağlam ve 60 kusurlu fotoğraf.

`anomaly.false_alarms: 0.1` sınırı, sağlam fotoğrafların onda biri dışarıda kalacak
yere koyar; daha küçük pay daha az kusur bulur. Paketin kullanımı:
[hızlı başlangıç](quick-start.md), bölüm 6.

En çok farklı olan yeri de işaretler: fotoğraf genişliğinin yaklaşık beşte biri kadar bir
kare. CPU'da, 12 ürünün her birinden 50 kusurlu fotoğrafla, bu kare kusura tek parçalı
fotoğrafların %78'inde, dağınık parçalıların %54'ünde değdi; rastgele konan bir kare
%13'ünde ve %7'sinde değer.

### Birkaç fotoğraftan sınıf

Aynı örneğin paketi, eğitim olmadan sınıf da öğrenir: fotoğrafın tümünü her sınıfın
ortasıyla karşılaştırır. CPU'da, VisA fotoğraflarıyla ölçüldü:

| Öğrenmek için sınıf başına fotoğraf | 9 farklı ürün | 4 devre kartı, her biri sağlam ya da kusurlu: 8 sınıf |
| --- | --- | --- |
| 3 | %100 doğru | %75 doğru |
| 10 | %100 | %85 |
| 20 | %100 | %87 |

Öğrenmediği ürünlerin bütün fotoğraflarına `unknown` dedi, bildiklerinin ise %1'inden
azına. Yani bütünüyle farklı görünen şeylere birkaç fotoğraf yeter. Küçük bir ayrıntı
belirliyorsa eğit ([Kendi sınıflarını öğret](#kendi-sınıflarını-öğret)): sınıf başına
48 ile 80 fotoğrafla aynı 8 sınıfın %92'sini doğru bildi.

### Hepsi tek sayfada

`page`, derlenmiş model hakkında bilinenleri tek bir HTML dosyasına koyar: CPU'da
kalan katmanlar, `accuracy` ve `measure` komutlarının en yeni sonuçları, son `try`
görüntüleri ve ayarlar. Her sayının nerede ölçüldüğünü yazar; kart kullanılmadıysa
bunu da söyler. Dosyada görüntülerinin küçük kopyaları bulunur.

```bash
uv run gemlift page artifacts/yolox-nano-lite/<key>
```

## 5. Derleyici ayarları

Derleyicinin seçenekleri `compile.options` bölümüne,
[edgeai-tidl-tools](https://github.com/TexasInstruments/edgeai-tidl-tools/blob/11_00_06_00/examples/osrt_python/README.md)
belgesindeki adlarıyla yazılır. Tespit modellerinde son işleme genellikle burada
tanımlanmalıdır; yoksa derleyici hiç bitmeyebilir.

O tanımın kendi sınırları vardır ve bize fark ettirmeden doğruluk kaybettirdi. TI'ın
YOLOX-nano-lite dosyası skoru 0,3'ün altındaki her kutuyu atar ve 200 adaya bakar;
düz model ise 0,01'den başlayan kutular verir. Manifestteki `detection.accelerator`,
indirilen dosyaya dokunmadan ikisini de ayarlar:

```yaml
detection:
  accelerator:
    min_score: 0.01
    candidates: 1000
```

| YOLOX-nano-lite, 100 görüntü, PC'de | mAP@0.5 | mAP@0.5:0.95 |
| --- | --- | --- |
| CPU, derlenmemiş | 0,473 | 0,304 |
| Emülasyon, TI dosyasının sınırlarıyla | 0,369 | 0,224 |
| Emülasyon, yukarıdaki sınırlarla | 0,493 | 0,283 |

`antialias: false` da eklenince (1. bölüm) CPU 0,485, emülasyon 0,491 verir.
Daha çok kutuyu sıralamak kartta zaman alabilir; bu ölçülmedi.

Emülasyon kart hakkında doğruyu söyler mi? Aynı kartı kullanan
[gemscout](../field-notes.md) projesinde mAP@0.5 hem kartta hem emülasyonda 0,5887 çıktı.

### Bir bölümü CPU'da bırak

Bazen hızlandırıcı, modelin son bölümünde yanlış sonuç verir. Duruş örneğinin tamamı
hızlandırıcıya sığar, ama o zaman eklemler kişi boyunun büyük kısmı kadar kayar.
`cpu_from` böyle bir bölümün ilk düğümlerini adlandırır; onlar ve sonuçlarını kullanan
her şey CPU'da kalır. `compile` bunların sayısını yazar:

```yaml
compile:
  cpu_from: ["177", "201", "224"]
```

Bu bölümün kartın CPU'sunda ne kadar sürdüğü ölçülmedi.

## Sınırlar

- Yalnızca ONNX, tek görüntü girişi, yığın boyutu 1.
- `try`, `accuracy` ve `package`, çıktısı "kutular, etiketler" (`format:
  boxes_labels`) veya YOLOX yazarlarının ham çıktısı (`format: yolox`, örnek:
  `examples/yolox-nano/gemlift.yaml`) olan tespit modellerini ve sınıflandırma modellerini tanır (`classification` bölümü, örnek:
  `examples/mobilenet-v2/gemlift.yaml`; `model init --labels names.txt` doldurur).
- Bir de duruş modelleri (`format: boxes_points`) ve segmentasyon modelleri
  (`segmentation` bölümü); ikisi de tek çıktılı, bkz. 4. bölüm.
- `run` ve `measure` her modelle çalışır; çıktılar .npy dosyası olarak gelir.

## Derlediğimiz modeller

Hepsi ONNX model zoo'dan; PC'de, gemlift'in varsayılan ayarlarıyla ve üç rastgele
girdiyle derlendi. Sayılar modellerin derlendiğini gösterir, doğruluklarını değil;
hiçbiri kartta çalıştırılmadı.

| Model | Hızlandırıcıya giden düğüm | En düşük korelasyon |
| --- | --- | --- |
| SqueezeNet 1.1 | 65/65 | 0,999 |
| ResNet-18 | 49/49 | 0,991 |
| ShuffleNet v2 | 174/174 | 0,990 |
| EfficientNet-Lite4 | 180/180 | 0,988 |
| Tiny YOLO v2 | 32/33 | 0,995 |
| UltraFace RFB-320 | 159/160 | 0,998 |
| Süper çözünürlük (sub-pixel CNN) | 10/10 | 0,998 |
| MNIST | 7/8 | 0,998 |

Zoo'daki SSD-MobileNet v1 derlenmiyor: içinde `Loop` var ve derleyici modelin
tamamını reddediyor. `model support` bu düğümleri gösterir. Tespit modelini son
işleme adımları olmadan dışa aktar.

`compile`, araçların mesajlarını hangi dosyaya yazdığını gösterir. Takılmış gibi
görünürse o dosyaya bak; gemlift 30 dakika sonra durdurur.
