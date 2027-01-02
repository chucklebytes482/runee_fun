#!/usr/bin/env python3
"""Bangun situs runee.fun dari repo aplikasi di GitHub.

Desain terinspirasi sistem dokumentasi matang squidfunk/mkdocs-material (MIT),
withastro/starlight (MIT), dan fuma-nama/fumadocs (MIT):
- kaya warna (aksen Indigo→Cyan, Emerald, Sky, Amber, Violet + aksen unik per aplikasi),
- banyak ikon inline SVG (Phosphor Icons MIT + Simple Icons CC0-1.0),
- ikon launcher APK asli dari tiap repo (<slug>/icon.png),
- tata letak 3 kolom desktop (sidebar aplikasi | panduan | sticky Daftar isi)
  dan tampilan responsif mobile (<details> Daftar isi + chip navigasi aplikasi),
- 100% tanpa CDN eksternal (font lokal Geist + Geist Mono).

Pemakaian:
  python3 tools/bangun_situs.py            # bangun ke folder repo ini
  python3 tools/bangun_situs.py --cek      # bangun ke folder sementara, lalu cek
  python3 tools/bangun_situs.py --keluar DIR
Env: GH_TOKEN (opsional, menaikkan batas API).
"""
import argparse
import base64
import hashlib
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

MAKS_BARIS_PANDUAN = 600
EMAIL_KONTAK = "abdulkarim94786@gmail.com"
GITHUB_OWNER_URL = "https://github.com/chucklebytes482"

# Palet aksen per aplikasi (terang/gelap + tint lembut + gradien).
AKSEN_PRESET = {
    "autosync": ("#0D9488", "#2DD4BF", "#F0FDFA", "rgba(45,212,191,.14)", "linear-gradient(135deg,#0D9488,#0284C7)"),
    "keyboard": ("#4F46E5", "#818CF8", "#EEF2FF", "rgba(129,140,248,.14)", "linear-gradient(135deg,#4F46E5,#7C3AED)"),
    "inspect":  ("#D97706", "#FBBF24", "#FFFBEB", "rgba(251,191,36,.14)", "linear-gradient(135deg,#D97706,#EA580C)"),
}
AKSEN_CADANGAN = [
    ("#2563EB", "#60A5FA", "#EFF6FF", "rgba(96,165,250,.14)", "linear-gradient(135deg,#2563EB,#0891B2)"),
    ("#7C3AED", "#A78BFA", "#F5F3FF", "rgba(167,139,250,.14)", "linear-gradient(135deg,#7C3AED,#DB2777)"),
    ("#059669", "#34D399", "#ECFDF5", "rgba(52,211,153,.14)", "linear-gradient(135deg,#059669,#0D9488)"),
    ("#E11D48", "#FB7185", "#FFF1F2", "rgba(251,113,133,.14)", "linear-gradient(135deg,#E11D48,#D97706)"),
    ("#0284C7", "#38BDF8", "#F0F9FF", "rgba(56,189,248,.14)", "linear-gradient(135deg,#0284C7,#4F46E5)"),
]


def aksen_untuk(slug):
    if slug in AKSEN_PRESET:
        return AKSEN_PRESET[slug]
    idx = int(hashlib.sha256(slug.encode("utf-8")).hexdigest()[:4], 16) % len(AKSEN_CADANGAN)
    return AKSEN_CADANGAN[idx]


# Ikon SVG inline (gaya garis/isi Phosphor Icons MIT & logo Simple Icons CC0-1.0).
IKON = {
    "grid": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg>',
    "shield": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>',
    "download": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>',
    "mail": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/></svg>',
    "globe": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M2 12h20"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>',
    "search": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>',
    "tag": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z"/><line x1="7" y1="7" x2="7.01" y2="7"/></svg>',
    "calendar": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>',
    "sparkles": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3-1.9 5.8a2 2 0 0 1-1.3 1.3L3 12l5.8 1.9a2 2 0 0 1 1.3 1.3L12 21l1.9-5.8a2 2 0 0 1 1.3-1.3L21 12l-5.8-1.9a2 2 0 0 1-1.3-1.3L12 3z"/></svg>',
    "wrench": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/></svg>',
    "palette": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="13.5" cy="6.5" r=".5" fill="currentColor"/><circle cx="17.5" cy="10.5" r=".5" fill="currentColor"/><circle cx="8.5" cy="7.5" r=".5" fill="currentColor"/><circle cx="6.5" cy="12.5" r=".5" fill="currentColor"/><path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.93 0 1.65-.75 1.65-1.69 0-.44-.18-.84-.44-1.12-.29-.29-.44-.65-.44-1.12a1.64 1.64 0 0 1 1.67-1.67h2c3.05 0 5.55-2.5 5.55-5.55C21.97 6.01 17.46 2 12 2z"/></svg>',
    "lock": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>',
    "book": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>',
    "list": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/><line x1="3" y1="6" x2="3.01" y2="6"/><line x1="3" y1="12" x2="3.01" y2="12"/><line x1="3" y1="18" x2="3.01" y2="18"/></svg>',
    "sunmoon": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32 1.41 1.41M2 12h2m16 0h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>',
    "zap": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>',
    "arrow_right": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/></svg>',
    "arrow_left": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="19" y1="12" x2="5" y2="12"/><polyline points="12 19 5 12 12 5"/></svg>',
    "arrow_up": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/></svg>',
    "bookmark": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg>',
    "smartphone": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="2" width="14" height="20" rx="2"/><line x1="12" y1="18" x2="12.01" y2="18"/></svg>',
    "github": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 .5C5.65.5.5 5.65.5 12c0 5.08 3.29 9.39 7.86 10.91.58.11.79-.25.79-.56 0-.28-.01-1.02-.02-2-3.2.7-3.88-1.54-3.88-1.54-.52-1.33-1.28-1.69-1.28-1.69-1.04-.71.08-.7.08-.7 1.15.08 1.76 1.18 1.76 1.18 1.03 1.76 2.69 1.25 3.35.96.1-.74.4-1.25.73-1.54-2.55-.29-5.24-1.28-5.24-5.68 0-1.26.45-2.28 1.18-3.09-.12-.29-.51-1.46.11-3.05 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.77 0c2.2-1.49 3.17-1.18 3.17-1.18.62 1.59.23 2.76.11 3.05.74.81 1.18 1.83 1.18 3.09 0 4.41-2.69 5.39-5.26 5.67.41.36.78 1.06.78 2.14 0 1.54-.01 2.78-.01 3.16 0 .31.21.68.8.56A11.51 11.51 0 0 0 23.5 12C23.5 5.65 18.35.5 12 .5Z"/></svg>',
    "android": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M17.52 9.48l1.64-2.85a.5.5 0 0 0-.87-.5l-1.68 2.91a10.42 10.42 0 0 0-9.22 0L5.71 6.13a.5.5 0 0 0-.87.5l1.64 2.85A9.47 9.47 0 0 0 2 17h20a9.47 9.47 0 0 0-4.48-7.52ZM8 14.5a1 1 0 1 1 0-2 1 1 0 0 1 0 2Zm8 0a1 1 0 1 1 0-2 1 1 0 0 1 0 2Z"/></svg>',
    "gmail": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M20 4H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2Zm0 4.24-8 5-8-5V6l8 5 8-5v2.24Z"/></svg>',
    "check": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>',
    "app_fallback": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/></svg>',
}


def ico(nama, cls="ico"):
    return f'<span class="{cls}" aria-hidden="true">{IKON[nama]}</span>'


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
    isi = data.get("content", "")
    if isi:
        return base64.b64decode(isi)
    dl = data.get("download_url")
    if dl:
        r = client.get(dl, headers=gh_headers("application/octet-stream"))
        r.raise_for_status()
        return r.content
    return None


def ambil_ikon_apk(client, owner, repo):
    """Ambil ikon launcher asli APK dari repo (prioritas xxxhdpi → xxhdpi → xhdpi)."""
    kandidat = (
        "app/src/main/res/mipmap-xxxhdpi/ic_launcher.png",
        "app/src/main/res/mipmap-xxhdpi/ic_launcher.png",
        "app/src/main/res/mipmap-xhdpi/ic_launcher.png",
        "app/src/main/res/mipmap-hdpi/ic_launcher.png",
    )
    for path in kandidat:
        data = ambil_isi(client, owner, repo, path)
        if data and data.startswith(b"\x89PNG\r\n\x1a\n"):
            return data
    return None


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


def _ikon_heading(judul):
    low = judul.lower()
    if any(k in low for k in ("pasang", "install", "unduh", "download")):
        return "download", "hi-emerald"
    if any(k in low for k in ("pakai", "use", "mulai", "start", "fitur", "feature")):
        return "sparkles", "hi-indigo"
    if any(k in low for k in ("izin", "permission", "privasi", "privacy", "aman", "secur")):
        return "shield", "hi-sky"
    if any(k in low for k in ("masalah", "trouble", "galat", "error", "bantuan", "help")):
        return "wrench", "hi-amber"
    if any(k in low for k in ("tampilan", "theme", "tema", "appear", "bahasa", "lang")):
        return "palette", "hi-violet"
    return "bookmark", "hi-indigo"


def _hiasi_heading_h2(html_md):
    pola = re.compile(r'(<h2\s+id="[^"]+">)(.*?)(<a class="anchor"[^>]*>.*?</a>)(</h2>)', re.S)
    nomor = [0]
    def ganti(m):
        nomor[0] += 1
        num_str = f"{nomor[0]:02d}"
        teks_bersih = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        nama_ikon, warna = _ikon_heading(teks_bersih)
        num_badge = f'<span class="h2-num">{num_str}</span>'
        badge = f'<span class="h2-ico {warna}" aria-hidden="true">{IKON[nama_ikon]}</span>'
        return f'{m.group(1)}{num_badge}{badge}<span class="h2-txt">{m.group(2)}</span>{m.group(3)}{m.group(4)}'
    return pola.sub(ganti, html_md)


def _hiasi_toc(toc_html):
    """Ubah daftar isi h2 menjadi bernomor (01, 02, ...) dan subbab h3 berbutir."""
    if not toc_html:
        return ""
    m = re.search(r'<div class="toc">\s*<ul>(.*)</ul>\s*</div>', toc_html, re.S)
    if not m:
        return toc_html
    inner = m.group(1)
    # Pisah <li> tingkat teratas berdasarkan kedalaman <ul>.
    out = []
    pos = 0
    nomor = 0
    while pos < len(inner):
        li_start = inner.find("<li>", pos)
        if li_start == -1:
            break
        depth = 0
        i = li_start + 4
        li_end = -1
        while i < len(inner):
            if inner.startswith("<ul>", i):
                depth += 1
                i += 4
            elif inner.startswith("</ul>", i):
                depth -= 1
                i += 5
            elif inner.startswith("<li>", i):
                depth += 1
                i += 4
            elif inner.startswith("</li>", i):
                if depth == 0:
                    li_end = i
                    break
                depth -= 1
                i += 5
            else:
                i += 1
        if li_end == -1:
            break
        blok = inner[li_start + 4:li_end]
        nomor += 1
        num_str = f"{nomor:02d}"
        sub_m = re.search(r"(<a\b[^>]*>)(.*?)(</a>)", blok, re.S)
        if sub_m:
            sisa = blok[sub_m.end():]
            sisa = sisa.replace("<ul>", '<ul class="toc-sub">')
            a_open = sub_m.group(1)
            a_txt = sub_m.group(2).strip()
            a_close = sub_m.group(3)
            out.append(
                f'<li class="toc-bab">{a_open}<span class="toc-num">{num_str}</span>'
                f'<span class="toc-label">{a_txt}</span>{a_close}{sisa}</li>'
            )
        else:
            out.append(f'<li class="toc-bab">{blok}</li>')
        pos = li_end + 5
    return f'<div class="toc daftar-isi"><ol class="toc-ol">{"".join(out)}</ol></div>'


ADMONITION_META = {
    "note": ("bookmark", "adm-indigo"),
    "info": ("sparkles", "adm-sky"),
    "tip": ("check", "adm-emerald"),
    "warning": ("wrench", "adm-amber"),
    "danger": ("shield", "adm-rose"),
    "important": ("zap", "adm-violet"),
}


def _hiasi_admonition(html_md):
    pola = re.compile(r'(<div class="admonition ([\w-]+)">\s*<p class="admonition-title">)(.*?)(</p>)', re.S)
    def ganti(m):
        jenis = m.group(2).lower()
        nama_ikon, _ = ADMONITION_META.get(jenis, ("bookmark", "adm-indigo"))
        return f'{m.group(1)}<span class="adm-ico" aria-hidden="true">{IKON[nama_ikon]}</span>{m.group(3)}{m.group(4)}'
    return pola.sub(ganti, html_md)


