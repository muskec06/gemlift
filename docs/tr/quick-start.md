# Hızlı başlangıç

Depoyu klonlamaktan T3 Gemstone O1 için kurulabilir pakete kadar, örnek model
YOLOX-nano-lite ile. [English](../en/quick-start.md)

> PC adımları denendi. Kart adımları henüz gerçek bir kartta denenmedi; bkz.
> [STATUS](../STATUS.md).

## Gerekenler

- git, [uv](https://docs.astral.sh/uv/) ve Docker kurulu bir Linux PC (x86-64), yaklaşık 5 GB boş disk.
- Son bölüm için [kart kurulumu](board-setup.md) yapılmış bir T3 Gemstone O1.

## 1. Kurulum

```bash
git clone https://github.com/muskec06/gemlift.git && cd gemlift && uv sync
```

## 2. Araçları ve modeli indir

```bash
uv run gemlift vendor fetch
```

```bash
uv run gemlift model fetch examples/yolox-nano-lite/gemlift.yaml
```

Her dosya, kayıtlı SHA256 değeriyle doğrulanır. Araçlar Texas Instruments'tan,
görüntüler COCO'dan gelir; ikisinin de kendi lisansı vardır.

## 3. Derlemeden önce kontrol et

```bash
uv run gemlift model support examples/yolox-nano-lite/gemlift.yaml
```

CPU'da kalması beklenen işlemleri listeler. Bu modelde, kutuları seçen son
bölümden 22 işlem sayar. Örneğin derleme ayarları o bölümün tamamını değiştirir,
yani sonuçta CPU'da hiçbir şey kalmaz.

## 4. Derle

```bash
uv run gemlift compile examples/yolox-nano-lite/gemlift.yaml
```

Yaklaşık 4 dakika sürer. İlk satır sonucun klasörünü gösterir:
`artifacts/yolox-nano-lite/<key>`. Aşağıda `<key>` yerine onu yaz.

PC'de emülasyonla doğruluk (yaklaşık 3 dakika):

```bash
uv run gemlift accuracy examples/yolox-nano-lite/gemlift.yaml artifacts/yolox-nano-lite/<key> --on emulation
```

## 5. Kartta çalıştır

`192.168.7.2`, kartın USB kablosu üzerindeki adresidir. Başka bir adres için `--host` kullan.

Kart her adımda giriş parolanı sormasın diye, bir kere:

```bash
ssh-copy-id gemstone@192.168.7.2
```

```bash
uv run gemlift run artifacts/yolox-nano-lite/<key> --image photo.jpg --sudo
```

`ran on:` satırında `accelerator` yazmalı. T3 belgelerine göre hızlandırıcıya
yalnızca root erişebilir; `--sudo` bu yüzden var. gemlift karttaki kullanıcının
parolasını sorar ve oradaki sudo'ya verir; parolayı hiçbir yere kaydetmez.

```bash
uv run gemlift measure artifacts/yolox-nano-lite/<key> --image photo.jpg --sudo
```

## 6. Paket yap

```bash
uv run gemlift package examples/yolox-nano-lite/gemlift.yaml artifacts/yolox-nano-lite/<key> --version 1.0.0 --maintainer "Your Name <you@example.com>"
```

`out/` içindeki .deb dosyasını karta kopyala. Kartta:

```bash
sudo apt install ./gemlift-yolox-nano-lite_1.0.0_all.deb
```

```bash
sudo gemlift-yolox-nano-lite photos --draw --out result
```

`result/detections.json` bulunan nesneleri listeler; yanında görüntülerin
kutular çizilmiş kopyaları durur. Paket modeli de içerir: başkasına vermeden
önce modelin lisansına bak.

### Video ve kamera

Aynı program bir video dosyasını ya da USB kamerayı da alır. İkisi için de kartta OpenCV gerekir:

```bash
sudo apt install python3-opencv
```

```bash
sudo gemlift-yolox-nano-lite street.mp4 --out result
```

```bash
sudo gemlift-yolox-nano-lite /dev/video2 --web 8080 --out result
```

`result/detections.jsonl` her kare için bir satır alır. `--web 8080` ile, izlemek için
PC'de `http://192.168.7.2:8080/` adresini aç; karta ağdan ulaşabilen herkes de
izleyebilir. Kamerayı Ctrl+C ya da `--seconds 60` bitirir. Program, yetişemediği
kamera karelerini atlar; dosyanın karelerini asla atlamaz. Bu kartta `/dev/video0`
ve `/dev/video1` kamera değildir; kameranı tak ve `ls /dev/video*` listesine hangi
adın eklendiğine bak.

#### Küçük nesneler, takip, sayım

`--tiles 2x1` her görüntüyü örtüşen iki yarıya böler ve modeli ikisinde de
çalıştırır: küçük nesneler daha iyi bulunur, model iki kat uzun sürer. Manifestteki
`detection.tiles: [2, 1]` bunu varsayılan yapar.

`--track` videodaki her nesneye değişmeyen bir numara verir. `--count`, bir çizgiyi
(iki nokta) geçen ya da bir bölgede (üç veya daha çok nokta) bulunan nesneleri
sayar. Noktalar görüntünün oranıdır, `0,0` sol üst köşedir:

```bash
sudo gemlift-yolox-nano-lite street.mp4 --only person --count door=0.5,0,0.5,1 --count yard=0,0.5,1,0.5,1,1,0,1 --out result
```

Nesnenin yeri, alt kenarının ortasıdır. Toplamlar `result/counts.json` içindedir:
çizgi için `left` ve `right` (ya da `up` ve `down`), bölge için `entered` ve sondaki
durum olan `now`. 30 kareden uzun süre görünmeyen nesne yeni numara alır ve yeniden
sayılır. Çok kare atlayan bir kamerada nesneler daha çabuk kaybolur.
Yanlış kutular da sayılır: `--min-score 0.5` ile yalnızca daha emin olunan kutular yeni nesne başlatır.

`--send 192.168.7.1:9000` her olayı ayrıca, olduğu anda, UDP üzerinden JSON olarak o
bilgisayardaki bir programa yollar. Yalnızca yerel ağdaki adresler kabul edilir. Bu
paketler onaylanmaz, biri kaybolabilir; hepsi `result/detections.jsonl` içindedir.
Python ile bir alıcı:

```python
import socket

receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
receiver.bind(("", 9000))
while True:
    print(receiver.recv(2000).decode())
```

Yazdığı satıra örnek: `{"model": "yolox-nano-lite", "time": 1766558400.5, "area": "door", "event": "right", "class": "person", "id": 3}`.

> Video dosyaları PC'de emülasyonla denendi. Kamera henüz hiç denenmedi.

#### Eklemler ve bölgeler

Diğer iki örneğin ([Kendi modelin](own-model.md), 4. bölüm) paketleri aynı şekilde
kullanılır. Duruş modelinde `detections.json` her kişinin eklemlerini de içerir;
çizimler ve sayfa bunları çizgilerle gösterir. Takip ve sayım yukarıdaki gibi çalışır.

Segmentasyon modeli, görüntünün ne kadarının hangi sınıfa ait olduğunu
`segments.json` dosyasına, videolarda `segments.jsonl` dosyasına yazar. `--draw`
görüntüyü sınıflara göre boyar, `--maps` her pikselin sınıf numarasını kaydeder:

```bash
sudo gemlift-deeplabv3plus-mobilenetv2 photos --draw --maps --out result
```

> PC'de emülasyonla denendi, kartta denenmedi.

Derinlik modeli `depth.json` yazar: üç satır ve üç sütuna bölünmüş görüntüde 0'dan 1'e
yakınlık; videolar `depth.jsonl` yazar. `--draw` renkli, `--maps` 0 (uzak) ile 255 (yakın)
arasında gri görüntü kaydeder:

```bash
sudo gemlift-midas-small photos --draw --maps --out result
```

#### Farklı görünen

`examples/mobilenet-v2-odd` paketi kartta öğrenir: sonra da kullanılacak kamera ve
ışıkla çekilmiş sağlam parça fotoğraflarından, en az 10, daha iyisi 40 tane.

```bash
sudo gemlift-mobilenet-v2-odd good-photos --learn --out known
```

```bash
sudo gemlift-mobilenet-v2-odd new-photos --good known/good.npz --out result
```

İlk komut, her sağlam fotoğrafın diğerleri arasında ne kadar farklı durduğunu da
gösterir; kötü fotoğrafları çıkarıp yeniden öğretin. İkincisi `good 0.71` ya da `odd 1.35`
yazar: 1.00'ın üstü sınırın dışıdır. İkincisi video ve kamera da alır, yukarıdaki gibi
`--web 8080` ile de; `odd.jsonl` yazar. Neyi bulup neyi bulamadığı:
[Farklı görüneni bul](own-model.md#farklı-görüneni-bul).

`--draw` en çok farklı olan yeri işaretler.

Aynı paket, her sınıftan birkaç fotoğraf görünce sınıfları da ayırır. Her sınıf için bir
klasör: en az 3, daha iyisi 10 fotoğraf.

```bash
sudo gemlift-mobilenet-v2-odd kinds --learn-classes --out known
```

```bash
sudo gemlift-mobilenet-v2-odd new-photos --classes known/classes.npz --out result
```

İkincisi sınıfı yazar; fotoğraf hiçbirine benzemiyorsa `unknown` (bilinmiyor) der. Bu ne
zaman yeter, ne zaman eğitmek gerekir:
[Birkaç fotoğraftan sınıf](own-model.md#birkaç-fotoğraftan-sınıf).

#### Art arda iki model

İkinci bir model, ilkinin bulduğu her nesne hakkında daha fazlasını söyleyebilir. İlki
gibi derlenmiş bir sınıflandırma modeli olmalıdır (`examples/mobilenet-v2` ya da kendi modeliniz):

```bash
uv run gemlift package examples/yolox-nano-lite/gemlift.yaml artifacts/yolox-nano-lite/<key> --then examples/mobilenet-v2/gemlift.yaml artifacts/mobilenet-v2/<key> --version 1.0.0 --maintainer "Your Name <you@example.com>"
```

```bash
sudo gemlift-yolox-nano-lite-mobilenet-v2 photos --draw --out result
```

Her nesne kesilip ikinci modele gösterilir: `car 0.90 (minivan 0.61)`; `detections.json`
içinde `then` alanı. 16 pikselden küçük nesneler sorulmaz. İkinci model, hiç
öğrenmediği şeylere de mutlaka bir ad verir: `mobilenet-v2` "insan" sınıfını bilmez.
`--only car` yalnız arabaları sorar.

Videoda her karedeki her nesne, ikinci modelin bir kez çalışması demektir. `--track` ya
da `--count` ile bir nesne 1., 2., 4., 8. ... görülüşünde sorulur ve o ana kadarki
toplamı en yüksek sınıf geçerli olur. Bunun kartta ne kadar hızlı olduğu ölçülmedi.

#### Kartla birlikte başlat

Paket, karta her güç geldiğinde programını kendisi başlatabilir. Sen söyleyene kadar
kapalıdır. Seçenekleri `/etc/default/gemlift-yolox-nano-lite` dosyasına yaz, örneğin:

```text
OPTIONS="/dev/video2 --web 8080"
```

```bash
sudo systemctl enable --now gemlift-yolox-nano-lite
```

```bash
journalctl -u gemlift-yolox-nano-lite -f
```

Sonuncusu programın yazdıklarını gösterir. Program hata verirse, örneğin kamera çıkarsa,
10 saniye sonra yeniden başlar. Sonuçlar `/var/lib/gemlift-yolox-nano-lite/result/`
içindedir; dosya her başlangıçta ve 100 MB'tan sonra baştan başlar, bir önceki dosya saklanır.
`sudo systemctl disable --now gemlift-yolox-nano-lite` bunu bitirir. Paketi kaldırmak da
bitirir; `sudo apt purge` sonuçları da siler.

## Bir şey ters giderse

| Mesaj | Ne yapmalı |
| --- | --- |
| `Cannot connect to the Docker daemon` | Docker'ı başlat; kullanıcının Docker kullanma izni olmalı |
| `missing or damaged; run 'gemlift model fetch' first` | 2. adımı yeniden yap |
| `this machine is not a known board` | `--host` başka bir bilgisayarı gösteriyor |
| `the model was made for SDK ...` | Kartta başka bir Edge AI sürümü var; o sürüm için derle |
| `IPC init failed` | Kartı kapat ve gücünü kes; Edge AI paketi kurulduktan sonra [gemscout](../field-notes.md) projesinde yeniden başlatma yetmedi |
| Kartta `TIDLExecutionProvider` yok | `pip install onnxruntime`, kartın kendi sürümünü gizler: `pip uninstall onnxruntime`, `sudo` ile de |
| `ran on: cpu` | Hızlandırıcı kullanılmadı; karttaki klonda `python3 -m gemlift.onboard.doctor` çalıştır |

Sonraki: [kendi modelin](own-model.md).
