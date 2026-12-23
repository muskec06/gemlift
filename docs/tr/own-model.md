# Kendi modelin

gemlift'te örneği olmayan bir ONNX modelini kullanmak için. Örnek olarak
YOLOX yazarlarının yayımladığı YOLOX-nano işleniyor:
`examples/yolox-nano/gemlift.yaml`. [English](../en/own-model.md)

> Derleme PC'de denendi. Buradaki hiçbir şey henüz gerçek bir kartta
> denenmedi; bkz. [STATUS](../STATUS.md).

## 1. Modeli tanımla

`examples/yolox-nano/gemlift.yaml` dosyasını kendi klasörüne kopyala ve değiştir:

| Alan | Anlamı |
| --- | --- |
| `source.url`, `sha256`, `license` | Modelin kaynağı. Yerel dosya da olur: `file:///home/me/model.onnx`. Özeti `sha256sum model.onnx` yazar |
| `input` | Model girişinin adı, boyutu ve türü; yığın (batch) boyutu 1 |
| `preprocessing` | Modelin eğitildiği ön işleme: değer = (piksel - mean) * scale. Yanlış değer hiçbir hata vermeden doğruluğu düşürür |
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

`compile` çıktısının son satırları emülasyonu düz CPU ile karşılaştırır. Bu
modelde en düşük korelasyon 0,80'dir ve bu iyi değildir; nedeni henüz
bilinmiyor. Böyle bir değer gördüğünde, gerçek sonuçlarına bakmadan modeli
kullanma.

Kutu ve etiket döndüren tespit modelleri için
`examples/yolox-nano-lite/gemlift.yaml` dosyasındaki gibi `detection` ve
`test_set` bölümlerini ekle, doğruluğu PC'de hem CPU'da hem emülasyonda ölç:

```bash
uv run gemlift accuracy examples/yolox-nano-lite/gemlift.yaml artifacts/yolox-nano-lite/<key> --on cpu
```

Karta geçmeden önce ikisini karşılaştır. Fark varsa önce derleyici
ayarlarındaki skor eşiğine bak: örnekte mAP@0.5 farkının tamamı oradan gelir.

## 5. Derleyici ayarları

Derleyicinin seçenekleri `compile.options` bölümüne,
[edgeai-tidl-tools](https://github.com/TexasInstruments/edgeai-tidl-tools/blob/11_00_06_00/examples/osrt_python/README.md)
belgesindeki adlarıyla yazılır. Tespit modellerinde son işleme genellikle burada
tanımlanmalıdır; yoksa derleyici hiç bitmeyebilir.

## Sınırlar

- Yalnızca ONNX, tek görüntü girişi, yığın boyutu 1.
- `accuracy` ve `package`, çıktısı "kutular, etiketler" olan tespit modellerini
  bilir. `run` ve `measure` her modelle çalışır; çıktılar .npy dosyası olarak gelir.
