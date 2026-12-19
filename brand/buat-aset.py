#!/usr/bin/env python3
"""Membuat ulang aset branding runee.fun dengan gaya Google.

Sumber ikon: brand/assets/icon-master.svg (grid 2x2 tile, Primary #4285F4 di atas putih).
Warna: Primary #4285F4 di atas putih #FFFFFF (lihat brand/README.md §4).
Font teks: brand/fonts/roboto_*.ttf (Roboto, Apache 2.0).

Pemakaian (dari root repo plan):
  python3 brand/buat-aset.py

Butuh ImageMagick (magick) di PATH. Menimpa berkas di assets/.
"""
import os
import subprocess
import sys
import tempfile

BR = os.path.abspath(os.path.join(os.path.dirname(__file__)))
ASSETS_DIR = os.path.join(BR, "assets")
MASTER_SVG = os.path.join(ASSETS_DIR, "icon-master.svg")
BIRU = "#4285F4"
PUTIH = "#FFFFFF"
TEKS = "#202124"
TEKS2 = "#5F6368"
ABU = "#F1F3F4"
ROBOTO_REG = os.path.join(BR, "fonts", "roboto_regular.ttf")
ROBOTO_MED = os.path.join(BR, "fonts", "roboto_medium.ttf")

# Kanvas master 1024 dengan margin 88 px: blok tile selebar 848 px.
MASTER_KANVAS = 1024
MASTER_BLOK = 848


def jalankan(args):
    if not os.path.exists(MASTER_SVG):
        sys.exit(f"galat: sumber tidak ditemukan: {MASTER_SVG}")
    subprocess.run(["magick", *args], check=True)


def simpan(path, args):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    jalankan(args + [path])
    print("tulis", os.path.relpath(path, BR))


def master_png(tmp, px, fondo, nama):
    """Rasterkan master ke px x px. fondo = warna latar, atau 'none' untuk transparan."""
    src = MASTER_SVG
    if fondo == "none":
        # Buang latar putih dari SVG supaya hasilnya benar-benar transparan.
        with open(MASTER_SVG, encoding="utf-8") as f:
            svg = f.read()
        bg = '<rect width="1024" height="1024" fill="#FFFFFF"/>'
        if bg not in svg:
            sys.exit("galat: latar putih tidak ditemukan di icon-master.svg")
        src = os.path.join(tmp, f"master-transparan-{nama}.svg")
        with open(src, "w", encoding="utf-8") as f:
            f.write(svg.replace(bg, ""))
    out = os.path.join(tmp, f"{nama}-{px}.png")
    jalankan(["-background", fondo, "-density", "300", src,
              "-resize", f"{px}x{px}", "PNG32:" + out])
    return out


def master_mono_png(tmp, px):
    """Versi satu warna: semua tile putih, latar transparan (untuk tema Android)."""
    with open(MASTER_SVG, encoding="utf-8") as f:
        svg = f.read()
    bg = '<rect width="1024" height="1024" fill="#FFFFFF"/>'
    if bg not in svg:
        sys.exit("galat: latar putih tidak ditemukan di icon-master.svg")
    svg = svg.replace(bg, '<rect width="1024" height="1024" fill="#000000"/>', 1)
    svg = svg.replace(BIRU, PUTIH)
    src = os.path.join(tmp, "mono-src.svg")
    with open(src, "w", encoding="utf-8") as f:
        f.write(svg)
    gray = os.path.join(tmp, f"mono-gray-{px}.png")
    jalankan(["-background", "#000000", "-density", "300", src,
              "-resize", f"{px}x{px}", "-colorspace", "gray", gray])
    out = os.path.join(tmp, f"mono-{px}.png")
    jalankan([gray, "-transparent", "black", "-fill", PUTIH, "-colorize", "100",
              "PNG32:" + out])
    return out


