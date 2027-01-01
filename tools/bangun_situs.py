#!/usr/bin/env python3
"""Bangun situs runee.fun dari repo aplikasi di GitHub.

Untuk tiap repo di apps.json:
- ambil GitHub Release terbaru; tanpa release -> dilewati (tidak tampil).
- ambil docs/panduan.id.md dan docs/panduan.en.md dari branch main.
- tulis <slug>/index.html, <slug>/ikon.png, dan <slug>.html (redirect).
Lalu tulis index.html dan salin privacy.html, CNAME, .nojekyll.

Pemakaian:
  python3 tools/bangun_situs.py            # bangun ke folder repo ini
  python3 tools/bangun_situs.py --cek      # bangun ke folder sementara, lalu cek
  python3 tools/bangun_situs.py --keluar DIR
Env: GH_TOKEN (opsional, menaikkan batas API).
"""
import argparse
import base64
import html
import json
import os
import posixpath
import re
import shutil
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import markdown

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.github.com"


def gh_headers(accept="application/vnd.github+json"):
    h = {"Accept": accept, "X-GitHub-Api-Version": "2022-11-28",
         "User-Agent": "runee-fun-situs"}
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def salin(src, dst):
    """Salin berkas, lewati bila sumber dan tujuan sama (saat membangun di repo)."""
    if Path(src).resolve() == Path(dst).resolve():
        return
    shutil.copy2(src, dst)


def ambil_json(client, url):
    r = client.get(url, headers=gh_headers())
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


def ambil_isi(client, owner, repo, path, ref="main"):
    """Isi berkas dari branch ref. Mengembalikan bytes atau None."""
    data = ambil_json(client, f"{API}/repos/{owner}/{repo}/contents/{path}?ref={ref}")
    if data is None or data.get("type") != "file":
        return None
    return base64.b64decode(data["content"])


def pisah_front_matter(teks):
    """Mengembalikan (dict, isi). Front matter sederhana: baris `kunci: nilai`."""
    meta = {}
    if not teks.startswith("---"):
        return meta, teks
    parts = teks.split("---", 2)
    if len(parts) < 3:
        return meta, teks
    for baris in parts[1].splitlines():
        if ":" in baris:
            k, v = baris.split(":", 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta, parts[2].lstrip("\n")


def render_md(teks):
    return markdown.markdown(teks, extensions=["tables", "fenced_code", "sane_lists"])


def cari_apk(rilis, repo, cfg):
    """Cari aset APK rilis. Nama `apk_nama` (stddev/10-situs.md §2), mis.
    `keyboard-v1.1.22-arm64-v8a.apk`; pola `-arm64-v8a-release.apk` dan `<repo-lower><apk_lama>`
    juga diterima."""
    tag = rilis.get("tag_name", "")
    harapan = [
        cfg["apk_nama"].format(slug=repo.lower(), tag=tag),
        f"{repo.lower()}-{tag}-arm64-v8a-release.apk",
        repo.lower() + cfg["apk_lama"],
    ]
    for nama in harapan:
        for aset in rilis.get("assets", []):
            if aset.get("name") == nama:
                slug = repo.lower()
                owner = cfg["owner"]
                pub_url = f"https://github.com/{owner}/runee_fun/releases/download/{slug}-{tag}/{nama}"
                return pub_url, nama
    return None, harapan[0]


WIB = timezone(timedelta(hours=7))
BULAN_ID = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
            "Agustus", "September", "Oktober", "November", "Desember"]
BULAN_EN = ["January", "February", "March", "April", "May", "June", "July",
            "August", "September", "October", "November", "December"]

# Istilah teknis yang dilarang di panduan pengguna (stddev/10-situs.md §8).
# Dipindai pada sumber markdown panduan; satu cocok = situs tidak dibangun.
ISTILAH_TERLARANG = [
    r"SHA-?1", r"SHA-?256", r"MD5", r"checksums?", r"CHECKSUMS\.txt",
    r"hash", r"digest", r"sertifikat", r"sidik\s+jari", r"fingerprint",
    r"CERT_FINGERPRINT", r"signature", r"apksigner", r"keystore",
    r"ABI", r"arm64(-v8a)?", r"minSdk", r"targetSdk", r"versionCode",
    r"applicationId", r"AAB", r"Gradle", r"APK", r"commit", r"Git",
    r"cocokkan",
]
POLA_TERLARANG = re.compile(
    r"(?<![\w-])(" + "|".join(ISTILAH_TERLARANG) + r")(?![\w-])", re.IGNORECASE)


