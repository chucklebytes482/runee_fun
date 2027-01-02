#!/usr/bin/env python3
"""Bangun situs runee.fun dari repo aplikasi di GitHub.

Untuk tiap repo di apps.json:
- ambil GitHub Release terbaru; tanpa release -> dilewati (tidak tampil).
- ambil docs/panduan.id.md dan docs/panduan.en.md dari branch main.
- tulis <slug>/index.html berisi panduan teks Markdown saja tanpa gambar, dan <slug>.html (redirect).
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


def _slug_heading(value, separator, prefix=""):
    slug = re.sub(r"[^a-z0-9]+", separator, value.lower()).strip(separator)
    slug = slug or "bagian"
    return f"{prefix}{slug}" if prefix else slug


def render_md_dan_toc(teks, prefix=""):
    """Render Markdown teks saja tanpa gambar, beserta HTML Daftar isi (h2/h3)."""
    teks = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", teks)
    md = markdown.Markdown(
        extensions=["tables", "fenced_code", "sane_lists", "toc"],
        extension_configs={
            "toc": {
                "permalink": "#",
                "permalink_class": "anchor",
                "permalink_title": "",
                "toc_depth": "2-3",
                "slugify": lambda val, sep: _slug_heading(val, sep, prefix),
            }
        },
    )
    html_md = md.convert(teks)
    html_md = re.sub(r"<img[^>]*>", "", html_md)
    # Bungkus tabel agar bisa digeser horizontal di layar HP.
    html_md = re.sub(r"(<table\b.*?</table>)", r'<div class="tabel-wrap">\1</div>', html_md, flags=re.S)
    jumlah_item = len(re.findall(r"<a\b", md.toc))
    toc_html = md.toc if jumlah_item >= 2 else ""
    return html_md, toc_html


def render_md(teks, prefix=""):
    html_md, _ = render_md_dan_toc(teks, prefix=prefix)
    return html_md


def cari_apk(rilis, repo, cfg):
    """Cari aset APK rilis. Nama `apk_nama` (stddev/09-situs.md §2), mis.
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

# Istilah teknis yang dilarang di panduan pengguna (stddev/09-situs.md §8).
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


MAKS_BARIS_PANDUAN = 200
EMAIL_KONTAK = "abdulkarim94786@gmail.com"


def periksa_panjang(repo, bahasa, teks):
    """Panduan ringkas sampai panjang menengah: gagal bila melebihi MAKS_BARIS_PANDUAN baris."""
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


