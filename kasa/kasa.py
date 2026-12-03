"""PC Panel kasası — Waveshare ESP32-S3-Touch-LCD-4.3 için parametrik 3D baskı kasası (build123d).

Parçalar (cikti/ klasörüne STL + STEP):
  govde  — arkası kapalı tepsi: kart önden bastırılıp yerine "klik" diye oturur (vidasız). Üst ve alt duvarda ikişer
           esnek dil var; dillerin ucundaki kanca camın kenarına ≈1 mm biner, arkada kartın kendi M3 ayakları gövdenin
           ayaklarına dayanır. İsteğe bağlı 4 × M3 vida delikleri duruyor. Ön çerçeve yok (cam kenardan kenara
           görünür, duvar camdan 0,4 mm yüksek). Sağ duvarda iki USB-C açıklığı,
           üst duvarda BOOT/RESET iğne delikleri, arkada ve alt/üst duvarlarda havalandırma yarıkları.
  stand  — masaüstü beşiği: gövde içine oturur, dikeyden EGIM derece geriye yatık. Arka dayanağı pencereli
           (arka yarıklar kapanmasın), sağ taraf açık (USB kablosu).

Koordinatlar Waveshare'in 3D modeliyle aynıdır (mm): x sağa, y yukarı (yatay kullanımda), z öne (cam z = +4,8).
Ölçüler modelden çıkarıldı (ESP32-S3-Touch-LCD-4in3_3D_Drawing.zip → esp32-s3-touch-lcd-4_3.stp).

Çalıştırma (kasa/ klasöründe):  uv run python kasa.py            # STL/STEP üret
                                 uv run python kasa.py --denetle  # + kart modeliyle çakışma denetimi (STEP gerekir)
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

from build123d import (Axis, Box, Cylinder, Location, Part, Plane, Polygon, Pos, Rot, export_step, export_stl, extrude,
                       fillet)

# ------------------------------------------------------------------------------------------------
# Ayarlanabilir değerler
# ------------------------------------------------------------------------------------------------
EGIM = 20.0          # stand: dikeyden geriye yatma açısı (°). 15–25 masada oturarak bakmak için uygun.
TOL = 0.3            # kart ile duvar arası boşluk (her yandan). Yazıcın sıkı basıyorsa 0,4 yap.
DUVAR = 2.4          # yan duvar kalınlığı (0,4 mm nozulda 6 çevre)
TABAN = 2.4          # arka yüz kalınlığı
HAVA = 3.0           # kartın en derin parçası ile arka yüz arası hava boşluğu
CAM_USTU = 0.4       # duvarın camdan ne kadar önde biteceği (camı yan darbelere karşı korur)
DIS_KOSE = 4.0       # dış köşe yuvarlatma
YARIK = 3.0          # arka yüz yarık genişliği
VIDA_DELIK = 3.4     # M3 geçiş deliği
VIDA_BAS = 6.6       # M3 başı için havşa çapı (ISO 7380 / DIN 912)
VIDA_BAS_DERIN = 2.0
# Geçmeli kancalar (vidasız montaj): üst ve alt duvarda, x konumlarında birer esnek dil
KANCA_X = (-32.0, 32.0)
KANCA_EN = 10.0      # dil genişliği
KANCA_BOY = 19.0     # dilin esneyen boyu (yarıklar duvar üstünden bu kadar aşağı iner). Kısaltırsan kırılabilir.
KANCA_DIS = 1.4      # kancanın içeri çıkıntısı (duvardan); cama binme ≈ 0,85–1,0 mm
KANCA_KAL = 0.6      # kancanın camın üstündeki kalınlığı
KANCA_BOSLUK = 0.15  # kanca ile cam arası (sıkıysa artır)
KANCA_YARIK = 0.8    # dili duvardan ayıran yarık genişliği

# ------------------------------------------------------------------------------------------------
# Kartın ölçüleri (Waveshare 3D modelinden)
# ------------------------------------------------------------------------------------------------
KART_X = (-53.00, 53.10)     # cam / kart dış sınırı
KART_Y = (-36.48, 31.78)     # alt kenar … üst kenardaki düğmeler dahil
Z_CAM = 4.80                 # camın ön yüzü
Z_EN_DERIN = -12.10          # arkadaki vidalı terminaller
Z_AYAK_UCU = -7.70           # M3 dişi ayakların arka ucu
DELIKLER = [(-48.95, 27.53), (49.05, 27.53), (-48.95, -32.47), (49.05, -32.47)]  # M3 ayaklar, Ø4,3 delik
AYAK_CAP = 5.5
USB_Y = (18.56, -1.41)       # sağ kenardaki iki USB-C girişinin merkezi
USB_Z = -4.92
USB_ACIKLIK = (13.0, 8.0)    # fiş kılıfı için açıklık (genişlik y, yükseklik z)
DUGME_X = (4.72, -6.50)      # üst kenarda yandan basılan iki düğme (BOOT / RESET)
DUGME_Z = -5.50
MODUL = (14.87, 6.00, 32.87, 31.50)  # ESP32-S3 modülü (x0, y0, x1, y1): arka yarıklar bu bölgeyi kapsar

# Türetilen ölçüler
X0, X1 = KART_X[0] - TOL, KART_X[1] + TOL
Y0, Y1 = KART_Y[0] - TOL, KART_Y[1] + TOL
IW, IH = X1 - X0, Y1 - Y0
CX, CY = (X0 + X1) / 2, (Y0 + Y1) / 2
Z_UST = Z_CAM + CAM_USTU
Z_IC_TABAN = Z_EN_DERIN - HAVA
Z_ALT = Z_IC_TABAN - TABAN
DERINLIK = Z_UST - Z_ALT
OW, OH = IW + 2 * DUVAR, IH + 2 * DUVAR
KANCA_CIKINTI = (Z_CAM + KANCA_BOSLUK + KANCA_KAL + KANCA_DIS) - Z_UST  # kancaların duvardan öne taşması


def kutu(sx: float, sy: float, sz: float, x: float, y: float, z: float) -> Part:
    return Pos(x, y, z) * Box(sx, sy, sz)


def govde() -> Part:
    dis = kutu(OW, OH, DERINLIK, CX, CY, (Z_UST + Z_ALT) / 2)
    dis = fillet(dis.edges().filter_by(Axis.Z), DIS_KOSE)
    dis = fillet(dis.edges().group_by(Axis.Z)[0], 1.5)       # arka kenarlar
    ic = kutu(IW, IH, Z_UST - Z_IC_TABAN + 2, CX, CY, (Z_UST + Z_IC_TABAN) / 2 + 1)
    ic = fillet(ic.edges().filter_by(Axis.Z), 1.0)             # kart köşesi sığsın: r ≤ TOL·√2/(√2−1)
    p = dis - ic

    # Ayaklar: arka yüzden kartın M3 ayaklarının ucuna kadar; içinden vida geçer, arkada havşa
    h = Z_AYAK_UCU - Z_IC_TABAN
    for x, y in DELIKLER:
        p += Pos(x, y, Z_IC_TABAN + h / 2) * Cylinder(AYAK_CAP / 2 + 1.0, h)
        p -= Pos(x, y, (Z_ALT + Z_AYAK_UCU) / 2) * Cylinder(VIDA_DELIK / 2, Z_AYAK_UCU - Z_ALT + 0.2)
        p -= Pos(x, y, Z_ALT + VIDA_BAS_DERIN / 2 - 0.1) * Cylinder(VIDA_BAS / 2, VIDA_BAS_DERIN + 0.2)

    # Geçmeli kancalar: dil = duvarın iki yarık arasında kalan parçası; ucunda içe doğru, üstü 45° pahlı kanca
    # (kart önden bastırılınca pah dili dışa iter, cam geçince dil geri gelip camın kenarına biner).
    z0 = Z_CAM + KANCA_BOSLUK
    ztop = z0 + KANCA_KAL + KANCA_DIS
    for side, wall in ((+1, Y1), (-1, Y0)):          # +1: üst duvar (içe = −y), −1: alt duvar (içe = +y)
        def yy(yi: float) -> float:
            return wall - side * yi                   # yi: iç yüzden içeri doğru mesafe
        prof = [(yy(-DUVAR), Z_UST - 0.01), (yy(0), Z_UST - 0.01), (yy(0), z0), (yy(KANCA_DIS), z0),
                (yy(KANCA_DIS), z0 + KANCA_KAL), (yy(0), ztop), (yy(-DUVAR), ztop)]
        kanca = extrude(Plane.YZ * Polygon(*prof, align=None), KANCA_EN / 2, both=True)
        for x in KANCA_X:
            p += Pos(x, 0, 0) * kanca
            for dx in (-1, 1):
                p -= kutu(KANCA_YARIK, DUVAR + 2, KANCA_BOY + (ztop - Z_UST) + 1,
                          x + dx * (KANCA_EN + KANCA_YARIK) / 2, wall + side * DUVAR / 2,
                          (Z_UST - KANCA_BOY + ztop + 1) / 2)

    # Sağ duvar: USB-C açıklıkları (köşeleri yuvarlak)
    for y in USB_Y:
        a = kutu(DUVAR + 4, USB_ACIKLIK[0], USB_ACIKLIK[1], X1 + DUVAR / 2, y, USB_Z)
        a = fillet(a.edges().filter_by(Axis.X), 2.0)
        p -= a

    # Üst duvar: düğmeler için iğne delikleri
    for x in DUGME_X:
        p -= Pos(x, Y1 + DUVAR / 2, DUGME_Z) * Rot(90, 0, 0) * Cylinder(1.3, DUVAR + 2)

    # Arka yüz: yatay yarık sıraları (ortada bir kaburga), ayakların çevresi dolu kalır.
    # x −40…40 ve y aralığı ESP32 modülünün (en sıcak parça) arkasını da kapsar.
    y = Y0 + 9
    while y < Y1 - 8:
        for xa, xb in ((-40.0, -3.0), (3.0, 40.0)):
            p -= kutu(xb - xa, YARIK, TABAN + 1, (xa + xb) / 2, y, (Z_ALT + Z_IC_TABAN) / 2)
        y += YARIK * 2.2
    # Alt ve üst duvar: baca etkisi için yarıklar (kartın arkasındaki hava katmanı hizasında)
    zc, zh = (Z_IC_TABAN + Z_AYAK_UCU) / 2 - 0.5, 5.0
    for wall_y in (Y0 - DUVAR / 2, Y1 + DUVAR / 2):
        x = -42.0
        while x <= 42.0:
            dugme = wall_y > 0 and any(abs(x - bx) < 4 for bx in DUGME_X)
            dil = any(abs(x - kx) < KANCA_EN / 2 + 4 for kx in KANCA_X)  # esneyen dile yarık açma
            if not (dugme or dil):
                s = kutu(2.4, DUVAR + 2, zh, x, wall_y, zc)
                p -= fillet(s.edges().filter_by(Axis.Y), 1.1)
            x += 6.0
    return p


def stand() -> Part:
    """Yandan bakış profili (u: ileri, v: yukarı) çizilip genişlik boyunca uzatılır."""
    a = math.radians(EGIM)
    s_dir = (-math.sin(a), math.cos(a))   # gövdenin arka yüzü boyunca yukarı
    t_dir = (math.cos(a), math.sin(a))    # gövdenin arka yüzüne dik, öne

    def pt(s: float, t: float) -> tuple[float, float]:
        return (s * s_dir[0] + t * t_dir[0], s * s_dir[1] + t * t_dir[1])

    T = 4.0                    # dayanak kalınlığı
    LS = OH * 0.62             # arka dayanak yüksekliği (gövde boyunun %62'si)
    D = DERINLIK + KANCA_CIKINTI + 0.6   # oturak derinliği (gövde + alt kancaların çıkıntısı + boşluk)
    LIP_H, LIP_T = 5.0, 3.0    # ön tutucu dudak (camın alt kenarını 2,6 mm örter)
    SEAT = 4.0                 # oturak kalınlığı
    TAB = 3.0                  # taban kalınlığı
    # 1) Dayanak + oturak + dudak (s,t düzleminde tek çokgen)
    prof = [pt(LS, -T), pt(LS, 0), pt(0, 0), pt(0, D), pt(LIP_H, D), pt(LIP_H, D + LIP_T),
            pt(-SEAT, D + LIP_T), pt(-SEAT, -T)]
    vmin = min(v for _, v in prof)
    ust_arka = pt(LS, -T)[0]                          # dayanağın en arka noktası (u)
    back = ust_arka - 10.0                            # taban, dayanağın arkasına taşsın (devrilmesin)
    front = max(u for u, _ in prof)
    a1, a2 = pt(-SEAT, -T), pt(-SEAT, D + LIP_T)      # oturağın alt kenarı
    parcalar = [
        prof,
        # 2) Zemin tabanı
        [(back, vmin - TAB), (front, vmin - TAB), (front, vmin), (back, vmin)],
        # 3) Oturağın altını tabana bağlayan dolgu
        [a1, a2, (a2[0], vmin - 0.01), (a1[0], vmin - 0.01)],
        # 4) Arka destek kolu: dayanağın ortasından tabanın arka ucuna
        [pt(LS * 0.55, -T), pt(LS * 0.40, -T), (back + 8.0, vmin), (back, vmin)],
    ]
    yuzler = [Polygon(*c, align=None) for c in parcalar]
    profil = yuzler[0]
    for f in yuzler[1:]:
        profil = profil + f
    genislik = OW - 16.0       # gövdeden dar: yanlardaki USB açıklıkları ve kablo serbest
    p = extrude(Plane.YZ * profil, genislik / 2, both=True)
    # Arka dayanakta hava penceresi (gövdenin arka yarıkları kapanmasın); yanlarda 11 mm kiriş kalır
    u, v = pt(LS * 0.55, -T / 2)
    p -= Pos(0, u, v) * Rot(EGIM, 0, 0) * Box(genislik - 22, T + 8, LS * 0.62)
    # Kablo için tabanın sağ arka köşesinde çentik yok: kablo gövdenin sağından çıkıp standın yanından iner
    return p


def montaj_yeri() -> Location:
    """Gövdeyi (ve kartı) standa oturmuş konumuna taşıyan dönüşüm: alt-arka kenar oturağın köşesine,
    arka yüz dayanağa yaslı. Gövdenin +x'i standın −x'ine düşer (sağdaki USB kablosu standın solunda değil,
    önden bakınca yine sağda kalır)."""

    a = math.radians(EGIM)
    duzlem = Plane(origin=(0, 0, 0), x_dir=(-1, 0, 0), z_dir=(0, math.cos(a), math.sin(a)))
    return Location(duzlem) * Pos(-CX, -(Y0 - DUVAR) + 0.05, -Z_ALT + 0.05)


def baski_yonu(part: Part, yan: bool = False) -> Part:
    """STL'ler baskı yönünde: en alt yüz z = 0'da. `yan`: parçayı yan yüzü tablaya gelecek şekilde çevir (stand)."""
    if yan:
        part = Rot(0, 90, 0) * part
    bb = part.bounding_box()
    return Pos(-bb.center().X, -bb.center().Y, -bb.min.Z) * part


def deneme_cercevesi(g: Part) -> Part:
    """Gövdenin tabanı ve iç ayakları çıkarılmış hali (yalnızca duvarlar + kancalar): kartın oturuşu, kancaların
    tutuşu, USB fişleri ve düğme delikleri tam gövdeyi basmadan denensin diye."""
    return g - kutu(IW - 0.01, IH - 0.01, Z_AYAK_UCU - Z_ALT + 2, CX, CY, (Z_ALT + Z_AYAK_UCU) / 2 - 0.9)


def kaydet(part: Part, ad: str, out: Path, yan: bool = False) -> None:
    export_stl(baski_yonu(part, yan), str(out / f"{ad}.stl"), tolerance=0.02, angular_tolerance=0.15)
    export_step(part, str(out / f"{ad}.step"))  # STEP: kullanım konumunda (CAD'de düzenlemek için)
    bb = part.bounding_box()
    print(f"{ad}: {bb.size.X:.1f} × {bb.size.Y:.1f} × {bb.size.Z:.1f} mm, hacim {part.volume / 1000:.1f} cm³")


def main() -> None:
    out = Path(__file__).parent / "cikti"
    out.mkdir(exist_ok=True)
    g, s = govde(), stand()
    kaydet(g, "govde", out)
    kaydet(s, "stand", out, yan=True)
    d = deneme_cercevesi(g)
    export_stl(baski_yonu(d), str(out / "deneme_cercevesi.stl"), tolerance=0.02, angular_tolerance=0.15)
    db = d.bounding_box()
    print(f"deneme_cercevesi: {db.size.X:.1f} × {db.size.Y:.1f} × {db.size.Z:.1f} mm, hacim {d.volume / 1000:.1f} cm³")
    yer = montaj_yeri()
    cakisma = (s & (yer * g)).volume
    print(f"stand ↔ gövde çakışması: {cakisma:.2f} mm³")
    export_stl(s + yer * g, str(out / "montaj_onizleme.stl"), tolerance=0.05)
    print(f"İç ölçü {IW:.1f} × {IH:.1f}, derinlik {DERINLIK:.1f} mm, dış {OW:.1f} × {OH:.1f} mm, eğim {EGIM}°")
    if "--denetle" in sys.argv:
        denetle(g, sys.argv[sys.argv.index("--denetle") + 1] if len(sys.argv) > sys.argv.index("--denetle") + 1
                else None)


def denetle(g: Part, step: str | None) -> None:  # noqa: C901
    """Gövde ile kart modelinin çakışma hacmi (0'a yakın olmalı)."""
    from build123d import import_step
    if not step:
        print("--denetle <waveshare .stp yolu> gerekli")
        return
    kart = import_step(step)
    toplam = 0.0
    for s in kart.solids():
        if not s.bounding_box().overlaps(g.bounding_box()):
            continue
        v = (g & s).volume
        if v > 0.01:
            b = s.bounding_box()
            print(f"  ÇAKIŞMA {v:.2f} mm³: parça {b.min.X:.1f}..{b.max.X:.1f}, {b.min.Y:.1f}..{b.max.Y:.1f}, "
                  f"{b.min.Z:.1f}..{b.max.Z:.1f}")
            toplam += v
    print(f"çakışma toplamı: {toplam:.2f} mm³")


if __name__ == "__main__":
    main()