def _warnai_status_tabel(html_md):
    """Beri pill warna otomatis pada nilai status umum di sel tabel Markdown."""
    peta = (
        ({"ya", "yes", "tersedia", "available", "aktif", "active", "didukung", "supported", "otomatis", "automatic"}, "st-ok"),
        ({"opsional", "optional", "sebagian", "partial", "terbatas", "limited"}, "st-opt"),
        ({"tidak", "no", "nonaktif", "off", "tidak perlu", "not required", "dilarang"}, "st-no"),
    )
    pola = re.compile(r"(<td>)([^<]{1,22})(</td>)")
    def ganti(m):
        nilai = m.group(2).strip()
        kunci = nilai.lower()
        for grup, kelas in peta:
            if kunci in grup:
                return f'{m.group(1)}<span class="st-pill {kelas}">{nilai}</span>{m.group(3)}'
        return m.group(0)
    return pola.sub(ganti, html_md)


def render_md_dan_toc(teks, prefix=""):
    """Render Markdown lengkap tanpa gambar (TOC bernomor, admonition, tabel otomatis)."""
    teks = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", teks)
    md = markdown.Markdown(
        extensions=["tables", "fenced_code", "sane_lists", "toc", "admonition", "attr_list", "md_in_html"],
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
    html_md = _hiasi_heading_h2(html_md)
    html_md = _hiasi_admonition(html_md)
    html_md = _warnai_status_tabel(html_md)
    # Bungkus tabel agar bisa digeser horizontal di layar HP.
    html_md = re.sub(r"(<table\b.*?</table>)", r'<div class="tabel-wrap">\1</div>', html_md, flags=re.S)
    jumlah_item = len(re.findall(r"<a\b", md.toc))
    toc_html = _hiasi_toc(md.toc) if jumlah_item >= 2 else ""
    return html_md, toc_html


def render_md(teks, prefix=""):
    html_md, _ = render_md_dan_toc(teks, prefix=prefix)
    return html_md


def cari_apk(rilis, repo, cfg):
    """Cari aset APK rilis. Nama `apk_nama` (stddev/09-situs.md §2)."""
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


def periksa_panjang(repo, bahasa, teks):
    baris = len(teks.splitlines())
    if baris > MAKS_BARIS_PANDUAN:
        raise PanduanTerlarang(
            f"{repo} docs/panduan.{bahasa}.md {baris} baris, maks {MAKS_BARIS_PANDUAN}")


def periksa_istilah(repo, bahasa, teks):
    temuan = sorted({m.group(0) for m in POLA_TERLARANG.finditer(teks)})
    if temuan:
        raise PanduanTerlarang(
            f"{repo} docs/panduan.{bahasa}.md memuat istilah terlarang: {', '.join(temuan)}")


def format_rilis(published_at, bahasa):
    if not published_at:
        return ""
    waktu = datetime.fromisoformat(published_at.replace("Z", "+00:00")).astimezone(WIB)
    if bahasa == "id":
        return f"{waktu.day} {BULAN_ID[waktu.month - 1]} {waktu.year}, {waktu:%H.%M} WIB"
    return f"{waktu.day} {BULAN_EN[waktu.month - 1]} {waktu.year}, {waktu:%H:%M} UTC+7"


# Desain kaya warna terinspirasi squidfunk/mkdocs-material + Starlight + Fumadocs.
CSS = """
@font-face{font-family:Geist;font-weight:400;src:url(AKARassets/fonts/geist_regular.ttf) format("truetype");font-display:swap}
@font-face{font-family:Geist;font-weight:500;src:url(AKARassets/fonts/geist_medium.ttf) format("truetype");font-display:swap}
@font-face{font-family:"Geist Mono";font-weight:400;src:url(AKARassets/fonts/geist_mono_regular.ttf) format("truetype");font-display:swap}
:root{
  color-scheme:dark;
  --bg:#0B1120;--surface:#111827;--surface-v:#1E293B;--outline:#1F2937;
  --text:#F8FAFC;--text2:#94A3B8;--text3:#64748B;
  --accent:#818CF8;--accent2:#22D3EE;--accent-soft:rgba(129,140,248,.16);--accent-text:#C7D2FE;
  --emerald:#34D399;--emerald-bg:rgba(52,211,153,.14);
  --sky:#38BDF8;--sky-bg:rgba(56,189,248,.14);
  --amber:#FBBF24;--amber-bg:rgba(251,191,36,.14);
  --violet:#A78BFA;--violet-bg:rgba(167,139,250,.14);
  --rose:#FB7185;--rose-bg:rgba(251,113,133,.14);
  --header-bg:rgba(11,17,32,.78);
  --grad-brand:linear-gradient(135deg,#818CF8 0%,#22D3EE 55%,#34D399 100%);
  --grad-cta:linear-gradient(135deg,#6366F1 0%,#2563EB 100%);
  --hero-mesh:none;
  --shadow-sm:0 1px 2px rgba(0,0,0,.35);
  --shadow-md:0 10px 28px -8px rgba(0,0,0,.55);
  --shadow-cta:0 8px 22px -6px rgba(99,102,241,.5);
  --sans:Geist,Inter,system-ui,-apple-system,sans-serif;--mono:"Geist Mono",ui-monospace,monospace;
}
*{box-sizing:border-box}
html{background:var(--bg);scroll-behavior:smooth}
body{margin:0;font-family:var(--sans);color:var(--text);line-height:1.65;font-size:15px;-webkit-font-smoothing:antialiased}
a{color:var(--accent);text-decoration:none}
a:hover{text-decoration:underline;text-underline-offset:3px}
.ico{display:inline-flex;align-items:center;justify-content:center;width:1em;height:1em;flex:0 0 auto}
.ico svg{width:100%;height:100%;display:block}
.accent-bar{height:3px;background:var(--grad-brand)}
.topbar{position:sticky;top:0;z-index:30;background:var(--header-bg);backdrop-filter:blur(14px);
-webkit-backdrop-filter:blur(14px);border-bottom:1px solid var(--outline)}
.topbar-inner{max-width:1280px;margin:0 auto;padding:10px 20px;display:flex;align-items:center;
justify-content:space-between;gap:16px}
.merek{display:flex;align-items:center;gap:12px;min-width:0}
.merek-mark{flex:0 0 auto;width:36px;height:36px;border-radius:10px;background:var(--grad-brand);
padding:6px;display:flex;align-items:center;justify-content:center;box-shadow:var(--shadow-sm)}
.merek-mark svg{width:100%;height:100%;display:block}
.merek-teks{display:flex;flex-direction:column;line-height:1.2;min-width:0}
.merek-nama{font-weight:500;font-size:18px;letter-spacing:-.025em;color:var(--text);
background:var(--grad-brand);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
.merek-nama:hover{opacity:.85;text-decoration:none}
.merek-by{display:inline-flex;align-items:center;gap:4px;font-family:var(--mono);font-size:11px;
color:var(--text2);text-decoration:none;overflow-wrap:anywhere}
.merek-by .ico{width:12px;height:12px;color:#EA4335}
.merek-by:hover{color:var(--accent);text-decoration:underline}
.nav{display:flex;align-items:center;gap:6px;flex:0 0 auto}
.nav a{display:inline-flex;align-items:center;gap:6px;padding:7px 11px;border-radius:9px;
font-size:13px;font-weight:500;color:var(--text2);text-decoration:none;transition:all .15s}
.nav a:hover{background:var(--surface-v);color:var(--text);text-decoration:none}
.nav a .ico{width:15px;height:15px}
.nav a.nav-gh .ico{color:var(--text)}
.nav a.nav-priv .ico{color:var(--emerald)}
.nav a.nav-apps .ico{color:var(--accent)}
main{max-width:1280px;margin:0 auto;padding:28px 20px 64px}
/* Hero Beranda */
.hero{position:relative;overflow:hidden;padding:36px 28px;border-radius:20px;border:1px solid var(--outline);
background:var(--surface);background-image:var(--hero-mesh);margin-bottom:28px;box-shadow:var(--shadow-sm)}
.hero-kicker{display:inline-flex;align-items:center;gap:7px;padding:5px 12px;border-radius:999px;
font-size:12px;font-weight:500;background:var(--accent-soft);color:var(--accent-text);
border:1px solid rgba(79,70,229,.18);margin-bottom:14px}
.hero-kicker .ico{width:14px;height:14px}
.hero h1{font-size:clamp(32px,5vw,44px);font-weight:500;line-height:1.12;margin:0 0 10px;letter-spacing:-.035em}
.hero h1 .grad{background:var(--grad-brand);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
.hero p{color:var(--text2);font-size:16px;margin:0 0 22px;max-width:620px}
.hero-chips{display:flex;flex-wrap:wrap;gap:8px}
.chip{display:inline-flex;align-items:center;gap:6px;padding:6px 12px;border-radius:999px;
font-size:12px;font-weight:500;border:1px solid var(--outline);background:var(--surface);box-shadow:var(--shadow-sm)}
.chip .ico{width:14px;height:14px}
.chip.c-emerald{background:var(--emerald-bg);color:var(--emerald);border-color:rgba(5,150,105,.22)}
.chip.c-sky{background:var(--sky-bg);color:var(--sky);border-color:rgba(2,132,199,.22)}
.chip.c-violet{background:var(--violet-bg);color:var(--violet);border-color:rgba(124,58,237,.22)}
.chip.c-amber{background:var(--amber-bg);color:var(--amber);border-color:rgba(217,119,6,.22)}
.chip.c-indigo{background:var(--accent-soft);color:var(--accent-text);border-color:rgba(79,70,229,.22)}
/* Toolbar cari beranda */
.toolbar{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;margin-bottom:18px}
.toolbar h2{display:inline-flex;align-items:center;gap:8px;font-size:18px;font-weight:500;margin:0;letter-spacing:-.01em}
.toolbar h2 .ico{width:18px;height:18px;color:var(--accent)}
.search-wrap{position:relative;flex:1 1 240px;max-width:340px}
.search-wrap .ico{position:absolute;left:12px;top:50%;transform:translateY(-50%);width:15px;height:15px;color:var(--text3);pointer-events:none}
.search-input{width:100%;padding:9px 12px 9px 36px;border-radius:10px;border:1px solid var(--outline);
background:var(--surface);color:var(--text);font:inherit;font-size:14px;outline:none;transition:border-color .15s,box-shadow .15s}
.search-input:focus{border-color:var(--accent);box-shadow:0 0 0 3px var(--accent-soft)}
/* Grid Kartu Aplikasi */
.grid{display:grid;grid-template-columns:1fr;gap:16px}
@media (min-width:720px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (min-width:1100px){.grid{grid-template-columns:repeat(3,minmax(0,1fr))}}
.kartu{position:relative;overflow:hidden;display:flex;flex-direction:column;gap:14px;padding:22px;
background:var(--surface);border:1px solid var(--outline);border-radius:16px;
color:var(--text);text-decoration:none;box-shadow:var(--shadow-sm);
transition:transform .16s ease,border-color .16s ease,box-shadow .16s ease}
.kartu::before{content:"";position:absolute;top:0;left:0;right:0;height:4px;background:var(--app-grad)}
.kartu:hover{transform:translateY(-2px);border-color:var(--app-accent);box-shadow:var(--shadow-md);text-decoration:none}
.kartu-top{display:flex;align-items:center;gap:14px}
.app-icon{width:56px;height:56px;border-radius:14px;object-fit:cover;flex:0 0 auto;
background:#FFFFFF;border:1px solid var(--outline);box-shadow:0 4px 12px -4px rgba(15,23,42,.18)}
.app-icon.fallback{display:flex;align-items:center;justify-content:center;background:var(--app-grad);color:#FFFFFF;padding:12px}
.app-icon.mini{width:26px;height:26px;border-radius:7px;box-shadow:none}
.app-icon.mini.fallback{padding:5px}
.app-icon.lg{width:76px;height:76px;border-radius:18px;box-shadow:0 10px 26px -8px rgba(15,23,42,.24)}
.app-icon.lg.fallback{padding:16px}
.kartu-meta{min-width:0;flex:1}
.kartu-meta strong{display:block;font-weight:500;font-size:18px;letter-spacing:-.015em;color:var(--text);margin-bottom:5px}
.badges{display:flex;flex-wrap:wrap;gap:6px}
.badge{display:inline-flex;align-items:center;gap:4px;padding:2px 8px;border-radius:999px;
font-family:var(--mono);font-size:11px;font-weight:400;line-height:1.5}
.badge .ico{width:11px;height:11px}
.badge.b-app{background:var(--app-soft);color:var(--app-accent)}
.badge.b-android{background:var(--emerald-bg);color:var(--emerald)}
.badge.b-sky{background:var(--sky-bg);color:var(--sky)}
.kartu-desc{margin:0;color:var(--text2);font-size:14px;line-height:1.55;flex:1}
.kartu-foot{display:flex;align-items:center;justify-content:space-between;padding-top:12px;
border-top:1px solid var(--outline);font-size:13px;font-weight:500;color:var(--app-accent)}
.kartu-foot .ico{width:15px;height:15px;transition:transform .15s}
.kartu:hover .kartu-foot .ico{transform:translateX(3px)}
.kosong-cari{display:none;padding:28px;text-align:center;border:1px dashed var(--outline);
border-radius:14px;color:var(--text2)}
/* Halaman Aplikasi: Layout 3 Kolom ala MkDocs Material / Starlight */
.docs-shell{display:block}
.sidebar-apps{display:none}
.toc-desktop{display:none}
.app-chips-mobile{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:18px}
.app-chip{display:inline-flex;align-items:center;gap:7px;padding:6px 10px 6px 6px;border-radius:999px;
border:1px solid var(--outline);background:var(--surface);color:var(--text2);font-size:13px;font-weight:500;text-decoration:none}
.app-chip.aktif{border-color:var(--app-accent);background:var(--app-soft);color:var(--app-accent)}
@media (min-width:920px){
  .docs-shell{display:grid;grid-template-columns:minmax(0,1fr) 230px;gap:32px;align-items:start}
  .toc-mobile{display:none}
  .toc-desktop{display:block;position:sticky;top:76px;max-height:calc(100vh - 96px);overflow:auto;
    padding:14px 0 14px 16px;border-left:1px solid var(--outline)}
}
@media (min-width:1180px){
  .docs-shell{grid-template-columns:230px minmax(0,1fr) 230px;gap:36px}
  .app-chips-mobile{display:none}
  .sidebar-apps{display:block;position:sticky;top:76px;max-height:calc(100vh - 96px);overflow:auto;
    padding-right:12px}
}
.side-judul{display:flex;align-items:center;gap:6px;font-size:11px;font-weight:500;text-transform:uppercase;
letter-spacing:.08em;color:var(--text3);margin:0 0 10px}
.side-judul .ico{width:13px;height:13px;color:var(--accent)}
.side-list{display:flex;flex-direction:column;gap:4px}
.side-item{display:flex;align-items:center;gap:10px;padding:8px 10px;border-radius:10px;
color:var(--text2);font-size:13.5px;font-weight:500;text-decoration:none;transition:background .12s,color .12s}
.side-item:hover{background:var(--surface-v);color:var(--text);text-decoration:none}
.side-item.aktif{background:var(--app-soft);color:var(--app-accent)}
.side-item small{display:block;font-family:var(--mono);font-size:10px;font-weight:400;color:var(--text3)}
.docs-main{min-width:0}
.breadcrumb{display:inline-flex;align-items:center;gap:6px;font-size:13px;color:var(--text2);
margin:0 0 16px;text-decoration:none}
.breadcrumb .ico{width:14px;height:14px}
.breadcrumb:hover{color:var(--accent)}
/* Hero Aplikasi */
.app-hero{position:relative;overflow:hidden;padding:24px;border-radius:18px;border:1px solid var(--outline);
background:var(--surface);box-shadow:var(--shadow-sm);margin-bottom:24px}
.app-hero::before{content:"";position:absolute;top:0;left:0;right:0;height:5px;background:var(--app-grad)}
.app-hero::after{content:"";position:absolute;inset:0;pointer-events:none;
background:radial-gradient(circle at 95% 10%,var(--app-soft),transparent 52%)}
.app-hero-row{position:relative;z-index:1;display:flex;flex-direction:column;gap:18px}
@media (min-width:680px){.app-hero-row{flex-direction:row;align-items:center;justify-content:space-between}}
.app-hero-id{display:flex;align-items:center;gap:18px;min-width:0}
.app-hero h1{font-size:28px;font-weight:500;line-height:1.2;margin:0 0 6px;letter-spacing:-.025em}
.app-hero .ringkas{margin:0 0 10px;color:var(--text2);font-size:14.5px;max-width:520px}
.app-aksi{display:flex;flex-direction:column;gap:8px;align-items:flex-start;flex:0 0 auto}
@media (min-width:680px){.app-aksi{align-items:flex-end}}
.tombol{display:inline-flex;align-items:center;justify-content:center;gap:8px;
background:var(--app-grad);color:#FFFFFF;padding:12px 22px;border-radius:12px;
font-weight:500;font-size:14px;text-decoration:none;white-space:nowrap;
box-shadow:0 8px 20px -8px rgba(15,23,42,.38);transition:transform .12s,filter .15s}
.tombol .ico{width:17px;height:17px}
.tombol:hover{transform:translateY(-1px);filter:brightness(1.06);text-decoration:none}
.versi{display:inline-flex;align-items:center;gap:5px;font-family:var(--mono);font-size:11.5px;color:var(--text2);margin:0}
.versi .ico{width:13px;height:13px;color:var(--sky)}
/* TOC */
.toc-mobile{margin:0 0 22px;border:1px solid var(--outline);border-radius:12px;background:var(--surface);box-shadow:var(--shadow-sm)}
.toc-mobile summary{display:flex;align-items:center;gap:8px;padding:12px 16px;font-weight:500;font-size:14px;cursor:pointer;list-style:none}
.toc-mobile summary .ico{width:15px;height:15px;color:var(--accent)}
.toc-mobile summary::-webkit-details-marker{display:none}
.toc-mobile summary::after{content:"▾";margin-left:auto;color:var(--text2)}
.toc-mobile[open] summary::after{content:"▴"}
.toc-mobile .toc{padding:8px 16px 14px;border-top:1px solid var(--outline)}
.toc ul{list-style:none;margin:0;padding:0}
.toc ul ul{padding-left:12px;margin-top:4px}
.toc li{margin:4px 0;line-height:1.45}
.toc a{font-size:13px;color:var(--text2);text-decoration:none;display:block;padding:3px 0 3px 10px;
border-left:2px solid transparent;margin-left:-17px;transition:color .12s,border-color .12s}
.toc-mobile .toc a{margin-left:0;border-left:0;padding-left:4px}
.toc a:hover{color:var(--text);text-decoration:none}
.toc a.aktif{color:var(--app-accent);font-weight:500;border-left-color:var(--app-accent)}
/* Konten Panduan */
.panduan{background:var(--surface);border:1px solid var(--outline);border-radius:18px;
padding:26px 24px;box-shadow:var(--shadow-sm)}
@media (min-width:680px){.panduan{padding:32px 34px}}
.panduan h2{display:flex;align-items:center;gap:10px;font-size:20px;font-weight:500;
margin:30px 0 12px;padding-bottom:8px;border-bottom:1px solid var(--outline);
letter-spacing:-.015em;scroll-margin-top:80px}
.panduan h2:first-child{margin-top:0}
.h2-ico{display:inline-flex;align-items:center;justify-content:center;width:30px;height:30px;
border-radius:8px;flex:0 0 auto}
.h2-ico svg{width:17px;height:17px;display:block}
.hi-emerald{background:var(--emerald-bg);color:var(--emerald)}
.hi-indigo{background:var(--accent-soft);color:var(--accent)}
.hi-sky{background:var(--sky-bg);color:var(--sky)}
.hi-amber{background:var(--amber-bg);color:var(--amber)}
.hi-violet{background:var(--violet-bg);color:var(--violet)}
.panduan h3{font-size:16px;font-weight:500;margin:22px 0 8px;scroll-margin-top:80px;color:var(--text)}
.panduan .anchor{margin-left:4px;font-weight:400;color:var(--text3);text-decoration:none;
opacity:0;font-size:.85em;transition:opacity .12s}
.panduan h2:hover .anchor,.panduan h3:hover .anchor,.panduan .anchor:focus{opacity:1;color:var(--accent)}
.panduan p{margin:12px 0;color:var(--text)}
.panduan ul,.panduan ol{margin:12px 0;padding-left:22px}
.panduan li{margin:7px 0}
.panduan li::marker{color:var(--app-accent);font-weight:500}
.panduan hr{border:0;border-top:1px solid var(--outline);margin:24px 0}
.panduan a{overflow-wrap:anywhere}
pre,code{font-family:var(--mono);font-size:13px}
pre{background:var(--surface-v);border:1px solid var(--outline);border-radius:10px;padding:14px;overflow:auto}
code{background:var(--surface-v);padding:2px 6px;border-radius:6px;color:var(--accent-text)}
pre code{background:none;padding:0;border-radius:0;color:inherit}
.tabel-wrap{width:100%;overflow-x:auto;margin:14px 0;border:1px solid var(--outline);border-radius:10px}
table{border-collapse:collapse;width:100%;font-size:14px;min-width:420px}
th,td{border-bottom:1px solid var(--outline);padding:10px 12px;text-align:left;vertical-align:top}
tr:last-child td{border-bottom:0}
th{background:var(--surface-v);font-weight:500;color:var(--text2);font-size:12px;text-transform:uppercase;letter-spacing:.04em}
tbody tr:nth-child(even){background:rgba(148,163,184,.06)}
tbody tr:hover{background:var(--accent-soft)}
.st-pill{display:inline-flex;align-items:center;padding:2px 9px;border-radius:999px;font-size:12px;font-weight:500;white-space:nowrap}
.st-ok{background:var(--emerald-bg);color:var(--emerald)}
.st-opt{background:var(--sky-bg);color:var(--sky)}
.st-no{background:var(--rose-bg);color:var(--rose)}
.admonition{margin:16px 0;padding:12px 16px;border-radius:12px;border:1px solid var(--outline);
border-left:4px solid var(--accent);background:var(--accent-soft)}
.admonition p{margin:6px 0}
.admonition .admonition-title{display:flex;align-items:center;gap:7px;margin:0 0 6px;
font-weight:500;font-size:14px;color:var(--accent-text)}
.adm-ico{display:inline-flex;width:16px;height:16px;flex:0 0 auto}
.adm-ico svg{width:100%;height:100%;display:block}
.admonition.info{border-left-color:var(--sky);background:var(--sky-bg)}
.admonition.info .admonition-title{color:var(--sky)}
.admonition.tip{border-left-color:var(--emerald);background:var(--emerald-bg)}
.admonition.tip .admonition-title{color:var(--emerald)}
.admonition.warning{border-left-color:var(--amber);background:var(--amber-bg)}
.admonition.warning .admonition-title{color:var(--amber)}
.admonition.danger{border-left-color:var(--rose);background:var(--rose-bg)}
.admonition.danger .admonition-title{color:var(--rose)}
.admonition.important{border-left-color:var(--violet);background:var(--violet-bg)}
.admonition.important .admonition-title{color:var(--violet)}
.hero-cta-row{display:flex;flex-wrap:wrap;gap:10px;margin-top:18px}
.tombol-ghost{display:inline-flex;align-items:center;gap:7px;padding:10px 18px;border-radius:11px;
border:1px solid var(--outline);background:var(--surface);color:var(--text);font-size:14px;
font-weight:500;text-decoration:none;transition:all .15s}
.tombol-ghost:hover{border-color:var(--accent);color:var(--accent);text-decoration:none}
.tombol-ghost .ico{width:16px;height:16px;color:var(--accent)}
.overview-box{margin-top:32px;padding:24px;border-radius:18px;border:1px solid var(--outline);
background:var(--surface);box-shadow:var(--shadow-sm)}
.overview-head{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px}
.overview-head h2{display:inline-flex;align-items:center;gap:8px;margin:0;font-size:19px;font-weight:500}
.overview-head h2 .ico{width:19px;height:19px;color:var(--accent)}
.nav a.nav-guide .ico{color:var(--amber)}
blockquote{margin:14px 0;padding:12px 16px;background:var(--sky-bg);border-left:4px solid var(--sky);
border-radius:0 10px 10px 0;color:var(--text)}
.doc-bawah{margin-top:24px;padding:16px 4px 0;display:flex;justify-content:space-between;gap:16px;font-size:13px}
.doc-bawah a{display:inline-flex;align-items:center;gap:6px;color:var(--text2);font-weight:500;text-decoration:none}
.doc-bawah a:hover{color:var(--accent)}
.doc-bawah .ico{width:14px;height:14px}
/* Footer */
footer{margin-top:52px;border-top:1px solid var(--outline);background:var(--surface);position:relative}
footer::before{content:"";display:block;height:2px;background:var(--grad-brand);opacity:.7}
.footer-inner{max-width:1280px;margin:0 auto;padding:24px 20px 36px;display:flex;flex-wrap:wrap;
align-items:center;justify-content:space-between;gap:18px}
.footer-links{display:flex;flex-wrap:wrap;gap:10px}
.footer-links a{display:inline-flex;align-items:center;gap:6px;padding:6px 10px;border-radius:8px;
border:1px solid var(--outline);background:var(--bg);color:var(--text2);font-size:12px;
font-family:var(--mono);text-decoration:none;transition:all .12s}
.footer-links a:hover{color:var(--text);border-color:var(--accent)}
.footer-links .ico{width:13px;height:13px}
.footer-links .fl-gh .ico{color:var(--text)}
.footer-links .fl-mail .ico{color:#EA4335}
.footer-links .fl-priv .ico{color:var(--emerald)}
.footer-links .fl-home .ico{color:var(--accent)}
.ringkas{color:var(--text2);margin:4px 0 0}
@media (max-width:560px){
  .topbar-inner{padding:10px 14px;gap:10px}
  .merek-mark{width:30px;height:30px;padding:5px}
  .merek-nama{font-size:16px}
  .merek-by{font-size:10px}
  .nav a span.nav-txt{display:none}
  .nav a{padding:7px 8px}
  .hero{padding:24px 18px}
  .panduan{padding:20px 16px}
}
/* === Kilau Emas Metalik, Daftar Isi Bernomor & Paginasi Buku (~70% Layar) === */
:root{
  --gold:#F5D061;--gold-hi:#FFF3B0;--gold-deep:#F5D061;
  --gold-grad:linear-gradient(110deg,#F5D061 0%,#FFF6C2 32%,#D4AF37 56%,#34D399 100%);
  --gold-pill:linear-gradient(135deg,rgba(245,208,97,.22) 0%,rgba(212,175,55,.12) 100%);
  --gold-border:rgba(245,208,97,.42);
}
@keyframes goldSweep{0%{background-position:0% 50%}50%{background-position:100% 50%}100%{background-position:0% 50%}}
@keyframes twinkle{0%,100%{opacity:.35;transform:scale(.85)}50%{opacity:1;transform:scale(1.18)}}
@keyframes sheen{0%{transform:translateX(-140%) skewX(-20deg)}100%{transform:translateX(220%) skewX(-20deg)}}
@keyframes pageFade{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:translateY(0)}}
.accent-bar{height:4px;background:var(--gold-grad);background-size:260% 100%;animation:goldSweep 7s ease infinite}
.merek-mark{position:relative;overflow:hidden;width:40px;height:40px;border-radius:12px;
background:linear-gradient(135deg,#0B1120 0%,#064E3B 55%,#78550A 100%);
border:1.5px solid var(--gold-border);padding:6px;
box-shadow:0 4px 14px -4px rgba(212,175,55,.45),inset 0 1px 0 rgba(255,243,176,.5)}
.merek-mark::after{content:"";position:absolute;inset:0;width:45%;
background:linear-gradient(90deg,transparent,rgba(255,243,176,.65),transparent);
animation:sheen 4.2s ease-in-out infinite}
.merek-mark .spark{animation:twinkle 2.4s ease-in-out infinite;transform-origin:center}
.merek-nama{background:var(--gold-grad);background-size:240% 100%;animation:goldSweep 6s ease infinite;
-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;font-weight:500;font-size:19px}
.hero{border-color:var(--gold-border)}
.hero-sparkles{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:0}
.hero>*:not(.hero-sparkles){position:relative;z-index:1}
.hero h1 .grad{background:var(--gold-grad);background-size:240% 100%;animation:goldSweep 6s ease infinite;
-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
.app-icon{border:1.5px solid var(--gold-border);box-shadow:0 6px 18px -6px rgba(212,175,55,.35),0 4px 10px -4px rgba(15,23,42,.18)}
.tombol,.btn-next{position:relative;overflow:hidden}
.tombol::after,.btn-next::after{content:"";position:absolute;top:0;left:0;width:40%;height:100%;
background:linear-gradient(90deg,transparent,rgba(255,248,209,.45),transparent);
animation:sheen 3.6s ease-in-out infinite;pointer-events:none}
/* Penomoran bab h2 + Daftar isi bernomor 01, 02... & subbab berbutir */
.h2-num{display:inline-flex;align-items:center;justify-content:center;font-family:var(--mono);
font-size:12px;font-weight:500;font-variant-numeric:tabular-nums;letter-spacing:.04em;
min-width:28px;height:26px;padding:0 7px;border-radius:7px;
background:var(--gold-pill);color:var(--gold-deep);border:1px solid var(--gold-border);flex:0 0 auto}
.daftar-isi .toc-ol{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:4px}
.daftar-isi .toc-bab>a{display:flex;align-items:center;gap:8px;padding:6px 8px;margin-left:0;
border:1px solid transparent;border-radius:9px;font-size:13px;font-weight:500;color:var(--text);
letter-spacing:-.01em;transition:all .14s}
.daftar-isi .toc-bab>a:hover{background:var(--surface-v);border-color:var(--gold-border)}
.daftar-isi .toc-bab>a.aktif{background:var(--gold-pill);color:var(--gold-deep);
border-color:var(--gold-border);box-shadow:0 2px 10px -4px rgba(212,175,55,.4)}
.toc-num{display:inline-flex;align-items:center;justify-content:center;font-family:var(--mono);
font-size:10.5px;font-weight:500;font-variant-numeric:tabular-nums;min-width:22px;height:20px;
padding:0 5px;border-radius:6px;background:var(--surface-v);color:var(--gold-deep);
border:1px solid var(--gold-border);flex:0 0 auto}
.daftar-isi .toc-bab>a.aktif .toc-num{background:var(--gold);color:#0B1120;border-color:transparent}
.toc-label{line-height:1.3}
.daftar-isi .toc-sub{list-style:none;margin:3px 0 6px 22px;padding:0 0 0 10px;
border-left:1.5px dashed var(--gold-border)}
.daftar-isi .toc-sub li{margin:3px 0}
.daftar-isi .toc-sub a{display:flex;align-items:flex-start;gap:7px;padding:3px 6px;margin-left:0;
border:0;border-radius:7px;font-size:12.5px;font-weight:400;color:var(--text2);line-height:1.35}
.daftar-isi .toc-sub a::before{content:"•";color:var(--gold);font-size:14px;line-height:1.1;flex:0 0 auto}
.daftar-isi .toc-sub a:hover{color:var(--text);background:var(--surface-v)}
.daftar-isi .toc-sub a.aktif{color:var(--gold-deep);background:var(--gold-pill);font-weight:500}
/* Buku Panduan — Jendela Paginasi ~70% Layar */
.jendela-halaman{display:flex;flex-direction:column;gap:0}
.buku-bar-atas{display:flex;align-items:center;justify-content:space-between;gap:12px;
padding:10px 18px;background:var(--surface);border:1px solid var(--outline);border-bottom:0;
border-radius:18px 18px 0 0;font-size:12px;color:var(--text2)}
.buku-status{display:inline-flex;align-items:center;gap:7px;font-family:var(--mono);font-variant-numeric:tabular-nums;
font-size:11.5px;color:var(--gold-deep);font-weight:500}
.buku-status .ico{width:14px;height:14px;color:var(--gold)}
.rel-kemajuan{height:4px;background:var(--surface-v);overflow:hidden;border-left:1px solid var(--outline);border-right:1px solid var(--outline)}
.rel-isi{height:100%;width:0%;background:var(--gold-grad);background-size:200% 100%;
animation:goldSweep 5s ease infinite;transition:width .28s ease}
.jendela-halaman .panduan{border-radius:0;border-top:0;border-bottom:0;min-height:42vh}
.halaman-blok.tersembunyi{display:none!important}
.halaman-blok.muncul{animation:pageFade .24s ease}
.buku-nav{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;
padding:14px 18px;background:var(--surface);border:1px solid var(--outline);border-top:1px solid var(--gold-border);
border-radius:0 0 18px 18px;box-shadow:var(--shadow-sm)}
.btn-page{display:inline-flex;align-items:center;gap:7px;padding:10px 18px;border-radius:11px;
font-family:var(--sans);font-size:13.5px;font-weight:500;cursor:pointer;border:1px solid var(--outline);
background:var(--bg);color:var(--text);transition:all .15s}
.btn-page .ico{width:15px;height:15px}
.btn-page:hover:not(:disabled){border-color:var(--gold);color:var(--gold-deep)}
.btn-page:disabled{opacity:.4;cursor:not-allowed}
.btn-next{background:linear-gradient(135deg,#064E3B 0%,#059669 45%,#C59B27 100%);
color:#FFFFFF;border-color:transparent;box-shadow:0 6px 18px -6px rgba(197,155,39,.5)}
.btn-next:hover:not(:disabled){filter:brightness(1.07);color:#FFFFFF;transform:translateY(-1px)}
.indikator-hal{font-family:var(--mono);font-size:12px;font-variant-numeric:tabular-nums;
padding:5px 12px;border-radius:999px;background:var(--gold-pill);color:var(--gold-deep);
border:1px solid var(--gold-border)}
@media (prefers-reduced-motion:reduce){
  .accent-bar,.merek-mark::after,.merek-mark .spark,.merek-nama,.hero h1 .grad,
  .tombol::after,.btn-next::after,.rel-isi,.halaman-blok.muncul{animation:none!important}
}
/* === Wallpaper Anime Berkualitas Tinggi + Kaca Transparan Alami & Minim Pembatas (Tema Gelap) === */
html{background:#0B1120;overflow-x:clip;color-scheme:dark}
body{background:transparent!important;position:relative;overflow-x:clip}
.bg-stage{position:fixed;inset:0;z-index:0;overflow:hidden;background:#0B1120;pointer-events:none}
.bg-slide{position:absolute;inset:-2%;background-size:cover;background-position:center;
opacity:0;transform:scale(1.04);transition:opacity 1.6s ease,transform 10s ease-out;will-change:opacity,transform}
.bg-slide.aktif{opacity:1;transform:scale(1.0)}
.bg-scrim{position:fixed;inset:0;z-index:1;pointer-events:none;
background:linear-gradient(180deg,rgba(7,11,22,.12) 0%,rgba(9,13,24,.24) 55%,rgba(9,13,24,.38) 100%)}
.accent-bar,main,footer{position:relative;z-index:2}
.accent-bar{height:2px;opacity:.75}
.topbar{position:sticky;top:0;z-index:30;
background:linear-gradient(180deg,rgba(9,13,24,.46) 0%,rgba(9,13,24,.16) 100%);
backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);
border-bottom:0;box-shadow:none}
.topbar-inner{padding:10px 20px;gap:14px}
.merek{position:relative;display:inline-flex;align-items:center;gap:11px;
padding:8px 14px 8px 10px;border-radius:14px;flex:0 1 auto;min-width:0;
background:rgba(15,23,42,.42);backdrop-filter:blur(12px) saturate(135%);
-webkit-backdrop-filter:blur(12px) saturate(135%);
border:1px solid rgba(245,208,97,.30);
box-shadow:0 2px 0 rgba(2,6,23,.52),0 8px 22px -12px rgba(0,0,0,.55),inset 0 1px 0 rgba(255,255,255,.14);
transition:transform .16s ease,box-shadow .16s ease,background .16s ease}
.merek:hover{transform:translateY(-1px);background:rgba(15,23,42,.54);
box-shadow:0 3px 0 rgba(2,6,23,.55),0 12px 26px -12px rgba(0,0,0,.62),inset 0 1px 0 rgba(255,255,255,.20)}
.merek-mark{width:36px;height:36px;border-radius:10px;padding:5px;flex:0 0 auto}
.merek-teks{display:flex;flex-direction:column;gap:2px;line-height:1.18;min-width:0}
.merek-nama{background:none!important;-webkit-text-fill-color:initial!important;animation:none!important;
color:#FFFFFF;font-size:17px;font-weight:600;letter-spacing:-.025em;text-decoration:none;white-space:nowrap}
.merek-by{font-family:var(--mono);font-size:11px;color:#E2E8F0;white-space:nowrap;
overflow-wrap:normal;display:inline-flex;align-items:center;gap:5px}
.merek-by .ico{width:12px;height:12px;color:#EA4335;flex:0 0 auto}
.nav a{color:#E2E8F0;text-shadow:0 1px 6px rgba(0,0,0,.65);border-radius:9px}
.nav a:hover{background:rgba(255,255,255,.12);color:#FFFFFF}
.hero{background:rgba(9,13,24,.22)!important;background-image:none!important;
border:0!important;backdrop-filter:blur(4px);-webkit-backdrop-filter:blur(4px);
box-shadow:0 16px 40px -20px rgba(0,0,0,.45)!important;padding:34px 26px 26px}
.hero-kicker{background:rgba(15,23,42,.42)!important;color:#FFF3B0!important;
border:1px solid rgba(245,208,97,.32)!important;backdrop-filter:blur(8px)}
.hero h1 .grad{background:none!important;-webkit-text-fill-color:#FFFFFF!important;
color:#FFFFFF!important;animation:none!important;
text-shadow:0 4px 20px rgba(0,0,0,.6),0 1px 0 rgba(0,0,0,.4)}
.hero>p{color:#F1F5F9!important;text-shadow:0 2px 10px rgba(0,0,0,.6)}
.hero .chip{background:rgba(15,23,42,.42)!important;color:#F8FAFC!important;
border-color:rgba(255,255,255,.16)!important;backdrop-filter:blur(8px)}
.hero .tombol-ghost{background:rgba(255,255,255,.92)!important;color:#0F172A!important;
border-color:transparent!important;box-shadow:0 6px 18px -8px rgba(0,0,0,.4)}
.hero .tombol-ghost:hover{transform:translateY(-1px);color:#4F46E5!important}
.bg-picker{display:flex;align-items:center;gap:6px;margin-top:18px;flex-wrap:wrap}
.bg-dot{display:inline-flex;align-items:center;gap:5px;padding:4px 10px;border-radius:999px;
font-family:var(--mono);font-size:11px;font-weight:500;cursor:pointer;
border:1px solid rgba(255,255,255,.20);background:rgba(15,23,42,.36);color:#E2E8F0;
backdrop-filter:blur(8px);transition:all .15s}
.bg-dot:hover{background:rgba(15,23,42,.62);border-color:#F5D061;color:#FFFFFF}
.bg-dot.aktif{background:#F5D061;color:#0F172A;border-color:#FFF3B0;box-shadow:0 2px 10px rgba(245,208,97,.4)}
.toolbar h2,.breadcrumb,.doc-bawah a{color:#F1F5F9;text-shadow:0 1px 8px rgba(0,0,0,.6)}
.search-input{background:rgba(11,17,32,.34);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);
border:1px solid rgba(255,255,255,.12);color:#F8FAFC}
.search-input::placeholder{color:rgba(226,232,240,.64)}
.search-input:focus{background:rgba(11,17,32,.48);border-color:rgba(245,208,97,.45);box-shadow:0 0 0 3px rgba(245,208,97,.12)}
.kartu{background:rgba(11,17,32,.36);backdrop-filter:blur(12px) saturate(135%);
-webkit-backdrop-filter:blur(12px) saturate(135%);
border:1px solid rgba(255,255,255,.08);box-shadow:0 8px 28px -14px rgba(0,0,0,.48)}
.kartu::before{height:2px;opacity:.62}
.kartu:hover{background:rgba(15,23,42,.48);border-color:rgba(255,255,255,.18);
box-shadow:0 12px 32px -14px rgba(0,0,0,.58)}
.kartu-meta strong{text-shadow:0 1px 6px rgba(0,0,0,.4)}
.kartu-desc{color:#E2E8F0;text-shadow:0 1px 4px rgba(0,0,0,.35)}
.kartu-foot{border-top:0;padding-top:4px}
.app-hero,.overview-box{background:rgba(11,17,32,.38);backdrop-filter:blur(12px) saturate(135%);
-webkit-backdrop-filter:blur(12px) saturate(135%);
border:1px solid rgba(255,255,255,.08);box-shadow:0 10px 30px -16px rgba(0,0,0,.48)}
.app-hero::before{height:2px;opacity:.65}
.jendela-halaman{border-radius:18px;overflow:hidden;border:1px solid rgba(255,255,255,.08);
box-shadow:0 12px 34px -18px rgba(0,0,0,.5)}
.buku-bar-atas,.buku-nav,.panduan,.toc-mobile{
background:rgba(11,17,32,.46);backdrop-filter:blur(14px) saturate(135%);
-webkit-backdrop-filter:blur(14px) saturate(135%);border:0;box-shadow:none}
.buku-bar-atas{border-radius:0;border-bottom:1px solid rgba(255,255,255,.06)}
.rel-kemajuan{height:2px;border-left:0;border-right:0;background:rgba(255,255,255,.08)}
.jendela-halaman .panduan{border-radius:0;border:0}
.buku-nav{border-radius:0;border-top:1px solid rgba(255,255,255,.07);box-shadow:none}
.toc-mobile{border:1px solid rgba(255,255,255,.08)}
.toc-mobile .toc{border-top:1px solid rgba(255,255,255,.07)}
.panduan h2{border-bottom:1px solid rgba(255,255,255,.08)}
.panduan hr{border-top:1px solid rgba(255,255,255,.08)}
pre{background:rgba(11,17,32,.48);border:1px solid rgba(255,255,255,.08)}
code{background:rgba(15,23,42,.52)}
.tabel-wrap{border:1px solid rgba(255,255,255,.08);background:rgba(11,17,32,.26)}
th{background:rgba(15,23,42,.42);border-bottom:1px solid rgba(255,255,255,.08)}
td{border-bottom:1px solid rgba(255,255,255,.06)}
.admonition{border:0;border-left:3px solid var(--accent)}
.app-chip{background:rgba(11,17,32,.36);border:1px solid rgba(255,255,255,.10);
backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px)}
.btn-page{background:rgba(15,23,42,.42);border:1px solid rgba(255,255,255,.12)}
.toc-desktop,.sidebar-apps{background:rgba(11,17,32,.26);backdrop-filter:blur(10px) saturate(130%);
-webkit-backdrop-filter:blur(10px) saturate(130%);border:0;border-radius:14px;padding:12px}
.daftar-isi .toc-sub{border-left:1px dashed rgba(245,208,97,.28)}
footer{background:rgba(9,13,24,.34);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);
border-top:1px solid rgba(255,255,255,.07)}
footer::before{display:none}
.footer-links a{background:rgba(15,23,42,.36);border:1px solid rgba(255,255,255,.10)}
.daftar-isi .toc-bab>a.aktif .toc-num{color:#0B1120}
.app-icon{background:#0F172A;border:1px solid rgba(255,255,255,.16);
box-shadow:0 6px 18px -8px rgba(0,0,0,.45)}
@media (max-width:560px){
  main{padding:14px 10px 44px}
  .topbar-inner{flex-direction:column;align-items:stretch;padding:8px 10px;gap:6px}
  .merek{width:100%;padding:7px 11px 7px 9px}
  .merek-mark{width:34px;height:34px;padding:4px}
  .merek-nama{font-size:16px}
  .merek-by{font-size:clamp(9.5px,2.7vw,11px)}
  .nav{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:2px;width:100%;
    background:none;border:0;border-radius:0;padding:0}
  .nav a{justify-content:center;padding:6px 4px;font-size:11.5px;gap:4px;border-radius:8px;min-height:36px}
  .nav a span.nav-txt{display:inline!important;font-size:11.5px;white-space:nowrap}
  .nav a .ico{width:14px;height:14px}
  .hero{padding:22px 14px}
  .kartu{padding:16px;gap:11px}
  .app-hero{padding:16px 14px}
  .app-hero-id{gap:12px;align-items:flex-start}
  .app-hero h1{font-size:23px}
  .app-icon.lg{width:56px;height:56px;border-radius:14px}
  .app-aksi{width:100%;align-items:stretch}
  .app-aksi .tombol{width:100%}
  .buku-bar-atas{padding:9px 12px;font-size:11px;flex-wrap:wrap;gap:6px}
  .buku-nav{display:grid;grid-template-columns:1fr 1fr;grid-template-areas:"ind ind" "prev next";padding:10px 12px;gap:8px;align-items:center}
  .indikator-hal{grid-area:ind;justify-self:center;font-size:11.5px;padding:4px 12px}
  .btn-prev{grid-area:prev;justify-content:center;width:100%}
  .btn-next{grid-area:next;justify-content:center;width:100%}
  .btn-page{padding:10px 12px;font-size:13px;min-height:42px}
  .panduan h2,.panduan h3,.jendela-halaman{scroll-margin-top:148px}
  .panduan{padding:16px 14px}
  .overview-box{padding:16px 12px}
  .doc-bawah{flex-wrap:wrap}
}
@media (prefers-reduced-motion:reduce){.bg-slide{transition:none!important;transform:none!important}}
/* Dua bahasa: tampilkan sesuai bahasa perangkat. Default (tanpa JS) Inggris. */
html:not([data-l="id"]) .l-id{display:none!important}
html[data-l="id"] .l-en{display:none!important}
"""

JS = """
(function(){
  var root=document.documentElement;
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

  function initSparkles(){
    var hero=document.querySelector('.hero');
    if(!hero||window.matchMedia('(prefers-reduced-motion: reduce)').matches)return;
    var c=document.createElement('canvas');
    c.className='hero-sparkles';
    c.setAttribute('aria-hidden','true');
    hero.insertBefore(c,hero.firstChild);
    var ctx=c.getContext('2d');
    if(!ctx)return;
    var dpr=Math.min(window.devicePixelRatio||1,2);
    var w=0,h=0;
    function resize(){
      w=hero.clientWidth;h=hero.clientHeight;
      c.width=w*dpr;c.height=h*dpr;
      ctx.setTransform(dpr,0,0,dpr,0,0);
    }
    var sw=window.innerWidth;
    resize();
    window.addEventListener('resize',function(){if(Math.abs(window.innerWidth-sw)<=24)return;sw=window.innerWidth;resize();});
    var pts=[];
    for(var i=0;i<26;i++){
      pts.push({
        x:Math.random()*w,y:Math.random()*h,
        r:1.2+Math.random()*2.4,
        vy:0.18+Math.random()*0.42,
        vx:(Math.random()-0.5)*0.22,
        a:Math.random()*Math.PI*2,
        da:0.015+Math.random()*0.03,
        em:i%4===0
      });
    }
    function tick(){
      ctx.clearRect(0,0,w,h);
      for(var i=0;i<pts.length;i++){
        var p=pts[i];
        p.y-=p.vy;p.x+=p.vx;p.a+=p.da;
        if(p.y<-8){p.y=h+8;p.x=Math.random()*w;}
        if(p.x<-8)p.x=w+8;
        if(p.x>w+8)p.x=-8;
        var op=0.22+0.55*(0.5+0.5*Math.sin(p.a));
        ctx.save();
        ctx.translate(p.x,p.y);
        ctx.rotate(p.a*0.5);
        ctx.fillStyle=p.em?'rgba(16,185,129,'+(op*0.65)+')':'rgba(212,175,55,'+op+')';
        ctx.beginPath();
        ctx.moveTo(0,-p.r*1.6);ctx.lineTo(p.r*0.7,0);
        ctx.lineTo(0,p.r*1.6);ctx.lineTo(-p.r*0.7,0);
        ctx.closePath();ctx.fill();
        ctx.restore();
      }
      requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  }

  function initBuku(){
    var jendela=document.querySelector('.jendela-halaman');
    if(!jendela)return;
    var btnPrev=jendela.querySelector('.btn-prev');
    var btnNext=jendela.querySelector('.btn-next');
    var labelHal=jendela.querySelector('.indikator-hal');
    var statusAtas=jendela.querySelector('.buku-status-txt');
    var relIsi=jendela.querySelector('.rel-isi');
    var panduan=jendela.querySelector('.panduan');
    var pages=[], cur=0, anchorMap={}, activeLang='';

    function isHeading(el){
      return el && (el.tagName==='H2'||el.tagName==='H3');
    }

    function updateTocHighlight(pg){
      var b=activeLang||root.getAttribute('data-l')||'en';
      var ids={};
      pg.forEach(function(el){
        if(el.id)ids[el.id]=true;
        var hs=el.querySelectorAll('[id]');
        for(var j=0;j<hs.length;j++)ids[hs[j].id]=true;
      });
      var links=[].slice.call(document.querySelectorAll('.toc a[href^="#"]'));
      var firstHit=null;
      links.forEach(function(a){
        var id=a.getAttribute('href').slice(1);
        var hit=!!ids[id];
        if(hit&&!firstHit)firstHit=id;
        a.classList.toggle('aktif',hit);
      });
    }

    function offsetHeader(){
      var tb=document.querySelector('.topbar');
      return (tb?Math.ceil(tb.getBoundingClientRect().height):72)+14;
    }

    function gulirKeEl(el){
      if(!el)return;
      window.requestAnimationFrame(function(){
        var top=el.getBoundingClientRect().top+window.scrollY-offsetHeader();
        window.scrollTo({top:Math.max(0,Math.round(top)),behavior:'smooth'});
      });
    }

    function tampil(idx,scrollTop){
      if(!pages.length)return;
      cur=Math.max(0,Math.min(idx,pages.length-1));
      pages.forEach(function(pg,p){
        pg.forEach(function(el){
          var show=(p===cur);
          el.classList.toggle('tersembunyi',!show);
          el.classList.toggle('muncul',show);
        });
      });
      var total=pages.length;
      var txt=(activeLang==='id')?('Halaman '+(cur+1)+' dari '+total):('Page '+(cur+1)+' of '+total);
      if(labelHal)labelHal.textContent=txt;
      if(statusAtas)statusAtas.textContent=txt;
      if(relIsi)relIsi.style.width=((cur+1)/total*100).toFixed(1)+'%';
      if(btnPrev)btnPrev.disabled=(cur===0);
      if(btnNext)btnNext.disabled=(cur>=total-1);
      updateTocHighlight(pages[cur]);
      if(scrollTop){gulirKeEl(jendela);}
    }

    if(btnPrev)btnPrev.addEventListener('click',function(){tampil(cur-1,true);});
    if(btnNext)btnNext.addEventListener('click',function(){tampil(cur+1,true);});
    document.addEventListener('click',function(ev){
      var a=ev.target.closest&&ev.target.closest('.toc a[href^="#"], .panduan a.anchor[href^="#"]');
      if(!a)return;
      var id=a.getAttribute('href').slice(1);
      if(anchorMap[id]!==undefined){
        ev.preventDefault();
        // Tutup <details> mobile DULU sebelum ganti halaman & hitung posisi scroll
        // agar penyusutan tinggi dokumen tidak mengacaukan posisi gulir.
        var det=a.closest('details.toc-mobile');
        if(det)det.removeAttribute('open');
        tampil(anchorMap[id],false);
        var target=document.getElementById(id)||jendela;
        gulirKeEl(target);
      }
    });
    document.addEventListener('keydown',function(ev){
      var tag=(ev.target&&ev.target.tagName)||'';
      if(tag==='INPUT'||tag==='TEXTAREA'||ev.ctrlKey||ev.metaKey||ev.altKey)return;
      if(ev.key==='ArrowRight'&&cur<pages.length-1)tampil(cur+1,true);
      else if(ev.key==='ArrowLeft'&&cur>0)tampil(cur-1,true);
    });
    var rt=null;
    var lastWidth=window.innerWidth;
    var refHeight=window.innerHeight;

    function idAktifDiHalaman(){
      var pg=pages[cur]||[];
      for(var i=0;i<pg.length;i++){
        if(pg[i].id)return pg[i].id;
        var nested=pg[i].querySelector('[id]');
        if(nested&&nested.id)return nested.id;
      }
      return null;
    }

    function ukurDenganRef(targetId){
      var b=root.getAttribute('data-l')||'en';
      activeLang=b;
      var container=panduan.querySelector('.l-'+b);
      if(!container)return;
      var children=[].slice.call(container.children);
      if(!children.length)return;
      children.forEach(function(el){
        el.classList.add('halaman-blok');
        el.classList.remove('tersembunyi','muncul');
      });
      var batas=Math.max(320,Math.round(refHeight*0.70));
      pages=[];anchorMap={};
      var group=[], acc=0;
      for(var i=0;i<children.length;i++){
        var el=children[i];
        var h=el.getBoundingClientRect().height+12;
        var nextH=(i+1<children.length&&isHeading(el))?(children[i+1].getBoundingClientRect().height+12):0;
        var mulaiBaru=false;
        if(group.length>0){
          if(acc+h>batas)mulaiBaru=true;
          else if(isHeading(el)&&acc+h+Math.min(nextH,260)>batas)mulaiBaru=true;
        }
        if(mulaiBaru){
          pages.push(group);group=[];acc=0;
        }
        group.push(el);acc+=h;
      }
      if(group.length)pages.push(group);
      pages.forEach(function(pg,idx){
        pg.forEach(function(el){
          if(el.id)anchorMap[el.id]=idx;
          var nested=el.querySelectorAll('[id]');
          for(var j=0;j<nested.length;j++)anchorMap[nested[j].id]=idx;
        });
      });
      if(targetId&&anchorMap[targetId]!==undefined)cur=anchorMap[targetId];
      if(cur>=pages.length)cur=pages.length-1;
      if(cur<0)cur=0;
      tampil(cur,false);
    }

    window.addEventListener('resize',function(){
      // Abaikan perubahan tinggi semu saat scroll (address bar Android Chrome muncul/hilang).
      if(Math.abs(window.innerWidth-lastWidth)<=24)return;
      var keepId=idAktifDiHalaman();
      lastWidth=window.innerWidth;
      refHeight=window.innerHeight;
      clearTimeout(rt);
      rt=setTimeout(function(){ukurDenganRef(keepId);},200);
    });
    window.addEventListener('languagechange',function(){setTimeout(function(){ukurDenganRef(null);},20);});
    var h0=(location.hash||'').replace(/^#/,'')||null;
    ukurDenganRef(h0);
  }

  function initWallpapers(){
    var slides=[].slice.call(document.querySelectorAll('.bg-stage .bg-slide'));
    if(!slides.length)return;
    var dots=[].slice.call(document.querySelectorAll('.bg-picker .bg-dot'));
    var idx=0;
    try{
      var sv=parseInt(localStorage.getItem('runee_bg')||'',10);
      if(!isNaN(sv)&&sv>=0&&sv<slides.length)idx=sv;
    }catch(e){}
    function setSlide(n,save){
      idx=((n%slides.length)+slides.length)%slides.length;
      slides.forEach(function(s,i){s.classList.toggle('aktif',i===idx);});
      dots.forEach(function(d,i){d.classList.toggle('aktif',i===idx);});
      if(save){try{localStorage.setItem('runee_bg',String(idx));}catch(e){}}
    }
    setSlide(idx,false);
    var timer=null;
    function start(){
      if(window.matchMedia('(prefers-reduced-motion: reduce)').matches||slides.length<2)return;
      clearInterval(timer);
      timer=setInterval(function(){setSlide(idx+1,false);},9500);
    }
    dots.forEach(function(d,i){
      d.addEventListener('click',function(){setSlide(i,true);start();});
    });
    start();
  }

  function initUI(){
    initWallpapers();
    initSparkles();
    initBuku();
    // Filter cari aplikasi instan di beranda.
    var cari=document.getElementById('cari-app');
    if(cari){
      var kartu=[].slice.call(document.querySelectorAll('.grid .kartu'));
      var kosong=document.getElementById('kosong-cari');
      cari.addEventListener('input',function(){
        var q=cari.value.trim().toLowerCase();
        var n=0;
        kartu.forEach(function(k){
          var ok=!q||k.textContent.toLowerCase().indexOf(q)!==-1;
          k.style.display=ok?'':'none';
          if(ok)n++;
        });
        if(kosong)kosong.style.display=n===0?'block':'none';
      });
    }
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',initUI);
  else initUI();
})();
"""


def dua_bahasa(id_html, en_html, tag="div"):
    return (f'<{tag} class="l-id" lang="id">{id_html}</{tag}>'
            f'<{tag} class="l-en" lang="en">{en_html}</{tag}>')


def buku_panduan(panduan_id, panduan_en):
    """Bungkus panduan dalam jendela paginasi ~70% tinggi layar + navigasi Sebelumnya/Berikutnya."""
    atas = (
        '<div class="buku-bar-atas">'
        f'<span class="buku-status">{ico("book")}<span class="buku-status-txt">{dua_bahasa("Mode baca per halaman", "Paged reading mode", "span")}</span></span>'
        f'<span>{dua_bahasa("Gunakan ← / → atau Daftar isi", "Use ← / → or Contents", "span")}</span>'
        '</div>'
        '<div class="rel-kemajuan" aria-hidden="true"><div class="rel-isi"></div></div>'
    )
    bawah = (
        '<nav class="buku-nav" aria-label="Pagination">'
        f'<button type="button" class="btn-page btn-prev">{ico("arrow_left")}{dua_bahasa("Sebelumnya", "Previous", "span")}</button>'
        '<span class="indikator-hal">—</span>'
        f'<button type="button" class="btn-page btn-next">{dua_bahasa("Berikutnya", "Next", "span")}{ico("arrow_right")}</button>'
        '</nav>'
    )
    return (
        f'<section class="jendela-halaman">{atas}'
        f'<article class="panduan">{dua_bahasa(panduan_id, panduan_en)}</article>'
        f'{bawah}</section>'
    )


MARK_SVG = (
    '<span class="merek-mark" aria-hidden="true">'
    '<svg viewBox="0 0 1024 1024">'
    '<defs><linearGradient id="gold-mk" x1="0" y1="0" x2="1" y2="1">'
    '<stop offset="0%" stop-color="#FFF3B0"/>'
    '<stop offset="50%" stop-color="#F5D061"/>'
    '<stop offset="100%" stop-color="#D4AF37"/>'
    '</linearGradient></defs>'
    '<rect x="200" y="200" width="380" height="380" rx="74" fill="none" stroke="url(#gold-mk)" stroke-width="96"/>'
    '<rect x="444" y="444" width="380" height="380" rx="74" fill="none" stroke="#34D399" stroke-width="92"/>'
    '<path class="spark" d="M810 130l24 62 62 24-62 24-24 62-24-62-62-24 62-24z" fill="#FFF3B0"/>'
    '</svg></span>'
)


def blok_merek(akar, pakai_mark=True):
    mark = MARK_SVG if pakai_mark else ""
    return (
        f'<div class="merek">{mark}'
        '<div class="merek-teks">'
        f'<a class="merek-nama" href="{akar}">runee.fun</a>'
        f'<a class="merek-by" href="mailto:{EMAIL_KONTAK}">{ico("gmail")}by {EMAIL_KONTAK}</a>'
        '</div></div>'
    )


def style_aksen(slug):
    al, ad, soft_l, soft_d, grad = aksen_untuk(slug)
    return f"--app-accent:{ad};--app-soft:{soft_d};--app-grad:{grad}"


def img_ikon_app(app, prefix="", cls="app-icon"):
    nama = html.escape(app["nama"]["en"])
    if app.get("icon_bytes") or app.get("has_icon"):
        return f'<img class="{cls}" src="{prefix}{app["slug"]}/icon.png" alt="{nama} icon" loading="lazy">'
    return f'<span class="{cls} fallback" aria-hidden="true">{IKON["app_fallback"]}</span>'


def halaman(judul, isi, akar="", head_extra=""):
    akar_url = akar or "./"
    header = (
        '<div class="accent-bar"></div>'
        '<header class="topbar"><div class="topbar-inner">'
        f'{blok_merek(akar_url, pakai_mark=True)}'
        '<nav class="nav">'
        f'<a class="nav-apps" href="{akar_url}" title="Apps">{ico("grid")}<span class="nav-txt">{dua_bahasa("Aplikasi", "Apps", "span")}</span></a>'
        f'<a class="nav-guide" href="{akar_url}panduan/" title="Guide">{ico("book")}<span class="nav-txt">{dua_bahasa("Panduan", "Guide", "span")}</span></a>'
        f'<a class="nav-priv" href="{akar_url}privacy.html" title="Privacy">{ico("shield")}<span class="nav-txt">{dua_bahasa("Privasi", "Privacy", "span")}</span></a>'
        f'<a class="nav-gh" href="{GITHUB_OWNER_URL}" target="_blank" rel="noopener" title="GitHub">{ico("github")}<span class="nav-txt">GitHub</span></a>'
        '</nav></div></header>'
    )
    footer = (
        '<footer><div class="footer-inner">'
        f'{blok_merek(akar_url, pakai_mark=True)}'
        '<div class="footer-links">'
        f'<a class="fl-home" href="{akar_url}">{ico("globe")}{dua_bahasa("Beranda", "Home", "span")}</a>'
        f'<a class="fl-home" href="{akar_url}panduan/">{ico("book")}{dua_bahasa("Panduan", "Guide", "span")}</a>'
        f'<a class="fl-priv" href="{akar_url}privacy.html">{ico("shield")}{dua_bahasa("Privasi", "Privacy", "span")}</a>'
        f'<a class="fl-gh" href="{GITHUB_OWNER_URL}" target="_blank" rel="noopener">{ico("github")}GitHub</a>'
        f'<a class="fl-mail" href="mailto:{EMAIL_KONTAK}">{ico("gmail")}Email</a>'
        '</div></div></footer>'
    )
    bg_stage = (
        '<div class="bg-stage" aria-hidden="true">'
        f'<div class="bg-slide aktif" style="background-image:url({akar_url}assets/bg/bg-1.jpg)"></div>'
        f'<div class="bg-slide" style="background-image:url({akar_url}assets/bg/bg-2.jpg)"></div>'
        f'<div class="bg-slide" style="background-image:url({akar_url}assets/bg/bg-3.jpg)"></div>'
        '</div><div class="bg-scrim" aria-hidden="true"></div>'
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(judul)}</title>
<meta name="color-scheme" content="dark">
<meta name="theme-color" content="#0B1120">
<meta property="og:title" content="{html.escape(judul)}">
<meta property="og:type" content="website">
<meta name="twitter:card" content="summary">
<style>{CSS.replace("AKAR", akar_url)}</style>
<script>{JS}</script>
{head_extra}
</head>
<body>
{bg_stage}
{header}
<main id="atas">
{isi}
</main>
{footer}
</body>
</html>
"""


def bangun_halaman_app(app, out_dir, all_apps=None):
    slug = app["slug"]
    rel = app["rilis"]
    nama = app["nama"]
    all_apps = all_apps if all_apps is not None else [app]
    (out_dir / slug).mkdir(parents=True, exist_ok=True)
    if app.get("icon_bytes"):
        (out_dir / slug / "icon.png").write_bytes(app["icon_bytes"])
        app["has_icon"] = True
    elif (out_dir / slug / "icon.png").exists():
        app["has_icon"] = True

    al, ad, soft_l, soft_d, grad = aksen_untuk(slug)
    aksen_css = (
        f'<style>:root{{--app-accent:{ad};--app-soft:{soft_d};--app-grad:{grad}}}</style>'
    )
    head_extra = aksen_css
    if app.get("has_icon"):
        head_extra += (
            '<link rel="icon" type="image/png" href="./icon.png">'
            '<meta property="og:image" content="./icon.png">'
        )

    tombol_id = f'<a class="tombol" href="{html.escape(app["apk"])}">{ico("download")}Unduh APK</a>'
    tombol_en = f'<a class="tombol" href="{html.escape(app["apk"])}">{ico("download")}Download APK</a>'
    versi = html.escape(rel.get("tag_name", ""))
    waktu_id = format_rilis(rel.get("published_at"), "id")
    waktu_en = format_rilis(rel.get("published_at"), "en")
    sep_id = f" · {waktu_id}" if waktu_id else ""
    sep_en = f" · {waktu_en}" if waktu_en else ""

    # Sidebar & chip aplikasi lain beserta logo APK asli.
    side_items = []
    chip_items = []
    for item in all_apps:
        s = item["slug"]
        aktif = " aktif" if s == slug else ""
        st = style_aksen(s)
        tag = html.escape((item.get("rilis") or {}).get("tag_name", ""))
        side_items.append(
            f'<a class="side-item{aktif}" style="{st}" href="../{s}/">'
            f'{img_ikon_app(item, prefix="../", cls="app-icon mini")}'
            f'<span>{html.escape(item["nama"]["en"])}'
            + (f'<small>{tag}</small>' if tag else "")
            + '</span></a>'
        )
        chip_items.append(
            f'<a class="app-chip{aktif}" style="{st}" href="../{s}/">'
            f'{img_ikon_app(item, prefix="../", cls="app-icon mini")}'
            f'{html.escape(item["nama"]["en"])}</a>'
        )

    sidebar = (
        '<aside class="sidebar-apps" aria-label="Apps">'
        f'<p class="side-judul">{ico("grid")}{dua_bahasa("Semua aplikasi", "All apps", "span")}</p>'
        f'<div class="side-list">{"".join(side_items)}</div>'
        '</aside>'
    )
    chips_mobile = f'<div class="app-chips-mobile">{"".join(chip_items)}</div>' if len(all_apps) > 1 else ""

    breadcrumb = f'<a class="breadcrumb" href="../">{ico("arrow_left")}{dua_bahasa("Semua aplikasi", "All apps", "span")}</a>'
    hero = (
        '<section class="app-hero"><div class="app-hero-row">'
        '<div class="app-hero-id">'
        f'{img_ikon_app(app, prefix="../", cls="app-icon lg")}'
        '<div>'
        f'<h1>{html.escape(nama["id"] or nama["en"])}</h1>'
        f'<p class="ringkas">{dua_bahasa(html.escape(app["ringkas"]["id"]), html.escape(app["ringkas"]["en"]), "span")}</p>'
        '<div class="badges">'
        + (f'<span class="badge b-app">{ico("tag")}{versi}</span>' if versi else "")
        + f'<span class="badge b-android">{ico("android")}Android 8+</span>'
        + f'<span class="badge b-sky">{ico("lock")}{dua_bahasa("Langsung", "Direct", "span")}</span>'
        '</div></div></div>'
        '<div class="app-aksi">'
        f'{dua_bahasa(tombol_id, tombol_en, "span")}'
        + (f'<p class="versi">{ico("calendar")}{dua_bahasa(f"Versi {versi}{sep_id}", f"Version {versi}{sep_en}", "span")}</p>' if versi else "")
        + '</div></div></section>'
    )

    toc_id = (app.get("toc") or {}).get("id", "")
    toc_en = (app.get("toc") or {}).get("en", "")
    ada_toc = bool(toc_id or toc_en)
    toc_mobile = ""
    toc_desktop = ""
    if ada_toc:
        toc_mobile = (
            '<details class="toc-mobile">'
            f'<summary>{ico("list")}{dua_bahasa("Daftar isi", "Contents", "span")}</summary>'
            f'{dua_bahasa(toc_id, toc_en)}'
            '</details>'
        )
        toc_desktop = (
            '<aside class="toc-desktop" aria-label="Table of contents">'
            f'<p class="side-judul">{ico("list")}{dua_bahasa("Daftar isi", "Contents", "span")}</p>'
            f'{dua_bahasa(toc_id, toc_en)}'
            '</aside>'
        )
    else:
        toc_desktop = '<aside class="toc-desktop" aria-hidden="true"></aside>'

    bawah = (
        '<div class="doc-bawah">'
        f'<a href="../">{ico("arrow_left")}{dua_bahasa("Semua aplikasi", "All apps", "span")}</a>'
        f'<a href="#atas">{ico("arrow_up")}{dua_bahasa("Kembali ke atas", "Back to top", "span")}</a>'
        '</div>'
    )
    isi = (
        f'<div class="docs-shell">{sidebar}'
        f'<div class="docs-main">{chips_mobile}{breadcrumb}{hero}{toc_mobile}'
        f'{buku_panduan(app["panduan"]["id"], app["panduan"]["en"])}'
        f'{bawah}</div>{toc_desktop}</div>'
    )
    judul = f'{app["nama"]["en"]} — runee.fun'
    (out_dir / slug / "index.html").write_text(halaman(judul, isi, akar="../", head_extra=head_extra), encoding="utf-8")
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


PANDUAN_UMUM_ID = """
## Memulai Cepat

Selamat datang di **runee.fun**. Semua aplikasi dirancang ringan, rapi, dan fokus pada satu fungsi utama tanpa iklan maupun pelacak.

!!! info "Ringkasan Cepat"
    Cukup pilih aplikasi dari beranda, unduh berkas pemasangan dari halaman aplikasi tersebut, lalu buka untuk mulai memasang.

| Langkah | Tindakan | Status |
| --- | --- | --- |
| 1. Pilih aplikasi | Buka beranda dan ketuk kartu aplikasi yang dibutuhkan | Otomatis |
| 2. Unduh | Ketuk tombol **Unduh** pada halaman aplikasi | Tersedia |
| 3. Pasang | Buka berkas hasil unduhan dan ikuti petunjuk layar | Otomatis |
| 4. Perbarui | Kunjungi kembali halaman aplikasi untuk versi terbaru | Opsional |

## Pemasangan

### Persyaratan Perangkat

| Komponen | Kebutuhan | Keterangan |
| --- | --- | --- |
| Sistem operasi | Android 8 atau lebih baru | Kompatibel dengan ponsel modern |
| Koneksi internet | Opsional | Hanya diperlukan saat mengunduh atau sinkron |
| Akun wajib | Tidak | Langsung pakai setelah dipasang |
| Iklan dan pelacak | Tidak | Pengalaman bersih dan hemat daya |

### Langkah Memasang

1. Buka halaman aplikasi yang ingin dipasang.
2. Ketuk tombol unduh berwarna di bagian atas halaman.
3. Setelah selesai, buka berkas dari panel notifikasi atau pengelola berkas.
4. Jika Android meminta izin pemasangan dari browser, aktifkan sementara untuk melanjutkan.
5. Ketuk **Pasang**, tunggu selesai, lalu buka aplikasi.

!!! tip "Saran Keamanan"
    Selalu unduh langsung dari tautan resmi di **runee.fun** agar versi yang terpasang tetap aman dan mutakhir.

## Pembaruan Aplikasi

Saat versi baru tersedia, kamu tidak perlu menghapus aplikasi lama terlebih dahulu.

1. Buka halaman aplikasi di **runee.fun** dan periksa label versi di bagian atas.
2. Unduh versi terbaru lalu buka berkasnya.
3. Android akan memperbarui aplikasi secara langsung tanpa menghapus data yang sudah tersimpan.

!!! warning "Jika Pemasangan Gagal"
    Pastikan ruang penyimpanan cukup dan versi baru berasal dari sumber resmi yang sama dengan aplikasi sebelumnya.

## Izin dan Privasi

Setiap aplikasi hanya meminta izin yang benar-benar diperlukan oleh fungsinya.

| Jenis Izin | Kapan Diminta | Sifat |
| --- | --- | --- |
| Penyimpanan / Folder | Saat kamu memilih folder cadangan atau sinkron | Opsional |
| Internet | Hanya pada aplikasi yang terhubung ke layanan online | Terbatas |
| Akses sistem khusus | Hanya bila fitur inti aplikasi membutuhkannya | Opsional |

!!! note "Bahasa dan Tampilan"
    Semua aplikasi otomatis mengikuti bahasa perangkat (**Indonesia** atau **English**) dan tema sistem (**Terang** atau **Gelap**) tanpa pengaturan tambahan.

## Masalah Umum

### Unduhan Tidak Berjalan

- Periksa koneksi internet dan coba muat ulang halaman.
- Coba buka tautan menggunakan browser lain bila pengunduh bawaan terhenti.

### Pemasangan Ditolak Sistem

- Pastikan sistem Android minimal versi 8.
- Pastikan ruang penyimpanan internal masih cukup lega.
- Aktifkan izin pemasangan dari browser pada pengaturan perangkat.

### Aplikasi Terasa Lambat atau Tampilan Tidak Sesuai

- Tutup aplikasi lalu buka kembali.
- Pastikan sudah menggunakan versi terbaru dari halaman aplikasi.
- Periksa pengaturan bahasa atau tema gelap pada perangkat.

## Kontak dan Bantuan

Menemukan kendala atau punya saran fitur? Hubungi langsung melalui email resmi **abdulkarim94786@gmail.com** dengan menyebutkan:

1. Nama aplikasi dan versi yang tampil di halaman unduh.
2. Jenis perangkat dan versi Android.
3. Langkah singkat agar kendala mudah diperiksa.
"""

PANDUAN_UMUM_EN = """
## Quick Start

Welcome to **runee.fun**. Every app is lightweight, clean, and built for a single clear purpose with no ads or trackers.

!!! info "At a Glance"
    Pick an app from the home page, download the installer from its dedicated page, and open it to get started right away.

| Step | Action | Status |
| --- | --- | --- |
| 1. Choose an app | Open the home page and tap the app card you need | Automatic |
| 2. Download | Tap the **Download** button on the app page | Available |
| 3. Install | Open the downloaded file and follow the screen prompts | Automatic |
| 4. Update | Revisit the app page whenever a newer version arrives | Optional |

## Installation

### Device Requirements

| Component | Requirement | Notes |
| --- | --- | --- |
| Operating system | Android 8 or newer | Works on modern phones |
| Internet access | Optional | Only needed for downloads or sync features |
| Required account | No | Ready to use immediately |
| Ads and trackers | No | Clean and battery-friendly |

### Install Steps

1. Open the page of the app you want to install.
2. Tap the colored download button near the top.
3. Once finished, open the file from your notification shade or file manager.
4. If Android asks to allow installs from your browser, enable it temporarily to continue.
5. Tap **Install**, wait a moment, and launch the app.

!!! tip "Safety Tip"
    Always download directly from official links on **runee.fun** to stay safe and up to date.

## Updating Apps

When a new release appears, you do not need to remove the previous version first.

1. Open the app page on **runee.fun** and check the version badge at the top.
2. Download the latest file and open it.
3. Android updates the app in place while keeping your existing data intact.

!!! warning "If an Update Fails"
    Verify that you have enough free storage and that the file comes from the same official source as your current app.

## Permissions and Privacy

Each app requests only the permissions directly required by its core feature.

| Permission Type | When Requested | Nature |
| --- | --- | --- |
| Storage / Folder | When you pick a backup or sync folder | Optional |
| Internet | Only for apps that connect to online services | Limited |
| Special system access | Only when a core feature requires it | Optional |

!!! note "Language and Theme"
    Every app automatically follows your device language (**Indonesian** or **English**) and system theme (**Light** or **Dark**) with zero extra setup.

## Troubleshooting

### Download Does Not Start

- Check your internet connection and refresh the page.
- Try opening the link in a different browser if the default downloader pauses.

### Installation Blocked by System

- Confirm your device runs Android 8 or newer.
- Free up internal storage space if memory is low.
- Allow installation from your browser in system settings.

### App Feels Slow or Looks Off

- Close and reopen the app.
- Make sure you are running the latest version from its app page.
- Check your device language and dark theme settings.

## Contact and Support

Found an issue or have an idea? Reach out via **abdulkarim94786@gmail.com** and include:

1. App name and version shown on its download page.
2. Device model and Android version.
3. Short steps describing what happened.
"""


def bangun_panduan_umum(apps, out_dir):
    panduan_id, toc_id = render_md_dan_toc(PANDUAN_UMUM_ID, prefix="id-")
    panduan_en, toc_en = render_md_dan_toc(PANDUAN_UMUM_EN, prefix="en-")

    # Tambah tabel daftar aplikasi otomatis di akhir Panduan Umum.
    if apps:
        baris_id = ["", "## Daftar Aplikasi Aktif", "", "| Aplikasi | Versi | Ringkasan | Status |", "| --- | --- | --- | --- |"]
        baris_en = ["", "## Active Apps Directory", "", "| App | Version | Summary | Status |", "| --- | --- | --- | --- |"]
        for a in apps:
            tag = (a.get("rilis") or {}).get("tag_name", "-")
            baris_id.append(f'| [{a["nama"]["en"]}](../{a["slug"]}/) | `{tag}` | {a["ringkas"]["id"]} | Tersedia |')
            baris_en.append(f'| [{a["nama"]["en"]}](../{a["slug"]}/) | `{tag}` | {a["ringkas"]["en"]} | Available |')
        extra_id, extra_toc_id = render_md_dan_toc(PANDUAN_UMUM_ID + "\n" + "\n".join(baris_id), prefix="id-")
        extra_en, extra_toc_en = render_md_dan_toc(PANDUAN_UMUM_EN + "\n" + "\n".join(baris_en), prefix="en-")
        panduan_id, toc_id = extra_id, extra_toc_id
        panduan_en, toc_en = extra_en, extra_toc_en

    al, ad, soft_l, soft_d, grad = ("#4F46E5", "#818CF8", "#EEF2FF", "rgba(129,140,248,.16)", "linear-gradient(135deg,#4F46E5 0%,#0EA5E9 55%,#10B981 100%)")
    head_extra = (
        f'<style>:root{{--app-accent:{ad};--app-soft:{soft_d};--app-grad:{grad}}}</style>'
    )
    side_items = []
    for item in apps:
        s = item["slug"]
        tag = html.escape((item.get("rilis") or {}).get("tag_name", ""))
        side_items.append(
            f'<a class="side-item" style="{style_aksen(s)}" href="../{s}/">'
            f'{img_ikon_app(item, prefix="../", cls="app-icon mini")}'
            f'<span>{html.escape(item["nama"]["en"])}' + (f'<small>{tag}</small>' if tag else "") + '</span></a>'
        )
    sidebar = (
        '<aside class="sidebar-apps" aria-label="Apps">'
        f'<p class="side-judul">{ico("grid")}{dua_bahasa("Semua aplikasi", "All apps", "span")}</p>'
        f'<div class="side-list">{"".join(side_items)}</div>'
        '</aside>'
    )
    breadcrumb = f'<a class="breadcrumb" href="../">{ico("arrow_left")}{dua_bahasa("Beranda", "Home", "span")}</a>'
    hero = (
        '<section class="app-hero"><div class="app-hero-row">'
        '<div class="app-hero-id">'
        f'<span class="app-icon lg fallback" aria-hidden="true">{IKON["book"]}</span>'
        '<div>'
        f'<h1>{dua_bahasa("Panduan Umum", "General Guide", "span")}</h1>'
        f'<p class="ringkas">{dua_bahasa("Panduan lengkap pemasangan, pembaruan, izin, privasi, dan pemecahan masalah semua aplikasi runee.fun.", "Complete guide to installing, updating, permissions, privacy, and troubleshooting across all runee.fun apps.", "span")}</p>'
        '<div class="badges">'
        f'<span class="badge b-app">{ico("sparkles")}{dua_bahasa("Terstruktur", "Structured", "span")}</span>'
        f'<span class="badge b-android">{ico("android")}Android 8+</span>'
        f'<span class="badge b-sky">{ico("globe")}ID / EN</span>'
        '</div></div></div></div></section>'
    )
    toc_mobile = (
        '<details class="toc-mobile">'
        f'<summary>{ico("list")}{dua_bahasa("Daftar isi", "Contents", "span")}</summary>'
        f'{dua_bahasa(toc_id, toc_en)}</details>'
    )
    toc_desktop = (
        '<aside class="toc-desktop" aria-label="Table of contents">'
        f'<p class="side-judul">{ico("list")}{dua_bahasa("Daftar isi", "Contents", "span")}</p>'
        f'{dua_bahasa(toc_id, toc_en)}</aside>'
    )
    bawah = (
        '<div class="doc-bawah">'
        f'<a href="../">{ico("arrow_left")}{dua_bahasa("Beranda", "Home", "span")}</a>'
        f'<a href="#atas">{ico("arrow_up")}{dua_bahasa("Kembali ke atas", "Back to top", "span")}</a>'
        '</div>'
    )
    isi = (
        f'<div class="docs-shell">{sidebar}'
        f'<div class="docs-main">{breadcrumb}{hero}{toc_mobile}'
        f'{buku_panduan(panduan_id, panduan_en)}'
        f'{bawah}</div>{toc_desktop}</div>'
    )
    (out_dir / "panduan").mkdir(parents=True, exist_ok=True)
    (out_dir / "panduan" / "index.html").write_text(
        halaman("Panduan Umum — runee.fun", isi, akar="../", head_extra=head_extra),
        encoding="utf-8",
    )


def bangun_index(apps, out_dir):
    kartu = []
    for app in apps:
        slug = app["slug"]
        tag = html.escape((app.get("rilis") or {}).get("tag_name", ""))
        st = style_aksen(slug)
        kartu.append(
            f'<a class="kartu" style="{st}" href="{slug}/">'
            '<div class="kartu-top">'
            f'{img_ikon_app(app, prefix="", cls="app-icon")}'
            '<div class="kartu-meta">'
            f'<strong>{html.escape(app["nama"]["en"])}</strong>'
            '<div class="badges">'
            + (f'<span class="badge b-app">{ico("tag")}{tag}</span>' if tag else "")
            + f'<span class="badge b-android">{ico("android")}Android</span>'
            '</div></div></div>'
            f'<p class="kartu-desc">{dua_bahasa(html.escape(app["ringkas"]["id"]), html.escape(app["ringkas"]["en"]), "span")}</p>'
            f'<div class="kartu-foot">{dua_bahasa("Unduh & panduan", "Download & guide", "span")}{ico("arrow_right")}</div>'
            '</a>'
        )
    if not kartu:
        kartu.append(f'<p class="ringkas">{dua_bahasa("Belum ada aplikasi.", "No apps yet.", "span")}</p>')

    hero = (
        '<section class="hero">'
        f'<div class="hero-kicker">{ico("sparkles")}{dua_bahasa("Ringan, bersih, tanpa pelacak", "Lightweight, clean, zero trackers", "span")}</div>'
        f'<h1><span class="grad">runee.fun</span></h1>'
        f'<p>{dua_bahasa("Aplikasi kecil untuk satu tujuan — lengkap dengan ikon asli, panduan terstruktur, dan unduhan langsung.", "Small apps built for one purpose each — with real icons, structured guides, and direct downloads.", "span")}</p>'
        '<div class="hero-chips">'
        f'<span class="chip c-emerald">{ico("android")}Android 8+</span>'
        f'<span class="chip c-indigo">{ico("zap")}{dua_bahasa("Ringan & cepat", "Fast & lightweight", "span")}</span>'
        f'<span class="chip c-sky">{ico("globe")}{dua_bahasa("Bahasa otomatis ID/EN", "Auto ID/EN language", "span")}</span>'
        f'<span class="chip c-violet">{ico("sunmoon")}{dua_bahasa("Terang & gelap", "Light & dark", "span")}</span>'
        f'<span class="chip c-amber">{ico("book")}{dua_bahasa("Panduan & tabel otomatis", "Guides & auto tables", "span")}</span>'
        '</div>'
        '<div class="hero-cta-row">'
        f'<a class="tombol-ghost" href="panduan/">{ico("book")}{dua_bahasa("Baca Panduan Umum", "Read General Guide", "span")}{ico("arrow_right")}</a>'
        f'<a class="tombol-ghost" href="privacy.html">{ico("shield")}{dua_bahasa("Kebijakan Privasi", "Privacy Policy", "span")}</a>'
        '</div>'
        '<div class="bg-picker" role="group" aria-label="Wallpaper">'
        f'<button type="button" class="bg-dot aktif" data-bg="0">{ico("palette")}01</button>'
        f'<button type="button" class="bg-dot" data-bg="1">{ico("palette")}02</button>'
        f'<button type="button" class="bg-dot" data-bg="2">{ico("palette")}03</button>'
        '</div></section>'
    )
    toolbar = (
        '<div class="toolbar">'
        f'<h2>{ico("grid")}{dua_bahasa(f"Aplikasi ({len(apps)})", f"Apps ({len(apps)})", "span")}</h2>'
        f'<div class="search-wrap">{ico("search")}'
        '<input id="cari-app" class="search-input" type="search" placeholder="Cari aplikasi / Search apps..." aria-label="Search apps">'
        '</div></div>'
    )
    kosong = f'<p id="kosong-cari" class="kosong-cari">{dua_bahasa("Tidak ada aplikasi yang cocok.", "No matching apps found.", "span")}</p>'

    # Tabel perbandingan cepat otomatis di beranda (berwarna + status pill).
    overview = ""
    if apps:
        rows_id = ["| Aplikasi | Versi | Rilis | Status |", "| --- | --- | --- | --- |"]
        rows_en = ["| App | Version | Released | Status |", "| --- | --- | --- | --- |"]
        for a in apps:
            rel = a.get("rilis") or {}
            tag = rel.get("tag_name", "-")
            w_id = format_rilis(rel.get("published_at"), "id") or "-"
            w_en = format_rilis(rel.get("published_at"), "en") or "-"
            rows_id.append(f'| [{a["nama"]["en"]}]({a["slug"]}/) | `{tag}` | {w_id} | Tersedia |')
            rows_en.append(f'| [{a["nama"]["en"]}]({a["slug"]}/) | `{tag}` | {w_en} | Available |')
        tbl_id = render_md("\n".join(rows_id), prefix="home-id-")
        tbl_en = render_md("\n".join(rows_en), prefix="home-en-")
        overview = (
            '<section class="overview-box">'
            '<div class="overview-head">'
            f'<h2>{ico("list")}{dua_bahasa("Ringkasan Rilis & Status", "Release & Status Overview", "span")}</h2>'
            f'<a class="tombol-ghost" href="panduan/">{ico("book")}{dua_bahasa("Panduan lengkap", "Full guide", "span")}</a>'
            '</div>'
            f'{dua_bahasa(tbl_id, tbl_en)}'
            '</section>'
        )

    isi = hero + toolbar + f'<section class="grid">{"".join(kartu)}</section>' + kosong + overview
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

    icon_bytes = ambil_ikon_apk(client, owner, repo)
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
        "icon_bytes": icon_bytes,
        "has_icon": bool(icon_bytes),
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
            ikon_info = "ikon OK" if app.get("has_icon") else "ikon fallback"
            print(f"OK     {repo}: {app['rilis'].get('tag_name')} -> /{app['slug']}/ ({ikon_info})")
            apps.append(app)

    if not apps:
        return apps  # jangan menimpa situs bila tidak ada aplikasi
    apps.sort(key=lambda a: (a["urutan"], a["slug"]))
    for app in apps:
        bangun_halaman_app(app, out_dir, all_apps=apps)
    bangun_panduan_umum(apps, out_dir)
    bangun_index(apps, out_dir)

    # Berkas statis publik minimal untuk situs.
    assets = out_dir / "assets"
    (assets / "fonts").mkdir(parents=True, exist_ok=True)
    for f in ("geist_regular.ttf", "geist_medium.ttf", "geist_mono_regular.ttf"):
        salin(ROOT / "assets" / "fonts" / f, assets / "fonts" / f)
    bg_src = ROOT / "assets" / "bg"
    if bg_src.exists():
        (assets / "bg").mkdir(parents=True, exist_ok=True)
        for f in sorted(bg_src.glob("bg-*.jpg")):
            salin(f, assets / "bg" / f.name)
    for berkas in ("privacy.html", "CNAME"):
        src = ROOT / berkas
        if src.exists():
            salin(src, out_dir / berkas)
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")
    return apps


def cek(out_dir: Path, apps):
    galat = []
    wajib = ["index.html", "panduan/index.html", "privacy.html", "CNAME", ".nojekyll", "autosync.html",
             "assets/fonts/geist_regular.ttf", "assets/fonts/geist_mono_regular.ttf",
             "assets/bg/bg-1.jpg", "assets/bg/bg-2.jpg", "assets/bg/bg-3.jpg"]
    for app in apps:
        wajib += [f"{app['slug']}/index.html"]
        if app.get("has_icon"):
            wajib += [f"{app['slug']}/icon.png"]
    for berkas in wajib:
        if not (out_dir / berkas).exists():
            galat.append(f"hilang: {berkas}")
    idx_teks = (out_dir / "index.html").read_text(encoding="utf-8")
    for app in apps:
        teks = (out_dir / app["slug"] / "index.html").read_text(encoding="utf-8")
        if app["apk"] not in teks:
            galat.append(f"tautan APK tidak ada di {app['slug']}")
        if "<script" not in teks or "data-l" not in teks:
            galat.append(f"skrip bahasa tidak ada di {app['slug']}")
        if app.get("has_icon") and f'{app["slug"]}/icon.png' not in idx_teks:
            galat.append(f"ikon APK tidak tampil di beranda untuk {app['slug']}")
        if 'class="katalog"' in teks or "data-salin=" in teks or "screenshot.png" in teks:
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
