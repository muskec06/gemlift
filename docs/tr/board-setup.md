# Test çalıştırmaları için kart kurulumu

T3 Gemstone O1'de bir kerelik kurulum, sonra her test için tek komut. Her şeyi
kartta (SSH veya seri konsol), root olarak değil normal `gemstone`
kullanıcısıyla yaz. Edge AI adımları
[T3 belgelerini](https://docs.t3gemstone.org/en/boards/o1/ai/installation) izler.
[English](../board-setup.md)

## Bir kere

1. Paketler (kartın internete erişmesi gerekir):

   ```bash
   sudo apt update && sudo apt install -y t3-gem-o1-edgeai git
   ```

2. Hızlandırıcı katmanı (overlay). Paket bunu normalde kendisi açar. Yazılan satırda
   `k3-am67a-t3-gem-o1-edgeai-apps.dtbo` geçmeli:

   ```bash
   grep '^overlays=' /boot/uEnv.txt
   ```

   Geçmiyorsa `sudo nano /boot/uEnv.txt` ile bu adı, bir boşluk bırakarak
   `overlays=` satırının sonuna ekle. İki durumda da yeniden başlat: `sudo reboot`.

3. Kartın yalnızca bu depoya yazabilmesi için bir anahtar. Sorularda Enter'a bas:

   ```bash
   ssh-keygen -t ed25519 -C gemlift-board
   cat ~/.ssh/id_ed25519.pub
   ```

   GitHub'da: depo → Settings → Deploy keys → Add deploy key. Yazılan satırı
   yapıştır, **Allow write access** kutusunu işaretle, kaydet. Diğer dosyayı
   (`.pub` uzantısı olmayan `id_ed25519`) kimseyle paylaşma.

4. Depoyu klonla ve git'e kim olduğunu söyle (kendi adın ve e-postan):

   ```bash
   git clone git@github.com:muskec06/gemlift.git
   cd gemlift
   git config user.name "Your Name"
   git config user.email "you@example.com"
   ```

## Karta derlenmiş bir model koy

İlk çalıştırma için gerekmez: test, kartın paketleriyle gelen derlenmiş bir
modeli de çalıştırır. gemlift ile derlenmiş bir modeli denemek için gerekir. PC'de, oradaki `gemlift` klasöründe, Docker açıkken (`compile` yaklaşık
4 dakika sürer):

```bash
bash scripts/setup.sh
```

```bash
uv run gemlift vendor fetch && uv run gemlift model fetch examples/yolox-nano-lite/gemlift.yaml
```

```bash
uv run gemlift compile examples/yolox-nano-lite/gemlift.yaml
```

Yazılan ilk satır klasörün adını verir. Klasörü karta gönder (USB kablosu
üzerinden adres 192.168.7.2, yoksa kartın kendi adresi):

```bash
uv run gemlift deploy artifacts/yolox-nano-lite/<key> --host 192.168.7.2
```

## Her test çalıştırması

`gemlift` klasöründe:

```bash
git pull && bash scripts/board-test.sh --push --sudo
```

`--sudo`, karttaki modelleri ikinci kez root olarak çalıştırır ve parolanı
sorar; testin kendisi normal kullanıcında kalır.

Son satır `board-test: OK` veya `board-test: FAIL` olur. İkisi de işe yarar:
üstünde `push: OK` varsa sonuç depodadır ve işin bitmiştir.

| Mesaj | Anlamı |
| --- | --- |
| `push: FAIL` | Sonuç kartta kayıtlı. Yazılan nedeni gider, sonra gösterilen komutu çalıştır |
| `commit failed; is git user.name ...` | 4. adım atlanmış |
| `board not recognised` | Komuta `--board t3-gem-o1` ekle |
| `no remote core uses it` | 2. adım: overlay eksik ya da kart yeniden başlatılmamış |
| Kendi kullanıcınla `model ... did not run` | Beklenebilir: T3 belgelerine göre hızlandırıcıya yalnızca root erişir |
| root ile `model ... did not run` | Gerçek hata; nedeni aynı satırın devamında |
| `model yolox-nano-lite-from-image/vendor ...` | Kartın paketleriyle gelen model. O çalışıp seninki çalışmıyorsa sorun derlemede; ikisi de çalışmıyorsa kurulumda |
| Günlükte `IPC init failed` | Kartı kapat, gücünü kes, yeniden aç; yalnızca yeniden başlatmak yetmeyebilir |
| `none deployed` | Kartta henüz senin modelin yok, yukarıdaki bölüme bak |
| `this user cannot reach the accelerator` | Normal kullanıcıda beklenir; yalnızca uyarı |

Kaydedilenler: sistem ve paket sürümleri, hızlandırıcının durumu, karttaki
kullanıcı adın, çalıştırılan modeller, çalışmayan modelin günlüğü ve saat. Ağ bilgisi ve dosya kaydedilmez.
