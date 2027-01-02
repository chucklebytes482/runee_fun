#!/usr/bin/env python3
"""Uji regresi situs runee.fun: tema gelap saja, wallpaper, kartu lurus, anti-scroll-refresh, TOC bernomor."""
import tempfile
import unittest
from pathlib import Path

import bangun_situs

PNG_DUMMY = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24


class TestPeriksaIstilah(unittest.TestCase):
    def test_istilah_teknis_ditolak(self):
        for teks in (
            "disimpan terenkripsi lokal di Android Keystore",
            "model tercepat untuk building APK",
            "cocokkan SHA-256 sertifikat",
        ):
            with self.subTest(teks=teks):
                with self.assertRaises(bangun_situs.PanduanTerlarang):
                    bangun_situs.periksa_istilah("keyboard", "id", teks)

    def test_panduan_panjang_ditolak(self):
        with self.assertRaises(bangun_situs.PanduanTerlarang):
            bangun_situs.periksa_panjang("keyboard", "id", "\n".join(["x"] * 601))
        bangun_situs.periksa_panjang("keyboard", "id", "\n".join(["x"] * 600))

    def test_teks_pengguna_lolos(self):
        bangun_situs.periksa_istilah(
            "keyboard", "id",
            "disimpan terenkripsi di perangkat, tidak ikut cadangan")
        bangun_situs.periksa_istilah(
            "coder", "en",
            "the verified fastest stable complete model for building apps")

    def test_panduan_umum_bebas_istilah_terlarang(self):
        bangun_situs.periksa_istilah("runee_fun", "id", bangun_situs.PANDUAN_UMUM_ID)
        bangun_situs.periksa_istilah("runee_fun", "en", bangun_situs.PANDUAN_UMUM_EN)