class PanduanTerlarang(RuntimeError):
    pass


MAKS_BARIS_PANDUAN = 45


def periksa_panjang(repo, bahasa, teks):
    """Panduan ringkas saja: gagal bila melebihi MAKS_BARIS_PANDUAN baris."""
    baris = len(teks.splitlines())
    if baris > MAKS_BARIS_PANDUAN:
        raise PanduanTerlarang(
            f"{repo} docs/panduan.{bahasa}.md {baris} baris, maks {MAKS_BARIS_PANDUAN}")


def periksa_istilah(repo, bahasa, teks):
    """Gagal bila panduan memuat istilah teknis yang dilarang untuk pengguna."""
    temuan = sorted({m.group(0) for m in POLA_TERLARANG.finditer(teks)})
    if temuan:
        raise PanduanTerlarang(
            f"{repo} docs/panduan.{bahasa}.md memuat istilah terlarang: {', '.join(temuan)}")


def format_rilis(published_at, bahasa):
    """Tanggal dan jam rilis dalam WIB, mengikuti bahasa halaman. Kosong bila tidak ada."""
    if not published_at:
        return ""
    waktu = datetime.fromisoformat(published_at.replace("Z", "+00:00")).astimezone(WIB)
    if bahasa == "id":
        return f"{waktu.day} {BULAN_ID[waktu.month - 1]} {waktu.year}, {waktu:%H.%M} WIB"
    return f"{waktu.day} {BULAN_EN[waktu.month - 1]} {waktu.year}, {waktu:%H:%M} UTC+7"


# Token dari plan/brand/tokens.json (netral monokrom, Geist + Geist Mono,
# daftar datar tanpa batas kartu). brand/buat-aset.py --export-css saat ini
# gagal (KeyError: 'shape'), jadi nilai disalin persis dari tokens.json.
CSS = """
@font-face{font-family:Geist;font-weight:400;src:url(AKARassets/fonts/geist_regular.ttf) format("truetype");font-display:swap}
@font-face{font-family:Geist;font-weight:500;src:url(AKARassets/fonts/geist_medium.ttf) format("truetype");font-display:swap}
@font-face{font-family:"Geist Mono";font-weight:400;src:url(AKARassets/fonts/geist_mono_regular.ttf) format("truetype");font-display:swap}
:root{--primary:#111827;--primary-soft:#6B7280;--on-primary:#FFFFFF;--bg:#FFFFFF;
--surface:#FAFAFA;--surface-v:#F4F4F5;--outline:#E5E7EB;--text:#111827;--text2:#52525B;
--sans:Geist,Inter,system-ui,sans-serif;--mono:"Geist Mono",ui-monospace,monospace}
@media (prefers-color-scheme:dark){:root{--primary:#F3F4F6;--primary-soft:#9CA3AF;
--on-primary:#121417;--bg:#121417;--surface:#181B20;--surface-v:#22262C;
--outline:#272A30;--text:#F3F4F6;--text2:#9CA3AF}}
*{box-sizing:border-box}
html{background:var(--bg)}
body{margin:0;font-family:var(--sans);color:var(--text);line-height:1.6;font-size:16px}
main{max-width:840px;margin:0 auto;padding:48px 20px 64px}
a{color:var(--text);text-decoration:underline;text-underline-offset:3px}
.kepala{display:flex;align-items:center;gap:16px;margin-bottom:24px}
.kepala img{width:64px;height:64px;border-radius:14px}
.merek{display:flex;align-items:center;gap:10px;margin-bottom:32px;color:var(--text);text-decoration:none}
.merek img{width:32px;height:32px}
.merek img.mark-gelap{display:none}
.merek b{font-weight:500;font-size:20px;letter-spacing:-.01em}
@media (prefers-color-scheme:dark){
 .merek img.mark-terang{display:none}
 .merek img.mark-gelap{display:block}}
h1{font-size:28px;font-weight:500;line-height:36px;margin:0;letter-spacing:-.01em}
h2{font-size:22px;font-weight:500;margin:32px 0 8px}
h3{font-size:16px;font-weight:500;margin:24px 0 8px}
.ringkas{color:var(--text2);margin:4px 0 0}
.tombol{display:inline-block;background:var(--primary);color:var(--on-primary);
padding:10px 24px;border-radius:10px;font-weight:500;font-size:14px;margin:8px 0 0;
text-decoration:none}
.tombol.sekunder{background:var(--surface-v);color:var(--text)}
.kartu{display:flex;align-items:center;gap:16px;min-height:56px;padding:12px 0;
border-bottom:1px solid var(--outline);color:var(--text);text-decoration:none}
.kartu:first-of-type{border-top:1px solid var(--outline)}
.kartu img{width:48px;height:48px;border-radius:10px;flex:none}
.kartu strong{display:block;font-weight:500;font-size:16px}
.kartu span{color:var(--text2);font-size:14px}
.tampilan{margin-top:24px;border-top:1px solid var(--outline);padding-top:8px}
.tampilan figure{margin:0 auto;max-width:420px}
.tampilan svg{width:100%;height:auto;display:block;border:1px solid var(--outline);border-radius:18px;background:var(--surface)}
.panduan{margin-top:24px;border-top:1px solid var(--outline);padding-top:8px}
.panduan img{max-width:100%;height:auto}
pre,code{font-family:var(--mono);font-size:13px}
pre{background:var(--surface-v);padding:12px;overflow:auto}
code{background:var(--surface-v);padding:1px 4px}
pre code{background:none;padding:0}
table{border-collapse:collapse;width:100%;font-size:14px;margin:12px 0}
th,td{border-bottom:1px solid var(--outline);padding:8px;text-align:left;vertical-align:top}
blockquote{margin:12px 0;padding:4px 16px;border-left:3px solid var(--primary-soft);color:var(--text2)}
footer{margin-top:48px;color:var(--text2);font-size:12px;font-family:var(--mono)}
/* Dua bahasa: tampilkan sesuai bahasa perangkat. Default (tanpa JS) Inggris. */
html:not([data-l="id"]) .l-id{display:none!important}
html[data-l="id"] .l-en{display:none!important}
"""