def main():
    with tempfile.TemporaryDirectory() as tmp:
        # Ikon master 1024, latar putih.
        master1024 = master_png(tmp, 1024, PUTIH, "master")
        simpan(os.path.join(ASSETS_DIR, "icon-master-1024.png"),
               [master1024, "-alpha", "off"])

        # Adaptif: lapisan depan 432, seluruh ikon 288 px di tengah (zona aman 66%).
        fg288 = master_png(tmp, 288, "none", "fg")
        simpan(os.path.join(ASSETS_DIR, "icon-adaptive-fg.png"),
               ["-size", "432x432", "xc:none", fg288, "-geometry", "+72+72", "-composite"])
        simpan(os.path.join(ASSETS_DIR, "icon-adaptive-bg.png"),
               ["-size", "432x432", "xc:" + PUTIH])
        mono288 = master_mono_png(tmp, 288)
        simpan(os.path.join(ASSETS_DIR, "icon-adaptive-mono.png"),
               ["-size", "432x432", "xc:none", mono288, "-geometry", "+72+72", "-composite"])

        # Foto profil: blok tile 408 px di tengah kanvas putih.
        profil_px = round(408 * MASTER_KANVAS / MASTER_BLOK)
        profil = master_png(tmp, profil_px, PUTIH, "profil")
        off = (1024 - profil_px) // 2
        simpan(os.path.join(ASSETS_DIR, "icon-profil-1024.png"),
               ["-size", "1024x1024", "xc:" + PUTIH, profil,
                "-geometry", f"+{off}+{off}", "-composite"])
        simpan(os.path.join(ASSETS_DIR, "icon-profil-512.png"),
               ["-size", "1024x1024", "xc:" + PUTIH, profil,
                "-geometry", f"+{off}+{off}", "-composite", "-resize", "512x512"])

        # Ikon toko 512, tanpa alfa.
        simpan(os.path.join(ASSETS_DIR, "icon-512.png"),
               [master1024, "-resize", "512x512", "-alpha", "off"])

        # Feature graphic 1024x500: blok ikon 300 px di kiri, nama, tagline (EN dan ID).
        blok_feat = 300
        feat_px = round(blok_feat * MASTER_KANVAS / MASTER_BLOK)
        feat = master_png(tmp, feat_px, PUTIH, "feat")
        fx = 90 - (feat_px - blok_feat) // 2
        fy = 100 - (feat_px - blok_feat) // 2
        for suffix, tagline in (("", "Small apps, one purpose each."),
                                ("-id", "Aplikasi kecil, untuk satu tujuan.")):
            simpan(os.path.join(ASSETS_DIR, f"feature-1024x500{suffix}.png"), [
                "-size", "1024x500", "xc:" + PUTIH,
                feat, "-geometry", f"+{fx}+{fy}", "-composite",
                "-font", ROBOTO_MED, "-pointsize", "96", "-fill", TEKS,
                "-annotate", "+430+230", "runee.fun",
                "-font", ROBOTO_REG, "-pointsize", "38", "-fill", TEKS2,
                "-annotate", "+434+310", tagline,
            ])

        # Frame screenshot 1080x1920: panel atas abu, panel putih mulai y=480.
        blok_shot = 160
        shot_px = round(blok_shot * MASTER_KANVAS / MASTER_BLOK)
        shot = master_png(tmp, shot_px, "none", "shot")
        sx = 460 - (shot_px - blok_shot) // 2
        sy = 120 - (shot_px - blok_shot) // 2
        simpan(os.path.join(ASSETS_DIR, "screenshot-frame-1080x1920.png"), [
            "-size", "1080x1920", "xc:" + PUTIH,
            "-fill", ABU, "-draw", "rectangle 0,0 1079,479",
            shot, "-geometry", f"+{sx}+{sy}", "-composite",
            "-font", ROBOTO_MED, "-pointsize", "56", "-fill", TEKS,
            "-gravity", "north", "-annotate", "+0+310", "runee.fun",
        ])

        # Lockup ikon + wordmark: ikon 300 px, jarak seperempat tinggi ikon (75 px).
        lk_icon = master_png(tmp, 300, PUTIH, "lockup")
        ps, pad, gap, icon_h = 160, 90, 75, 300
        w1 = int(jalankan_output(["-font", ROBOTO_MED, "-pointsize", str(ps), "label:runee", "-format", "%w", "info:"]))
        w2 = int(jalankan_output(["-font", ROBOTO_MED, "-pointsize", str(ps), "label:.fun", "-format", "%w", "info:"]))
        cw = pad * 2 + icon_h + gap + w1 + w2
        ch = pad * 2 + icon_h
        tx = pad + icon_h + gap
        base = pad + icon_h // 2 + 58
        simpan(os.path.join(ASSETS_DIR, "lockup-runee.png"), [
            "-size", f"{cw}x{ch}", "xc:" + PUTIH,
            lk_icon, "-geometry", f"+{pad}+{pad}", "-composite",
            "-font", ROBOTO_MED, "-pointsize", str(ps), "-fill", TEKS,
            "-annotate", f"+{tx}+{base}", "runee",
            "-fill", BIRU, "-annotate", f"+{tx + w1}+{base}", ".fun",
        ])


def jalankan_output(args):
    return subprocess.run(["magick", *args], check=True, capture_output=True, text=True).stdout.strip()


if __name__ == "__main__":
    main()