# Token dari plan/brand/tokens.json (netral monokrom, Geist + Geist Mono).
CSS = """
@font-face{font-family:Geist;font-weight:400;src:url(AKARassets/fonts/geist_regular.ttf) format("truetype");font-display:swap}
@font-face{font-family:Geist;font-weight:500;src:url(AKARassets/fonts/geist_medium.ttf) format("truetype");font-display:swap}
@font-face{font-family:"Geist Mono";font-weight:400;src:url(AKARassets/fonts/geist_mono_regular.ttf) format("truetype");font-display:swap}
:root{--primary:#111827;--primary-soft:#6B7280;--on-primary:#FFFFFF;--bg:#FFFFFF;
--surface:#FAFAFA;--surface-v:#F4F4F5;--outline:#E5E7EB;--text:#111827;--text2:#52525B;
--header-bg:rgba(255,255,255,.86);
--sans:Geist,Inter,system-ui,sans-serif;--mono:"Geist Mono",ui-monospace,monospace}
@media (prefers-color-scheme:dark){:root{--primary:#F3F4F6;--primary-soft:#9CA3AF;
--on-primary:#121417;--bg:#121417;--surface:#181B20;--surface-v:#22262C;
--outline:#272A30;--text:#F3F4F6;--text2:#9CA3AF;--header-bg:rgba(18,20,23,.86)}}
*{box-sizing:border-box}
html{background:var(--bg);scroll-behavior:smooth}
body{margin:0;font-family:var(--sans);color:var(--text);line-height:1.65;font-size:15px;-webkit-font-smoothing:antialiased}
a{color:var(--text);text-decoration:underline;text-underline-offset:3px;text-decoration-color:var(--primary-soft)}
a:hover{text-decoration-color:var(--text)}
.topbar{position:sticky;top:0;z-index:20;background:var(--header-bg);backdrop-filter:blur(12px);
-webkit-backdrop-filter:blur(12px);border-bottom:1px solid var(--outline)}
.topbar-inner{max-width:1080px;margin:0 auto;padding:12px 20px;display:flex;align-items:center;
justify-content:space-between;gap:16px}
.merek{display:flex;align-items:center;gap:12px;min-width:0}
.merek-mark{flex:0 0 auto;width:32px;height:32px;display:block}
.merek-teks{display:flex;flex-direction:column;line-height:1.25;min-width:0}
.merek-nama{font-weight:500;font-size:17px;letter-spacing:-.02em;text-decoration:none;color:var(--text)}
.merek-nama:hover{text-decoration:underline}
.merek-by{font-family:var(--mono);font-size:11px;color:var(--text2);text-decoration:none;
overflow-wrap:anywhere;white-space:normal}
.merek-by:hover{color:var(--text);text-decoration:underline}
.nav{display:flex;align-items:center;gap:16px;flex:0 0 auto}
.nav a{font-size:13px;color:var(--text2);text-decoration:none;white-space:nowrap}
.nav a:hover{color:var(--text)}
main{max-width:1080px;margin:0 auto;padding:32px 20px 64px}
.hero{padding:20px 0 28px;border-bottom:1px solid var(--outline);margin-bottom:28px}
.hero h1{font-size:34px;font-weight:500;line-height:1.2;margin:0 0 8px;letter-spacing:-.03em}
.hero p{color:var(--text2);font-size:16px;margin:0;max-width:600px}
.grid{display:grid;grid-template-columns:1fr;gap:12px}
@media (min-width:700px){.grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}}
.kartu{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;padding:18px 20px;
background:var(--surface);border:1px solid var(--outline);border-radius:12px;
color:var(--text);text-decoration:none;transition:border-color .15s,background .15s}
.kartu:hover{border-color:var(--primary-soft);background:var(--surface-v)}
.kartu strong{display:block;font-weight:500;font-size:16px;margin-bottom:4px;letter-spacing:-.01em}
.kartu span{color:var(--text2);font-size:14px;display:block;line-height:1.5}
.kartu .panah{color:var(--text2);font-size:18px;flex:0 0 auto;line-height:1.2}
.breadcrumb{font-size:13px;color:var(--text2);margin:0 0 20px}
.breadcrumb a{color:var(--text2);text-decoration:none}
.breadcrumb a:hover{color:var(--text);text-decoration:underline}
.app-header{padding:24px;background:var(--surface);border:1px solid var(--outline);
border-radius:14px;margin-bottom:28px;display:flex;flex-direction:column;gap:16px}
@media (min-width:700px){.app-header{flex-direction:row;align-items:center;justify-content:space-between}}
.app-header h1{font-size:28px;font-weight:500;line-height:1.25;margin:0 0 6px;letter-spacing:-.02em}
.app-header .ringkas{margin:0;color:var(--text2);max-width:600px}
.app-aksi{display:flex;flex-direction:column;gap:8px;align-items:flex-start;flex:0 0 auto}
@media (min-width:700px){.app-aksi{align-items:flex-end;text-align:right}}
.versi{font-family:var(--mono);font-size:12px;color:var(--text2);margin:0}
.tombol{display:inline-flex;align-items:center;justify-content:center;background:var(--primary);
color:var(--on-primary);padding:10px 20px;border-radius:10px;font-weight:500;font-size:14px;
text-decoration:none;white-space:nowrap}
.tombol:hover{opacity:.9;text-decoration:none}
.tombol.sekunder{background:var(--surface-v);color:var(--text);border:1px solid var(--outline)}
.layout-doc{display:block}
.toc-desktop{display:none}
.toc-mobile{margin:0 0 24px;border:1px solid var(--outline);border-radius:12px;background:var(--surface)}
.toc-mobile summary{padding:12px 16px;font-weight:500;font-size:14px;cursor:pointer;list-style:none}
.toc-mobile summary::-webkit-details-marker{display:none}
.toc-mobile summary::after{content:"▾";float:right;color:var(--text2)}
.toc-mobile[open] summary::after{content:"▴"}
.toc-mobile .toc{padding:0 16px 14px;border-top:1px solid var(--outline)}
@media (min-width:960px){
  .layout-doc.ada-toc{display:grid;grid-template-columns:minmax(0,1fr) 240px;gap:40px;align-items:start}
  .toc-mobile{display:none}
  .toc-desktop{display:block;position:sticky;top:84px;max-height:calc(100vh - 104px);overflow:auto;
    padding-left:16px;border-left:1px solid var(--outline)}
}
.toc-judul{font-size:11px;font-weight:500;text-transform:uppercase;letter-spacing:.08em;
color:var(--text2);margin:0 0 10px}
.toc ul{list-style:none;margin:0;padding:0}
.toc ul ul{padding-left:12px;margin-top:4px}
.toc li{margin:5px 0;line-height:1.4}
.toc a{font-size:13px;color:var(--text2);text-decoration:none;display:block;padding:2px 0;
border-left:2px solid transparent;padding-left:8px;margin-left:-9px}
.toc a:hover{color:var(--text)}
.toc a.aktif{color:var(--text);font-weight:500;border-left-color:var(--primary)}
.panduan{min-width:0}
.panduan h2{font-size:21px;font-weight:500;margin:32px 0 10px;padding-bottom:6px;
border-bottom:1px solid var(--outline);letter-spacing:-.01em;scroll-margin-top:84px}
.panduan h2:first-child{margin-top:0}
.panduan h3{font-size:16px;font-weight:500;margin:22px 0 8px;scroll-margin-top:84px}
.panduan .anchor{margin-left:6px;font-weight:400;color:var(--text2);text-decoration:none;
opacity:0;font-size:.85em;transition:opacity .12s}
.panduan h2:hover .anchor,.panduan h3:hover .anchor,.panduan .anchor:focus{opacity:1}
.panduan p{margin:12px 0}
.panduan ul,.panduan ol{margin:12px 0;padding-left:22px}
.panduan li{margin:6px 0}
.panduan li>p{margin:6px 0}
.panduan hr{border:0;border-top:1px solid var(--outline);margin:24px 0}
.panduan a{overflow-wrap:anywhere}
pre,code{font-family:var(--mono);font-size:13px}
pre{background:var(--surface-v);border:1px solid var(--outline);border-radius:10px;padding:14px;overflow:auto}
code{background:var(--surface-v);padding:1px 5px;border-radius:5px}
pre code{background:none;padding:0;border-radius:0}
.tabel-wrap{width:100%;overflow-x:auto;margin:14px 0}
table{border-collapse:collapse;width:100%;font-size:14px;min-width:420px}
th,td{border-bottom:1px solid var(--outline);padding:10px 8px;text-align:left;vertical-align:top}
th{font-weight:500;color:var(--text2);font-size:12px;text-transform:uppercase;letter-spacing:.04em}
blockquote{margin:14px 0;padding:8px 16px;background:var(--surface);border-left:3px solid var(--primary-soft);
border-radius:0 8px 8px 0;color:var(--text2)}
.doc-bawah{margin-top:36px;padding-top:18px;border-top:1px solid var(--outline);
display:flex;justify-content:space-between;gap:16px;font-size:13px;color:var(--text2)}
.doc-bawah a{color:var(--text2);text-decoration:none}
.doc-bawah a:hover{color:var(--text);text-decoration:underline}
footer{border-top:1px solid var(--outline);margin-top:48px}
.footer-inner{max-width:1080px;margin:0 auto;padding:24px 20px 36px;display:flex;flex-wrap:wrap;
align-items:center;justify-content:space-between;gap:16px;font-size:12px;color:var(--text2)}
.footer-inner a{color:var(--text2);text-decoration:none}
.footer-inner a:hover{color:var(--text);text-decoration:underline}
.footer-links{display:flex;gap:16px;font-family:var(--mono)}
.ringkas{color:var(--text2);margin:4px 0 0}
@media (max-width:520px){
  .topbar-inner{padding:10px 16px}
  .merek-mark{width:28px;height:28px}
  .merek-nama{font-size:16px}
  .merek-by{font-size:10px}
  .nav{gap:10px}
  .nav a{font-size:12px}
}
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
  window.addEventListener('languagechange',terapkan);
  window.addEventListener('pageshow',terapkan);
  document.addEventListener('visibilitychange',function(){if(!document.hidden)terapkan();});
  // Scroll spy Daftar isi (aktif pada bahasa yang sedang tampil).
  function pasangScrollSpy(){
    var links=[].slice.call(document.querySelectorAll('.toc-desktop a[href^="#"]'));
    if(!links.length)return;
    function update(){
      var b=root.getAttribute('data-l')||'en';
      var panel=document.querySelector('.toc-desktop .l-'+b);
      if(!panel)return;
      var items=[].slice.call(panel.querySelectorAll('a[href^="#"]'));
      var y=window.scrollY+110;
      var aktif=null;
      for(var i=0;i<items.length;i++){
        var id=items[i].getAttribute('href').slice(1);
        var el=document.getElementById(id);
        if(el&&el.offsetTop<=y)aktif=items[i];
      }
      if(!aktif&&items.length)aktif=items[0];
      items.forEach(function(a){a.classList.toggle('aktif',a===aktif);});
    }
    window.addEventListener('scroll',update,{passive:true});
    window.addEventListener('languagechange',update);
    update();
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',pasangScrollSpy);
  else pasangScrollSpy();
})();
"""


