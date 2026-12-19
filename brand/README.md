# Branding runee.fun — gaya Google

Satu berkas ini adalah sumber tunggal untuk branding runee.fun. Aset yang dihasilkan ada di `assets/`, font di `fonts/`, dan skrip pembuatnya `buat-aset.py`.

Single source for the runee.fun brand. Generated assets are in `assets/`, fonts in `fonts/`, and the generator is `buat-aset.py`.

Dibaca bersama `stddev/01-penamaan.md` §2 (package) dan `stddev/05-distribusi.md` (kontak toko). Tanpa kata sandi, token, atau kunci.

Read together with `stddev/01-penamaan.md` §2 (package) and `stddev/05-distribusi.md` (store contact). No passwords, tokens, or keys.

## 1. Identitas / Identity

| Item | Isi / Value |
|---|---|
| Nama branding / Brand name | runee.fun |
| Email | abdulkarim94786@gmail.com |
| Domain | runee.fun |
| Package (format) | `runee.fun.<nama>` |

## 2. Deskripsi / Description

Branding untuk pengembangan aplikasi yang ringan dan mudah dipasang. Gaya visual mengikuti gaya Google: netral, putih, biru aksi, font Roboto. Fokus pada aplikasi Android berukuran kecil, dengan satu ABI, kode sederhana, dan tanpa dependensi yang tidak perlu. Setiap aplikasi dibuat untuk satu kebutuhan spesifik, dan data pengguna disimpan di perangkat.

Brand for lightweight, easy-to-install app development. The visual style follows the Google style: neutral, white, action blue, Roboto type. Focus on small Android apps, single ABI, simple code, no unnecessary dependencies. Each app serves one specific need, and user data stays on the device.

## 3. Ruang lingkup / Scope

Gaya Google berlaku di semua tempat, tanpa pengecualian:

Google style applies everywhere, with no exceptions:

1. **Situs runee.fun** (halaman publik dan favicon). / **runee.fun website** (public pages and favicon).
2. **Pendaftaran branding ke toko pihak ketiga** (ikon toko, feature graphic, tangkapan layar, deskripsi listing). / **Store registration** (store icon, feature graphic, screenshots, listing copy).
3. **Aplikasi**: UI, ikon launcher, dan aset aplikasi lainnya (`stddev/03-ui.md`). Pustaka UI ada di `pustaka/`. / **Apps**: UI, launcher icons, and other app assets (`stddev/03-ui.md`). UI library is in `pustaka/`.

Tidak ada rune, batu, ornamen emas, atau latar navy di mana pun.
No runes, stone, gold ornaments, or navy backgrounds anywhere.

Aturan teknis di `stddev/` tetap berlaku untuk semua aplikasi runee.fun: APK rilis di bawah 10 MB dan ABI `arm64-v8a` (`stddev/02-proyek.md` §4).
Technical rules in `stddev/` still apply to every runee.fun app: release APK under 10 MB and `arm64-v8a` ABI (`stddev/02-proyek.md` §4).

Package `runee.fun.<nama>` untuk aplikasi baru (`stddev/01-penamaan.md` §2) adalah pengenal teknis, bukan visual. Aplikasi yang sudah rilis mempertahankan `applicationId`-nya. Nama tampilan launcher (`app_name`) mengikuti nama aplikasi, bukan merek runee.fun.
Package `runee.fun.<nama>` for new apps (`stddev/01-penamaan.md` §2) is a technical identifier, not a visual one. Released apps keep their `applicationId`. The launcher display name (`app_name`) follows the app name, not the brand.

## 4. Palet / Palette

Satu palet untuk semua. Nilai sama dengan `stddev/03-ui.md` §2. Jika berbeda, `stddev/03-ui.md` yang berlaku, lalu perbaiki berkas ini.

One palette for everything. Values match `stddev/03-ui.md` §2. If they differ, `stddev/03-ui.md` wins; then fix this file.

| Token | Terang / Light | Gelap / Dark | Peran / Role |
|---|---|---|---|
| Primary | `#4285F4` | `#8AB4F8` | Aksi utama, tautan / Main action, links |
| Error | `#EA4335` | `#F28B82` | Galat, hapus / Error, delete |
| Waiting | `#FBBC05` | `#FBBC05` | Menunggu / Waiting (teks di terang: `#E37400`) |
| Success | `#34A853` | `#81C995` | Sukses, tersinkron / Success, synced |
| Background | `#FFFFFF` | `#202124` | Latar / Background |
| Surface | `#FFFFFF` | `#292A2D` | Kartu, panel / Cards, panels |
| Surface variant | `#F1F3F4` | `#3C4043` | Chip, input / Chips, inputs |
| Outline | `#DADCE0` | `#5F6368` | Garis / Lines |
| Text | `#202124` | `#E8EAED` | Teks utama / Primary text |
| Text secondary | `#5F6368` | `#9AA0A6` | Teks pendukung / Secondary text |

