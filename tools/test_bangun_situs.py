#!/usr/bin/env python3
"""Uji regresi pemindai istilah panduan situs (stddev/09-situs.md §8).

Panduan pengguna yang memuat istilah teknis terlarang membuat
bangun_situs gagal; pemindai harus tetap menangkapnya dan teks
pengguna biasa harus lolos.
"""
import tempfile
import unittest
from pathlib import Path

import bangun_situs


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
            bangun_situs.periksa_panjang("keyboard", "id", "\n".join(["x"] * 46))
        bangun_situs.periksa_panjang("keyboard", "id", "\n".join(["x"] * 45))

    def test_teks_pengguna_lolos(self):
        bangun_situs.periksa_istilah(
            "keyboard", "id",
            "disimpan terenkripsi di perangkat, tidak ikut cadangan")
        bangun_situs.periksa_istilah(
            "coder", "en",
            "the verified fastest stable complete model for building apps")


class TestHalamanPanduanMarkdown(unittest.TestCase):
    def test_halaman_cukup_panduan_teks_markdown_rapi(self):
        app = {
            "slug": "inspect",
            "repo_full": "chucklebytes482/inspect",
            "nama": {"id": "Inspect", "en": "Inspect"},
            "ringkas": {"id": "Panduan singkat.", "en": "Short guide."},
            "panduan": {
                "id": bangun_situs.render_md("## Pasang\n\n- Unduh aplikasi.\n- Buka aplikasi."),
                "en": bangun_situs.render_md("## Install\n\n- Download the app.\n- Open the app."),
            },
            "apk": "https://example.invalid/inspect.apk",
            "rilis": {"tag_name": "v1.0.0", "published_at": "2027-01-02T00:00:00Z"},
            # Data katalog lama tidak boleh ikut tampil di situs.
            "katalog": [{"title": "Tab Repo", "path": "app/GithubBrowserScreen.kt"}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "inspect").mkdir()
            (out / "inspect" / "katalog.json").write_text("{}", encoding="utf-8")
            (out / "inspect" / "screenshot.png").write_bytes(b"lama")
            (out / "inspect" / "ikon.png").write_bytes(b"lama")
            bangun_situs.bangun_halaman_app(app, out)
            teks = (out / "inspect" / "index.html").read_text(encoding="utf-8")
            self.assertFalse((out / "inspect" / "katalog.json").exists())
            self.assertFalse((out / "inspect" / "screenshot.png").exists())
            self.assertFalse((out / "inspect" / "ikon.png").exists())
        self.assertIn('<div class="panduan">', teks)
        self.assertIn("<h2>Pasang</h2>", teks)
        self.assertIn("<li>Unduh aplikasi.</li>", teks)
        self.assertNotIn('class="katalog"', teks)
        self.assertNotIn("data-salin=", teks)
        self.assertNotIn("screenshot.png", teks)
        self.assertNotIn("GithubBrowserScreen.kt", teks)
        self.assertNotIn("<img", teks)

    def test_render_md_tanpa_gambar(self):
        html_md = bangun_situs.render_md("## Pasang\n\n![tangkapan](gambar.png)\n\nTeks.")
        self.assertNotIn("<img", html_md)
        self.assertIn("Teks.", html_md)


if __name__ == "__main__":
    unittest.main()