class TestHalamanPanduanMarkdown(unittest.TestCase):
    def test_halaman_app_paginasi_stabil_toc_bernomor_dan_tema_gelap(self):
        panduan_id, toc_id = bangun_situs.render_md_dan_toc(
            '## Pasang\n\n### Langkah\n\n!!! tip "Aman"\n    Unduh dari situs resmi.\n\n'
            '| Fitur | Status |\n| --- | --- |\n| Tema gelap | Ya |\n| Iklan | Tidak |\n\n'
            '## Pakai\n\nMulai cepat.',
            prefix="id-",
        )
        panduan_en, toc_en = bangun_situs.render_md_dan_toc(
            '## Install\n\n### Steps\n\n!!! info "Info"\n    Download from the official site.\n\n## Use\n\nQuick start.',
            prefix="en-",
        )
        app = {
            "slug": "inspect",
            "repo_full": "chucklebytes482/inspect",
            "nama": {"id": "Inspect", "en": "Inspect"},
            "ringkas": {"id": "Panduan singkat.", "en": "Short guide."},
            "panduan": {"id": panduan_id, "en": panduan_en},
            "toc": {"id": toc_id, "en": toc_en},
            "icon_bytes": PNG_DUMMY,
            "has_icon": True,
            "apk": "https://example.invalid/inspect.apk",
            "rilis": {"tag_name": "v1.0.0", "published_at": "2027-01-02T00:00:00Z"},
            "katalog": [{"title": "Tab Repo", "path": "app/GithubBrowserScreen.kt"}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "inspect").mkdir()
            (out / "inspect" / "katalog.json").write_text("{}", encoding="utf-8")
            (out / "inspect" / "screenshot.png").write_bytes(b"lama")
            (out / "inspect" / "ikon.png").write_bytes(b"lama")
            bangun_situs.bangun_halaman_app(app, out, all_apps=[app])
            teks = (out / "inspect" / "index.html").read_text(encoding="utf-8")
            self.assertTrue((out / "inspect" / "icon.png").exists())
            self.assertFalse((out / "inspect" / "katalog.json").exists())
            self.assertFalse((out / "inspect" / "screenshot.png").exists())
            self.assertFalse((out / "inspect" / "ikon.png").exists())
        # Paginasi stabil (tahan resize tinggi address bar HP saat scroll)
        self.assertIn('class="jendela-halaman"', teks)
        self.assertIn("btn-prev", teks)
        self.assertIn("btn-next", teks)
        self.assertIn("indikator-hal", teks)
        self.assertIn("rel-kemajuan", teks)
        self.assertIn("refHeight*0.70", teks)
        self.assertIn("Math.abs(window.innerWidth-lastWidth)<=24", teks)
        self.assertNotIn("ukurDanBagi", teks)
        self.assertIn("function offsetHeader()", teks)
        self.assertIn("function gulirKeEl(el)", teks)
        self.assertNotIn("scrollIntoView", teks)
        self.assertNotIn("-78;", teks)
        self.assertLess(teks.index("det.removeAttribute('open')"), teks.index("tampil(anchorMap[id],false)"))
        self.assertIn('grid-template-areas:"ind ind" "prev next"', teks)
        # Daftar isi bernomor + subbab berbutir
        self.assertIn('class="toc daftar-isi"', teks)
        self.assertIn('<span class="toc-num">01</span>', teks)
        self.assertIn('<span class="toc-num">02</span>', teks)
        self.assertIn('<ul class="toc-sub">', teks)
        self.assertIn('<span class="h2-num">01</span>', teks)
        # Tema gelap saja + bebas tilt/selotip header
        self.assertIn('<meta name="color-scheme" content="dark">', teks)
        self.assertNotIn("prefers-color-scheme", teks)
        self.assertNotIn("perspective(680px)", teks)
        self.assertNotIn("rotateZ(", teks)
        self.assertNotIn(".merek::before", teks)
        # Wallpaper z-index aman
        self.assertIn("body{background:transparent!important", teks)
        self.assertIn(".bg-stage{position:fixed;inset:0;z-index:0", teks)
        self.assertNotIn("z-index:-2", teks)
        self.assertNotIn("z-index:-1", teks)
        # Ikon APK, admonition, status pill, branding 2 baris
        self.assertIn("h2-ico hi-emerald", teks)
        self.assertIn("admonition tip", teks)
        self.assertIn("st-pill st-ok", teks)
        self.assertIn("st-pill st-no", teks)
        self.assertIn("sidebar-apps", teks)
        self.assertIn("../inspect/icon.png", teks)
        self.assertIn('class="merek-nama" href="../">runee.fun</a>', teks)
        self.assertIn('href="mailto:abdulkarim94786@gmail.com"', teks)
        self.assertIn("white-space:nowrap", teks)
        self.assertNotIn('class="katalog"', teks)
        self.assertNotIn("data-salin=", teks)
        self.assertNotIn("screenshot.png", teks)

    def test_toc_kosong_bila_heading_kurang_dari_dua(self):
        _, toc_html = bangun_situs.render_md_dan_toc("## Tunggal\n\nHanya satu bagian.", prefix="id-")
        self.assertEqual(toc_html, "")

    def test_render_md_tanpa_gambar(self):
        html_md = bangun_situs.render_md("## Pasang\n\n![tangkapan](gambar.png)\n\nTeks.")
        self.assertNotIn("<img", html_md)
        self.assertIn("Teks.", html_md)

    def test_beranda_dan_panduan_umum_lengkap(self):
        apps = [{
            "slug": "inspect",
            "nama": {"id": "Inspect", "en": "Inspect"},
            "ringkas": {"id": "Ringkasan ID.", "en": "EN summary."},
            "icon_bytes": PNG_DUMMY,
            "has_icon": True,
            "rilis": {"tag_name": "v1.0.0", "published_at": "2027-01-02T00:00:00Z"},
        }]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            bangun_situs.bangun_panduan_umum(apps, out)
            bangun_situs.bangun_index(apps, out)
            idx = (out / "index.html").read_text(encoding="utf-8")
            pnd = (out / "panduan" / "index.html").read_text(encoding="utf-8")
        self.assertIn('class="merek-nama" href="./">runee.fun</a>', idx)
        self.assertIn('href="mailto:abdulkarim94786@gmail.com"', idx)
        self.assertIn("inspect/icon.png", idx)
        self.assertNotIn('id="cari-app"', idx)
        self.assertNotIn("search-input", idx)
        self.assertNotIn('<section class="overview-box">', idx)
        self.assertNotIn("Ringkasan Rilis", idx)
        self.assertNotIn('<div class="hero-chips">', idx)
        self.assertNotIn('<div class="hero-cta-row">', idx)
        self.assertIn('class="bg-stage"', idx)
        self.assertIn("assets/bg/bg-1.jpg", idx)
        self.assertIn("assets/bg/bg-2.jpg", idx)
        self.assertIn("assets/bg/bg-3.jpg", idx)
        self.assertIn('class="bg-picker"', idx)
        self.assertNotIn("prefers-color-scheme", idx)
        self.assertIn("grid-template-columns:repeat(4,minmax(0,1fr))", idx)
        self.assertIn(".kartu{background:rgba(11,17,32,.36)", idx)
        self.assertIn(".kartu-foot{border-top:0", idx)
        self.assertIn("border-bottom:0;box-shadow:none", idx)
        self.assertIn("background:none;border:0;border-radius:0;padding:0", idx)
        self.assertIn(".app-hero,.overview-box{background:rgba(9,13,24,.22)", idx)
        self.assertIn(".app-hero::after{display:none}", idx)
        self.assertIn("background:rgba(9,13,24,.22);backdrop-filter:blur(5px)", pnd)
        self.assertIn("text-shadow:0 1px 6px rgba(0,0,0,.78)", pnd)
        self.assertNotIn("<footer>", idx)
        self.assertNotIn("<footer>", pnd)
        self.assertNotIn("footer-links", idx)
        self.assertIn("main{padding:8px 0 36px}", idx)
        self.assertIn(".kartu{padding:16px;gap:11px;border-radius:0;border-left:0;border-right:0}", idx)
        self.assertIn("admonition info", pnd)
        self.assertIn("jendela-halaman", pnd)
        self.assertIn("toc-num", pnd)
        self.assertIn("Daftar Aplikasi Aktif", pnd)


if __name__ == "__main__":
    unittest.main()