- Netral dulu: latar putih atau abu-hitam. Warna aksen hanya untuk aksi dan status. / Neutral first: white or grey-black backgrounds. Accent colours only for actions and status.
- Ikon dan aset toko memakai Primary `#4285F4` di atas putih `#FFFFFF`. / Icons and store assets use Primary `#4285F4` on white `#FFFFFF`.
- Teks di atas putih wajib kontras minimal 4.5:1. `#FBBC05` tidak lulus untuk teks; pakai `#E37400`. / Text on white must reach 4.5:1 contrast. `#FBBC05` fails for text; use `#E37400`.
- Implementasi Android: `ui/theme/Color.kt` saja (`stddev/03-ui.md` §2). / Android implementation: `ui/theme/Color.kt` only (`stddev/03-ui.md` §2).
- Variasi di luar palet tidak diizinkan, termasuk untuk "variasi" ikon (`pustaka/variasi/README.md`). / Variations outside the palette are not allowed, including icon variations (`pustaka/variasi/README.md`).

## 5. Tipografi / Typography

Satu keluarga font untuk semua: Roboto (`fonts/roboto_regular.ttf`, `fonts/roboto_medium.ttf`, Apache 2.0). Roboto Mono hanya untuk nilai teknis. Sama dengan `stddev/03-ui.md` §3.

One font family for everything: Roboto. Roboto Mono only for technical values. Same as `stddev/03-ui.md` §3.

| Gaya / Style | Font | Ukuran / line (sp) |
|---|---|---|
| headlineSmall | Roboto | 24 / 32 |
| titleLarge | Roboto | 22 / 28 |
| titleMedium | Roboto Medium | 16 / 24 |
| bodyLarge | Roboto | 16 / 24 |
| bodyMedium | Roboto | 14 / 20 |
| labelLarge | Roboto Medium | 14 / 20 |
| labelSmall | Roboto Mono | 11 / 16 |

- Judul memakai Normal atau Medium, tidak bold penuh. / Titles use Normal or Medium, not full bold.
- Situs dan aset toko memakai skala yang sama dengan aplikasi. / Website and store assets use the same scale as the apps.
- Teks dua bahasa dalam satu font. / Both languages use the same font.

## 6. Wordmark

Teks "runee.fun" dalam Roboto Medium, warna Text `#202124` di latar putih, atau `#E8EAED` di latar gelap. Tidak ada logo custom, tidak ada ornamen. Lockup ikon + wordmark: `assets/lockup-runee.png`.

The text "runee.fun" in Roboto Medium, Text colour `#202124` on white, or `#E8EAED` on dark. No custom logo, no ornaments. Icon + wordmark lockup: `assets/lockup-runee.png`.

- Jarak ikon ke wordmark minimal seperempat tinggi ikon. / Gap from icon to wordmark: at least one quarter of the icon height.
- Area bebas: minimal tinggi huruf "r" di setiap sisi. / Clear space: at least the x-height of the "r" on every side.
- Ukuran minimal: 80 px lebar (digital), 20 mm (cetak). / Minimum width: 80 px (digital), 20 mm (print).
- Jangan diubah warnanya di luar palet, diputar, atau diberi bayangan. / Do not recolour outside the palette, rotate, or add shadows.

## 7. Nada suara / Voice

- Singkat, jelas, faktual. Tidak berlebihan. Ramah dan langsung, seperti teks di aplikasi Google. / Short, clear, factual. No hype. Friendly and direct, like text in Google apps.
- Sebut yang nyata: ukuran kecil, data di perangkat, satu tujuan per aplikasi. / Name only real things: small size, data on device, one purpose per app.
- Tidak menjanjikan yang belum ada di build rilis. / Do not promise anything not in the release build.

Tagline (tagline 1 disetujui pemilik; 2 dan 3 masih usulan / tagline 1 approved by the owner; 2 and 3 still proposals):

| # | ID | EN |
|---|---|---|
| 1 | Aplikasi kecil, untuk satu tujuan. | Small apps, one purpose each. |
| 2 | Ringan dipasang, data tetap di perangkat. | Light to install, data stays on your device. |
| 3 | Ditulis singkat, dijalankan cepat. | Written short, runs fast. |

Tagline 1 dipakai di feature graphic toko. / Tagline 1 is used on the store feature graphic.

Kata yang dihindari / Words to avoid:

