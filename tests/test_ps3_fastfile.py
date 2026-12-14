# -*- coding: utf-8 -*-
"""Testes do motor dos FastFiles do PS3 (ps3_fastfile.py).

Rodar:  python -m unittest discover -s tests -v
Os testes com arquivos reais usam a pasta 'Arquivos .ff do ps3' ao lado do projeto (ou a variável PS3_FF_DIR)
e são pulados se ela não existir."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import ps3_fastfile as P  # noqa: E402

FF_DIR = os.environ.get("PS3_FF_DIR") or os.path.join(os.path.dirname(ROOT), "Arquivos .ff do ps3")


def _ff(name):
    path = os.path.join(FF_DIR, name + ".ff")
    if not os.path.isfile(path):
        raise unittest.SkipTest(f"{path} não encontrado")
    with open(path, "rb") as f:
        return f.read()


class TestHelpers(unittest.TestCase):
    def test_alias_roundtrip(self):
        for off in (0, 1, 0x12345, 0x1FFFFFFE):
            v = P.make_alias(off)
            self.assertTrue(P.is_alias(v))
            self.assertEqual(P.alias_offset(v), off)

    def test_subset_exact(self):
        idx, got = P._subset_exact([5, 7, 11, 3], 10)
        self.assertEqual(got, 10)
        self.assertEqual(sum([5, 7, 11, 3][i] for i in idx), 10)

    def test_str_escape(self):
        txt = 'Linha 1\nDiga "oi" \\ fim'
        self.assertEqual(P.str_value_to_game_text(P.escape_str_value(txt)), txt)

    def test_block_roundtrip(self):
        data = bytes(range(256)) * 256
        self.assertEqual(P.inflate_block(P.deflate_block(data)), data)


class TestRealFiles(unittest.TestCase):
    def test_no_change_is_identical(self):
        data = _ff("code_post_gfx")
        out, rep = P.patch_ff_bytes(data, {})
        _v, z1, _b = P.decompress_ff_bytes(data)
        _v, z2, _b = P.decompress_ff_bytes(out)
        self.assertEqual(z1, z2)

    def test_translate_code_post_gfx(self):
        data = _ff("code_post_gfx")
        tr = {"MENU_JOIN_GAME1": "Entrar no Jogo", "MENU_RESUMEGAME": "Continuar Jogo (texto bem mais longo que o original)",
              "VIDSUBTITLES_AIRLIFT_VIDEO11": "^2Comando: ^7Fuzileiros, temos uma possível localização de Al-Asad."}
        out, rep = P.patch_ff_bytes(data, tr)   # a própria função reabre e confere a zone gerada
        strings = {s["key"]: s["text"] for s in P.Zone(P.decompress_ff_bytes(out)[1]).read_strings()}
        self.assertEqual(strings["MENU_JOIN_GAME1"], "Entrar no Jogo")

    def test_translate_killhouse_keeps_textures(self):
        data = _ff("killhouse")
        out, rep = P.patch_ff_bytes(data, {"KILLHOUSE_HINT_ATTACK": "Puxe ^3[{+attack}]^7 para disparar sua arma."})
        self.assertLess(abs(len(out) - len(data)), 4096)


if __name__ == "__main__":
    unittest.main()
