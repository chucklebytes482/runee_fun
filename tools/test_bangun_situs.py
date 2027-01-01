#!/usr/bin/env python3
"""Uji regresi pemindai istilah panduan situs (stddev/09-situs.md §8).

Panduan pengguna yang memuat istilah teknis terlarang membuat
bangun_situs gagal; pemindai harus tetap menangkapnya dan teks
pengguna biasa harus lolos.
"""
import unittest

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


if __name__ == "__main__":
    unittest.main()
