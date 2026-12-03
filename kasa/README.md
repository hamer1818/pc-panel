# PC Panel kasası

Waveshare **ESP32-S3-Touch-LCD-4.3** için iki parçalı, **vidasız** 3D baskı kasa: kartın geçmeli kancalarla
oturduğu **gövde** ve masada dikeyden 20° geriye yatık duran **stand**. Ölçüler Waveshare'in resmî 3D modelinden alındı; tasarım o modelle
çakışma denetiminden geçti (çakışma 0,00 mm³).

| Önden | Yandan (20° eğim) | Arkadan |
|---|---|---|
| ![önden](onizleme/on.jpg) | ![yandan](onizleme/yan.jpg) | ![arkadan](onizleme/arka.jpg) |

| Gövde, arka yüz | Gövde, iç | Geçmeli kanca |
|---|---|---|
| ![gövde arka](onizleme/govde_arka.jpg) | ![gövde iç](onizleme/govde_on.jpg) | ![kanca](onizleme/kanca.jpg) |

## Parçalar ve malzeme

| Parça | Dosya | Ölçü | Baskı yönü |
|---|---|---|---|
| Deneme çerçevesi (isteğe bağlı) | `cikti/deneme_cercevesi.stl` | 111,5 × 73,7 × 24,4 mm | Tabansız gövde: kart, kancalar, USB fişleri ve düğme delikleri denenir (≈ 1 sa) |
| Gövde | `cikti/govde.stl` | 111,5 × 73,7 × 24,4 mm | Arka yüz tablada (açık tarafı yukarı) |
| Stand | `cikti/stand.stl` | 51 × 57,1 × 95,5 mm | Yan yüzü tablada (üçgen profil görünür) |

STL'ler baskı yönünde dışa aktarılır (döndürmeye gerek yok); STEP dosyaları kullanım konumundadır. Baskıyı
başkası yapacaksa ona `BASKI_AYARLARI.txt` notunu gönder.

- **Vida gerekmez.** Üst ve alt duvarda ikişer esnek dil var; dilin ucundaki kanca camın kenarına ≈1 mm biner,
  kartın arkasındaki dört M3 ayak gövdenin iç ayaklarına dayanır. İsteğe bağlı 4 × M3 × 12 vida delikleri duruyor.
  Dilin esneme payı ≈ %0,9 (PLA ve PETG için güvenli); PETG daha bağışlayıcı.
- **Destek (support) gerekmez.** Duvardaki USB ve yarık açıklıkları kısa köprülerle basılır.
- **Ayar önerisi:** 0,2 mm katman, 4 çevre (duvarlar dolu çıkar), %20 doluluk. PLA yeter (kart 45 °C'nin altında
  kalır); güneş alan yerde ya da PC'nin sıcak hava çıkışının yanında PETG kullan.
- Stand ağır görünür ama %15–20 dolulukla hafif çıkar; tabanın altına keçe/kauçuk ayak yapıştırırsan kaymaz.

## Montaj

1. Kartın kablosunu çıkar. Kartı ekranı öne bakacak şekilde gövdeye önden yerleştir: USB-C girişleri sağ duvardaki
   açıklıklara, üst kenardaki iki düğme üst duvardaki iğne deliklerine denk gelir.
2. Kartı iki elle, camın kenarlarından eşit bastır: kancalar dışa esner ve "klik" diye camın üstüne oturur.
   Çıkarmak için: üst ve alt dilleri tırnakla / ince düz tornavidayla hafifçe dışa esnet, kartı arkadaki
   yarıklardan bir çubukla öne it. (İstersen ek olarak 4 × M3 × 12 vidayı arkadan kartın ayaklarına tak.)
3. USB kablosunu sağdaki **USB-UART** girişine tak, gövdeyi standa oturt: alt kenar standın ön dudağının arkasına,
   arka yüz dayanağa yaslanır. Kablo standın sağından aşağı iner.
4. BOOT / RESET gerekirse üst duvardaki deliklerden bir iğne ya da ataçla basılır.

## Soğutma

Fan yok (kartın ısısı 1–2 W). Kartın en derin parçası ile arka yüz arasında 3 mm hava katmanı var; hava alt
duvardaki yarıklardan girip üst duvardaki yarıklardan çıkar (baca etkisi), arka yüzdeki yarıklar ESP32 modülünün
arkasını da kapsar. Standın arka dayanağı pencereli, yani arka yarıkları kapatmaz.

## Değiştirmek

Tasarım tek dosya: [`kasa.py`](kasa.py) ([build123d](https://github.com/gumyr/build123d)). Baştaki değerler
ayarlanabilir: `EGIM` (stand açısı), `TOL` (kart boşluğu; sıkı basan yazıcıda 0,4), `DUVAR`, `HAVA`, `YARIK`…

```bash
cd kasa
uv run python kasa.py                       # cikti/ altına STL + STEP üretir
uv run python kasa.py --denetle <stp yolu>  # Waveshare 3D modeliyle çakışma denetimi
```

Waveshare 3D modeli: [ESP32-S3-Touch-LCD-4in3_3D_Drawing.zip](https://files.waveshare.com/wiki/ESP32-S3-Touch-LCD-4.3/ESP32-S3-Touch-LCD-4in3_3D_Drawing.zip)
(depoya konmadı; Waveshare'in dosyası). `cikti/*.step` dosyaları başka CAD programlarında düzenlemek için.