JS = """
(function(){
  var root=document.documentElement;
  // Bahasa perangkat = preferensi teratas. "in" adalah kode lama Indonesia (sebagian Android).
  function bahasa(){
    var daftar=(navigator.languages&&navigator.languages.length)?navigator.languages:[navigator.language||''];
    var utama=String(daftar[0]||'').toLowerCase().split('-')[0];
    return (utama==='id'||utama==='in')?'id':'en';
  }
  function terapkan(){
    var b=bahasa();
    if(root.getAttribute('data-l')!==b)root.setAttribute('data-l',b);
    if(root.lang!==b)root.lang=b;
  }
  terapkan();
  // Bahasa perangkat berubah saat halaman terbuka: langsung berganti tanpa muat ulang.
  window.addEventListener('languagechange',terapkan);
  // Halaman dari cache (tombol back/forward) dan tab yang kembali aktif.
  window.addEventListener('pageshow',terapkan);
  document.addEventListener('visibilitychange',function(){if(!document.hidden)terapkan();});
})();
"""


def dua_bahasa(id_html, en_html, tag="div"):
    return (f'<{tag} class="l-id" lang="id">{id_html}</{tag}>'
            f'<{tag} class="l-en" lang="en">{en_html}</{tag}>')


MEREK = (
    '<a class="merek" href="AKAR">'
    '<img class="mark-terang" src="AKARassets/mark.svg" alt="">'
    '<img class="mark-gelap" src="AKARassets/mark-dark.svg" alt="">'
    '<b>runee.fun</b></a>'
)


def halaman(judul, isi, akar="", head_extra=""):
    merek = MEREK.replace("AKAR", akar or "./")
    css = CSS.replace("AKAR", akar or "./")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(judul)}</title>
