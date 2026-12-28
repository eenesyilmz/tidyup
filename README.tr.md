# tidyup

Dağınık bir klasörü dosya türüne göre alt klasörlerle düzenler. Yalnızca macOS.
[English](README.md)

![tidyup menü gösterimi](docs/demo.svg)

- Sen `y` demeden hiçbir dosya taşınmaz.
- Hiçbir şey silinmez, üzerine yazılmaz.
- Son taşıma geri alınabilir.
- Ek paket gerektirmez: tek bir Python dosyasıdır (3.9+).

## Kurulum

Homebrew ile:

```bash
brew install eenesyilmz/tidyup/tidyup
```

pipx ile:

```bash
pipx install git+https://github.com/eenesyilmz/tidyup.git
```

Ya da depoyu klonladıktan sonra: `pipx install .`

## Kullanım

```bash
tidyup ~/Downloads
```

Bir menü açılır (ok tuşları, Enter, `q`): şimdi taşı, otomatik yönetim, geri al,
kendi kuralların, kopya bulma, yönetilen klasörler ve dil
(English, Türkçe, Deutsch, Français, Español). Varsayılan dil İngilizcedir.

| Komut | Ne yapar |
| --- | --- |
| `tidyup <klasör> --move` | Onay alıp bir kez taşır |
| `tidyup <klasör> --back` | Son taşımayı geri alır, otomatik yönetimi kapatır |
| `tidyup <klasör> --stop` | Otomatik yönetimi kapatır |
| `tidyup <klasör> --dupes` | Aynı içerikli dosyaları listeler (hiçbir şey silmez) |
| `tidyup --list` | Otomatik yönetilen klasörleri listeler |
| `tidyup --add Kitaplar .epub .mobi` | Kendi kuralını ekler |
| `tidyup --remove Kitaplar` | Kuralını siler |
| `tidyup --rules` | Kurallarını gösterir |
| `tidyup --lang` | Dili değiştirir |
| `tidyup --version` | Sürümü gösterir |

Çıktı bir terminale gitmiyorsa `tidyup <klasör>` yalnızca önizleme yazar.

## Varsayılan kurallar

| Klasör | Dosyalar |
| --- | --- |
| Screenshots | ekran görüntüsü adı taşıyan resimler |
| Images | jpg jpeg png gif bmp tiff heic webp |
| Documents | pdf doc docx xls xlsx ppt pptx txt |
| Videos | mp4 mov mkv avi webm |
| Music | mp3 wav m4a flac aac |
| Archives | zip rar 7z tar gz |
| Installers | dmg pkg exe msi |

Senin kuralların bunlardan önceliklidir. Gizli dosyalar, kısayollar (symlink),
alt klasörler ve tanınmayan türler yerinde kalır.

## Otomatik yönetim

Menüden açınca listedeki dosyalar taşınır, ardından bir `launchd` görevi
kaydedilir; böylece terminal kapalıyken de yeni dosyalar yerine gider. Taşıma
olunca bildirim alırsın. Açarken yeni dosyaların ne zaman taşınacağını seçersin:
hemen, ya da tidyup dosyayı ilk gördükten 1 saat, 1 gün veya 1 hafta sonra.
Değiştirmek için otomatik yönetimi kapatıp tekrar aç. Ev klasörünü, disk kökünü ve git depolarını yönetmeyi
reddeder.

Hatalar `~/Library/Logs/tidyup.log` dosyasına yazılır. tidyup'ı güncelledikten
sonra otomatik yönetimi kapatıp tekrar aç: arka plan görevi bir kopya
çalıştırır.

## Kaldırma

`tidyup --list` çalıştır, her klasörü `tidyup <klasör> --stop` ile kapat, sonra
`pipx uninstall tidyup`. Ayarlar `~/.tidyup` içindedir.

Homebrew ile kurduysan `brew uninstall tidyup` ile kaldır.

## Geliştirme

```bash
python3 -m unittest discover -s tests
```

MIT Lisansı.