- "revolusioner", "terbaik", "AI-powered" tanpa fitur nyata. / "revolutionary", "best", "AI-powered" without a real feature.
- "cloud" atau "sinkron ke server" jika aplikasi tidak memakainya. / "cloud" or "server sync" unless the app uses it.
- Metafora rune, batu, atau ramalan. / Rune, stone, or prophecy metaphors.

## 8. Ikon dan aset toko / Icon and store assets

Ikon: empat tile aplikasi dalam grid 2x2 (satu tujuan, ringan dan cepat, data di perangkat, mudah dipasang), Primary `#4285F4` di atas putih. Sumber: `brand/assets/icon-master.svg`. Semua PNG dibuat ulang dari sumber itu oleh `buat-aset.py`.

Icon: a 2x2 grid of app tiles (one purpose, light and fast, data on device, easy install), Primary `#4285F4` on white. Source: `brand/assets/icon-master.svg`. All PNGs are regenerated from it by `buat-aset.py`.

| Berkas / File | Ukuran / Size | Fungsi / Purpose |
|---|---|---|
| `icon-master.svg` | vektor / vector | Sumber ikon. Jangan diedit PNG dengan tangan. / Icon source. Do not hand-edit PNGs. |
| `icon-master-1024.png` | 1024x1024 | Master. Blok tile 848 px di tengah, latar putih. / Master. 848 px tile block centred on white. |
| `icon-adaptive-fg.png` | 432x432, RGBA | Lapisan depan ikon adaptif Android, ikon 288 px (zona aman 66%). / Android adaptive foreground, 288 px icon (66% safe zone). |
| `icon-adaptive-bg.png` | 432x432 | Lapisan latar ikon adaptif, putih. / Adaptive background, white. |
| `icon-adaptive-mono.png` | 432x432, RGBA | Versi satu warna (putih) untuk ikon bertema Android. / Single-colour (white) themed icon. |
| `icon-profil-1024.png` | 1024x1024 | Foto profil pengembang. Blok tile 408 px di tengah kanvas putih. / Developer profile photo. |
| `icon-profil-512.png` | 512x512 | Sama, ukuran kecil. / Same, small size. |
| `lockup-runee.png` | 1243x480 | Ikon + wordmark runee.fun. / Icon + runee.fun wordmark. |
| `icon-512.png` | 512x512, sRGB, tanpa alfa / no alpha | Ikon toko, biru di latar putih. / Store icon. |
| `feature-1024x500.png` | 1024x500 | Feature graphic bahasa Inggris. / English feature graphic. |
| `feature-1024x500-id.png` | 1024x500 | Feature graphic bahasa Indonesia. / Indonesian feature graphic. |
| `screenshot-frame-1080x1920.png` | 1080x1920 | Template bingkai screenshot: header abu `#F1F3F4` (0–479), panel putih di bawahnya. / Screenshot frame: grey header (0–479), white panel below. |

Aturan pakai / Usage rules:

- Ikon datar: tanpa bayangan, gradasi, bingkai, atau teks tambahan. Jangan ubah potongan, warna, atau rasio. / The icon is flat: no shadow, gradient, frame, or extra text. Do not change crop, colours, or proportions.
- Foto profil: pakai `icon-profil-*.png`. Untuk ikon adaptif, pakai `fg` dan `bg` bersama, bukan `icon-master-1024.png`. / Profile photo: use `icon-profil-*.png`. For adaptive icons, use `fg` and `bg` together, not `icon-master-1024.png`.
- Ukuran kecil dibuat dari sumber 1024 px, bukan diperbesar dari versi kecil. / Small sizes come from the 1024 px source, not scaled up.
- Untuk tiap aplikasi, screenshot dibuat dari template bingkai dengan isi aplikasi di panel putih. / For each app, screenshots use the frame template with app content in the white panel.
- Feature graphic memuat ikon, wordmark, dan tagline. Nama "runee.fun" muncul sekali. / The feature graphic has the icon, wordmark, and tagline. The name appears once.
- Jika ukuran atau teks berubah, ubah `buat-aset.py` dan tabel ini bersamaan. / If sizes or text change, update `buat-aset.py` and this table together.

Regenerasi / Regenerate (dari root repo / from repo root):

```
python3 brand/buat-aset.py
```

Butuh ImageMagick (`magick`). / Requires ImageMagick (`magick`).

## 9. Lisensi / License

- Roboto (`fonts/`): Apache License 2.0.
- Ikon branding (`brand/assets/icon-master.svg`): buatan sendiri, tidak memakai Material Symbols. / Brand icon: original work, does not use Material Symbols.
- Ikon UI aplikasi (`pustaka/ikon/`): Material Symbols, Apache 2.0. Lihat `pustaka/README.md`. / App UI icons (`pustaka/ikon/`): Material Symbols, Apache 2.0. See `pustaka/README.md`.