<meta name="color-scheme" content="light dark">
<meta name="theme-color" media="(prefers-color-scheme: light)" content="#FFFFFF">
<meta name="theme-color" media="(prefers-color-scheme: dark)" content="#121417">
<meta property="og:title" content="{html.escape(judul)}">
<meta property="og:type" content="website">
<meta property="og:image" content="https://runee.fun/assets/icon-512.png">
<meta name="twitter:card" content="summary">
<style>{css}</style>
<link rel="icon" type="image/svg+xml" href="{akar or './'}assets/mark.svg">
<link rel="icon" type="image/png" sizes="512x512" href="{akar or './'}assets/icon-512.png">
<link rel="apple-touch-icon" href="{akar or './'}assets/icon-512.png">
<script>{JS}</script>
{head_extra}
</head>
<body>
<main>
{merek}
{isi}
<footer>runee.fun</footer>
</main>
</body>
</html>
"""


def bangun_halaman_app(app, out_dir):
    slug = app["slug"]
    rel = app["rilis"]
    nama = app["nama"]
    tombol_id = f'<a class="tombol" href="{html.escape(app["apk"])}">Unduh APK</a>'
    tombol_en = f'<a class="tombol" href="{html.escape(app["apk"])}">Download APK</a>'
    versi = html.escape(rel.get("tag_name", ""))
    waktu_id = format_rilis(rel.get("published_at"), "id")
    waktu_en = format_rilis(rel.get("published_at"), "en")
    sep_id = f" · {waktu_id}" if waktu_id else ""
    sep_en = f" · {waktu_en}" if waktu_en else ""
    kepala = (
        '<div class="kepala">'
        f'<img src="ikon.png" alt="">'
        f'<div><h1>{html.escape(nama["id"] or nama["en"])}</h1>'
        f'<p class="ringkas">{dua_bahasa(html.escape(app["ringkas"]["id"]), html.escape(app["ringkas"]["en"]), "span")}</p></div>'
        "</div>"
    )
    unduh = (
        f'<p>{dua_bahasa(tombol_id, tombol_en, "span")}</p>'
        f'<p class="ringkas">{dua_bahasa(f"Versi {versi}{sep_id}", f"Version {versi}{sep_en}", "span")}</p>'
    )
    demo = ""
    if app.get("punya_screenshot"):
        demo = (
            '<section class="tampilan">'
            f'<h2>{dua_bahasa("Tampilan aplikasi", "App preview", "span")}</h2>'
            f'<figure>{svg_beranotasi(nama["en"], app.get("katalog", []))}</figure>'
            "</section>"
        )
    panduan = (
        '<div class="panduan">'
        f'{dua_bahasa(app["panduan"]["id"], app["panduan"]["en"])}'
        "</div>"
    )
    isi = kepala + unduh + demo + panduan + (
        f'<p><a href="../">{dua_bahasa("Semua aplikasi", "All apps", "span")}</a></p>'
    )
    judul = f'{app["nama"]["en"]} — runee.fun'
    (out_dir / slug).mkdir(parents=True, exist_ok=True)
    (out_dir / slug / "index.html").write_text(halaman(judul, isi, akar="../"), encoding="utf-8")
    if app.get("ikon_bytes"):
        (out_dir / slug / "ikon.png").write_bytes(app["ikon_bytes"])
    # Alamat lama <slug>.html tetap berfungsi lewat redirect.
    (out_dir / f"{slug}.html").write_text(
        '<!doctype html><meta charset="utf-8">'
        f'<meta http-equiv="refresh" content="0; url=./{slug}/">'
        f'<link rel="canonical" href="./{slug}/">'
        f'<a href="./{slug}/">{html.escape(nama["en"])}</a>',
        encoding="utf-8",
    )


def bangun_index(apps, out_dir):
    kartu = []
    for app in apps:
        ikon = f'<img src="{app["slug"]}/ikon.png" alt="">' if app.get("ikon_bytes") else ""
        kartu.append(
            f'<a class="kartu" href="{app["slug"]}/">{ikon}<div>'
            f'<strong>{html.escape(app["nama"]["en"])}</strong>'
            f'<span>{dua_bahasa(html.escape(app["ringkas"]["id"]), html.escape(app["ringkas"]["en"]), "span")}</span>'
            "</div></a>"
        )
    if not kartu:
        kartu.append(f'<p class="ringkas">{dua_bahasa("Belum ada aplikasi.", "No apps yet.", "span")}</p>')
    isi = (
        '<div class="kepala"><div><h1>runee.fun</h1>'
        f'<p class="ringkas">{dua_bahasa("Aplikasi kecil, untuk satu tujuan.", "Small apps, one purpose each.", "span")}</p></div></div>'
        + "".join(kartu)
        + f'<p class="ringkas">{dua_bahasa("Kebijakan privasi: ", "Privacy policy: ", "span")}'
        '<a href="privacy.html">privacy.html</a></p>'
    )
    (out_dir / "index.html").write_text(halaman("runee.fun", isi, akar=""), encoding="utf-8")


def kumpulkan(client, owner, repo, cfg):
    rilis = ambil_json(client, f"{API}/repos/{owner}/{repo}/releases/latest")
    if rilis is None:
        return None, "tanpa rilis"
    apk, harapan = cari_apk(rilis, repo, cfg)
    if not apk:
        return None, f"aset {harapan} tidak ada di rilis {rilis.get('tag_name')}"

    docs = {}
    for lang in ("id", "en"):
        b = ambil_isi(client, owner, repo, f"docs/panduan.{lang}.md")
        if b is None:
            return None, f"docs/panduan.{lang}.md tidak ada"
        docs[lang] = b.decode("utf-8")

    for lang in ("id", "en"):
        periksa_istilah(repo, lang, docs[lang])
        periksa_panjang(repo, lang, docs[lang])
    for path_rel in ("preview/src/data/guideCatalog.ts", "preview/src/components/GuideView.tsx"):
        guide_b = ambil_isi(client, owner, repo, path_rel)
        if guide_b is not None:
            periksa_istilah(repo, path_rel, guide_b.decode("utf-8"))

    meta_id, isi_id = pisah_front_matter(docs["id"])
    meta_en, isi_en = pisah_front_matter(docs["en"])
    ikon_rel = meta_id.get("ikon") or meta_en.get("ikon")
    ikon_bytes = None
    if ikon_rel:
        jalur = posixpath.normpath(posixpath.join("docs", ikon_rel))
        ikon_bytes = ambil_isi(client, owner, repo, jalur)

    def ambil_meta(kunci, default):
        return {
            "id": meta_id.get(kunci, default),
            "en": meta_en.get(kunci, default),
        }

    return {
        "slug": repo.lower(),
        "nama": {"id": meta_id.get("nama", repo), "en": meta_en.get("nama", repo)},
        "ringkas": ambil_meta("ringkas", ""),
        "urutan": int(meta_id.get("urutan", meta_en.get("urutan", 100)) or 100),
        "panduan": {"id": render_md(isi_id), "en": render_md(isi_en)},
        "apk": apk,
        "rilis": rilis,
        "ikon_bytes": ikon_bytes,
    }, "ok"


def svg_beranotasi(nama, items):
    """Screenshot dengan penjelasan langsung di gambar: panah + label katalog.

    Label katalog diletakkan bergantian kiri/kanan dengan panah menunjuk ke
    badan screenshot. Tanpa JS/klik.
    """
    label = items[:6] or ["Tampilan utama"]
    tinggi = 900
    bagian = [
        f'<svg viewBox="0 0 720 {tinggi}" role="img" '
        f'aria-label="Screenshot {html.escape(nama)}">',
        '<defs><marker id="panah" markerWidth="8" markerHeight="8" refX="7" refY="4" '
        'orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#E11D48"/></marker></defs>',
        '<image href="screenshot.png" x="180" y="20" width="360" height="800" '
        'preserveAspectRatio="xMidYMin slice"/>',
    ]
    for i, teks in enumerate(label):
        y = 110 + i * 130
        kiri = i % 2 == 0
        x_label = 8 if kiri else 712
        anchor = "start" if kiri else "end"
        x_panah = 176 if kiri else 544
        x_mulai = 150 if kiri else 570
        bagian.append(
            f'<line x1="{x_mulai}" y1="{y}" x2="{x_panah}" y2="{y}" '
            f'stroke="#E11D48" stroke-width="4" marker-end="url(#panah)"/>'
            f'<text x="{x_label}" y="{y - 10}" text-anchor="{anchor}" '
            f'font-size="21" font-weight="600" fill="currentColor">'
            f'{html.escape(str(teks)[:26])}</text>')
    bagian.append("</svg>")
    return "".join(bagian)


def ambil_screenshot(client, owner, repo, out_slug_dir: Path) -> bool:
    """Ambil screenshot emulator + katalog dari cabang preview-dist repo aplikasi."""
    shot = ambil_isi(client, owner, repo, "screenshot.png", ref="preview-dist")
    if not shot:
        return False
    katalog_b = ambil_isi(client, owner, repo, "catalog.json", ref="preview-dist")
    items = []
    if katalog_b:
        try:
            items = json.loads(katalog_b.decode("utf-8")).get("items", [])
        except (ValueError, UnicodeDecodeError):
            items = []
    out_slug_dir.mkdir(parents=True, exist_ok=True)
    (out_slug_dir / "screenshot.png").write_bytes(shot)
    (out_slug_dir / "katalog.json").write_text(
        json.dumps({"items": items}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return True


def bangun(out_dir: Path, skip_demo: bool = False):
    cfg = json.loads((ROOT / "apps.json").read_text(encoding="utf-8"))
    owner = cfg["owner"]
    apps = []
    out_dir.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=60, follow_redirects=True, headers=gh_headers()) as client:
        for repo in cfg["repos"]:
            app, status = kumpulkan(client, owner, repo, cfg)
            if app is None:
                print(f"LEWAT  {repo}: {status}")
                continue
            print(f"OK     {repo}: {app['rilis'].get('tag_name')} -> /{app['slug']}/")
            app["punya_screenshot"] = False
            app["katalog"] = []
            if not skip_demo and ambil_screenshot(client, owner, repo, out_dir / app["slug"]):
                app["punya_screenshot"] = True
                katalog_path = out_dir / app["slug"] / "katalog.json"
                app["katalog"] = json.loads(katalog_path.read_text(encoding="utf-8")).get("items", [])
            apps.append(app)

    if not apps:
        return apps  # jangan menimpa situs bila tidak ada aplikasi
    apps.sort(key=lambda a: (a["urutan"], a["slug"]))
    for app in apps:
        bangun_halaman_app(app, out_dir)
    bangun_index(apps, out_dir)

    # Berkas statis publik minimal untuk situs.
    assets = out_dir / "assets"
    (assets / "fonts").mkdir(parents=True, exist_ok=True)
    for f in ("geist_regular.ttf", "geist_medium.ttf", "geist_mono_regular.ttf"):
        salin(ROOT / "assets" / "fonts" / f, assets / "fonts" / f)
    for f in ("mark.svg", "mark-dark.svg", "icon-512.png"):
        salin(ROOT / "assets" / f, assets / f)
    for berkas in ("privacy.html", "CNAME"):
        src = ROOT / berkas
        if src.exists():
            salin(src, out_dir / berkas)
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")
    return apps


def cek(out_dir: Path, apps):
    galat = []
    wajib = ["index.html", "privacy.html", "CNAME", ".nojekyll", "autosync.html",
             "assets/mark.svg", "assets/mark-dark.svg", "assets/icon-512.png",
             "assets/fonts/geist_regular.ttf", "assets/fonts/geist_mono_regular.ttf"]
    for app in apps:
        wajib += [f"{app['slug']}/index.html"]
        if app.get("ikon_bytes"):
            wajib += [f"{app['slug']}/ikon.png"]
        if app.get("punya_screenshot"):
            wajib += [f"{app['slug']}/screenshot.png"]
    for berkas in wajib:
        if not (out_dir / berkas).exists():
            galat.append(f"hilang: {berkas}")
    for app in apps:
        teks = (out_dir / app["slug"] / "index.html").read_text(encoding="utf-8")
        if app["apk"] not in teks:
            galat.append(f"tautan APK tidak ada di {app['slug']}")
        if "<script" not in teks or "data-l" not in teks:
            galat.append(f"skrip bahasa tidak ada di {app['slug']}")
        if app.get("punya_screenshot") and ("screenshot.png" not in teks or "marker-end" not in teks):
            galat.append(f"screenshot beranotasi tidak ada di {app['slug']}")
    if galat:
        print("GAGAL CEK:")
        for g in galat:
            print("  -", g)
        return False
    print("CEK OK:", ", ".join(wajib))
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cek", action="store_true", help="bangun ke folder sementara lalu cek")
    ap.add_argument("--keluar", help="folder keluaran (default: root repo)")
    ap.add_argument("--tanpa-demo", action="store_true", help="lewati pengambilan screenshot preview")
    args = ap.parse_args()

    if args.cek:
        tmp = Path(tempfile.mkdtemp(prefix="runee-situs-"))
        apps = bangun(tmp, skip_demo=args.tanpa_demo)
        ok = cek(tmp, apps)
        print("Keluaran:", tmp)
        sys.exit(0 if ok else 1)

    out = Path(args.keluar) if args.keluar else ROOT
    apps = bangun(out, skip_demo=args.tanpa_demo)
    if not apps:
        print("GAGAL: tidak ada aplikasi yang punya rilis; situs tidak diubah.")
        sys.exit(1)
    print(f"Selesai: {len(apps)} aplikasi di {out}")


if __name__ == "__main__":
    main()
