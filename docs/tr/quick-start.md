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