def dua_bahasa(id_html, en_html, tag="div"):
    return (f'<{tag} class="l-id" lang="id">{id_html}</{tag}>'
            f'<{tag} class="l-en" lang="en">{en_html}</{tag}>')


MARK_SVG = (
    '<svg class="merek-mark" viewBox="0 0 1024 1024" aria-hidden="true">'
    '<rect x="210" y="210" width="372" height="372" rx="66" fill="none" stroke="var(--primary)" stroke-width="92"/>'
    '<rect x="442" y="442" width="372" height="372" rx="66" fill="none" stroke="var(--primary-soft)" stroke-width="92"/>'
    '</svg>'
)


def blok_merek(akar, pakai_mark=True):
    mark = MARK_SVG if pakai_mark else ""
    return (
        f'<div class="merek">{mark}'
        '<div class="merek-teks">'
        f'<a class="merek-nama" href="{akar}">runee.fun</a>'
        f'<a class="merek-by" href="mailto:{EMAIL_KONTAK}">by {EMAIL_KONTAK}</a>'
        '</div></div>'
    )


def halaman(judul, isi, akar="", head_extra=""):
    akar_url = akar or "./"
    header = (
        '<header class="topbar"><div class="topbar-inner">'
        f'{blok_merek(akar_url, pakai_mark=True)}'
        '<nav class="nav">'
        f'<a href="{akar_url}">{dua_bahasa("Aplikasi", "Apps", "span")}</a>'
        f'<a href="{akar_url}privacy.html">{dua_bahasa("Privasi", "Privacy", "span")}</a>'
        '</nav></div></header>'
    )
    footer = (
        '<footer><div class="footer-inner">'
        f'{blok_merek(akar_url, pakai_mark=False)}'
        '<div class="footer-links">'
        f'<a href="{akar_url}">{dua_bahasa("Beranda", "Home", "span")}</a>'
        f'<a href="{akar_url}privacy.html">{dua_bahasa("Privasi", "Privacy", "span")}</a>'
        '</div></div></footer>'
    )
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
<meta name="twitter:card" content="summary">
<style>{CSS.replace("AKAR", akar_url)}</style>
<script>{JS}</script>
{head_extra}
</head>
<body>
{header}
<main id="atas">
{isi}
</main>
{footer}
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
    toc_id = (app.get("toc") or {}).get("id", "")
    toc_en = (app.get("toc") or {}).get("en", "")
    ada_toc = bool(toc_id or toc_en)
    breadcrumb = f'<p class="breadcrumb"><a href="../">← {dua_bahasa("Semua aplikasi", "All apps", "span")}</a></p>'
    kepala = (
        '<section class="app-header">'
        f'<div><h1>{html.escape(nama["id"] or nama["en"])}</h1>'
        f'<p class="ringkas">{dua_bahasa(html.escape(app["ringkas"]["id"]), html.escape(app["ringkas"]["en"]), "span")}</p></div>'
        '<div class="app-aksi">'
        f'{dua_bahasa(tombol_id, tombol_en, "span")}'
        f'<p class="versi">{dua_bahasa(f"Versi {versi}{sep_id}", f"Version {versi}{sep_en}", "span")}</p>'
        '</div></section>'
    )
    toc_mobile = ""
    toc_desktop = ""
    if ada_toc:
        toc_id_box = f'<div class="toc">{toc_id}</div>' if toc_id else ""
        toc_en_box = f'<div class="toc">{toc_en}</div>' if toc_en else ""
        toc_mobile = (
            '<details class="toc-mobile">'
            f'<summary>{dua_bahasa("Daftar isi", "Contents", "span")}</summary>'
            f'{dua_bahasa(toc_id_box, toc_en_box)}'
            '</details>'
        )
        toc_desktop = (
            '<aside class="toc-desktop" aria-label="Table of contents">'
            f'<p class="toc-judul">{dua_bahasa("Daftar isi", "Contents", "span")}</p>'
            f'{dua_bahasa(toc_id_box, toc_en_box)}'
            '</aside>'
        )
    kelas_layout = "layout-doc ada-toc" if ada_toc else "layout-doc"
    panduan = (
        f'<div class="{kelas_layout}">'
        '<div class="panduan">'
        f'{toc_mobile}'
        f'{dua_bahasa(app["panduan"]["id"], app["panduan"]["en"])}'
        '</div>'
        f'{toc_desktop}'
        '</div>'
    )
    bawah = (
        '<div class="doc-bawah">'
        f'<a href="../">← {dua_bahasa("Semua aplikasi", "All apps", "span")}</a>'
        f'<a href="#atas">↑ {dua_bahasa("Kembali ke atas", "Back to top", "span")}</a>'
        '</div>'
    )
    isi = breadcrumb + kepala + panduan + bawah
    judul = f'{app["nama"]["en"]} — runee.fun'
    (out_dir / slug).mkdir(parents=True, exist_ok=True)
    (out_dir / slug / "index.html").write_text(halaman(judul, isi, akar="../"), encoding="utf-8")
    for usang in ("katalog.json", "screenshot.png", "ikon.png"):
        (out_dir / slug / usang).unlink(missing_ok=True)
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
        kartu.append(
            f'<a class="kartu" href="{app["slug"]}/"><div>'
            f'<strong>{html.escape(app["nama"]["en"])}</strong>'
            f'<span>{dua_bahasa(html.escape(app["ringkas"]["id"]), html.escape(app["ringkas"]["en"]), "span")}</span>'
            '</div><span class="panah" aria-hidden="true">→</span></a>'
        )
    if not kartu:
        kartu.append(f'<p class="ringkas">{dua_bahasa("Belum ada aplikasi.", "No apps yet.", "span")}</p>')
    isi = (
        '<section class="hero"><h1>runee.fun</h1>'
        f'<p>{dua_bahasa("Aplikasi kecil, untuk satu tujuan.", "Small apps, one purpose each.", "span")}</p></section>'
        f'<section class="grid">{"".join(kartu)}</section>'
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
    meta_id, isi_id = pisah_front_matter(docs["id"])
    meta_en, isi_en = pisah_front_matter(docs["en"])
    def ambil_meta(kunci, default):
        return {
            "id": meta_id.get(kunci, default),
            "en": meta_en.get(kunci, default),
        }

    panduan_id, toc_id = render_md_dan_toc(isi_id, prefix="id-")
    panduan_en, toc_en = render_md_dan_toc(isi_en, prefix="en-")
    return {
        "slug": repo.lower(),
        "repo_full": f"{owner}/{repo}",
        "nama": {"id": meta_id.get("nama", repo), "en": meta_en.get("nama", repo)},
        "ringkas": ambil_meta("ringkas", ""),
        "urutan": int(meta_id.get("urutan", meta_en.get("urutan", 100)) or 100),
        "panduan": {"id": panduan_id, "en": panduan_en},
        "toc": {"id": toc_id, "en": toc_en},
        "apk": apk,
        "rilis": rilis,
    }, "ok"


def bangun(out_dir: Path):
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
    for berkas in ("privacy.html", "CNAME"):
        src = ROOT / berkas
        if src.exists():
            salin(src, out_dir / berkas)
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")
    return apps


def cek(out_dir: Path, apps):
    galat = []
    wajib = ["index.html", "privacy.html", "CNAME", ".nojekyll", "autosync.html",
             "assets/fonts/geist_regular.ttf", "assets/fonts/geist_mono_regular.ttf"]
    for app in apps:
        wajib += [f"{app['slug']}/index.html"]
    for berkas in wajib:
        if not (out_dir / berkas).exists():
            galat.append(f"hilang: {berkas}")
    for app in apps:
        teks = (out_dir / app["slug"] / "index.html").read_text(encoding="utf-8")
        if app["apk"] not in teks:
            galat.append(f"tautan APK tidak ada di {app['slug']}")
        if "<script" not in teks or "data-l" not in teks:
            galat.append(f"skrip bahasa tidak ada di {app['slug']}")
        if 'class="katalog"' in teks or "data-salin=" in teks or "screenshot.png" in teks or "<img" in teks:
            galat.append(f"bagian non-panduan masih ada di {app['slug']}")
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
    args = ap.parse_args()

    if args.cek:
        tmp = Path(tempfile.mkdtemp(prefix="runee-situs-"))
        apps = bangun(tmp)
        ok = cek(tmp, apps)
        print("Keluaran:", tmp)
        sys.exit(0 if ok else 1)

    out = Path(args.keluar) if args.keluar else ROOT
    apps = bangun(out)
    if not apps:
        print("GAGAL: tidak ada aplikasi yang punya rilis; situs tidak diubah.")
        sys.exit(1)
    print(f"Selesai: {len(apps)} aplikasi di {out}")


if __name__ == "__main__":
    main()
