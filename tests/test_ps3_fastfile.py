# -*- coding: utf-8 -*-
"""Testes do motor dos FastFiles do PS3 (ps3_fastfile.py).

Rodar:  python -m unittest discover -s tests -v
Os testes com arquivos reais usam a variável PS3_FF_DIR, a pasta 'Arquivos .ff do ps3' ao lado do projeto ou o jogo
extraído ('<jogo>/PS3_GAME/USRDIR') até duas pastas acima, e são pulados se nada disso existir."""
import glob
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import ps3_fastfile as P  # noqa: E402

PARENT = os.path.dirname(ROOT)
_FOUND = [d for base in (PARENT, os.path.dirname(PARENT))
          for d in sorted(glob.glob(os.path.join(glob.escape(base), "*", "PS3_GAME", "USRDIR")))]
FF_DIR = os.environ.get("PS3_FF_DIR") or next(
    (d for d in [os.path.join(PARENT, "Arquivos .ff do ps3")] + _FOUND if os.path.isdir(d)), "")


def _ff(name):
    path = os.path.join(FF_DIR, name + ".ff")
    if not os.path.isfile(path):
        raise unittest.SkipTest(f"{path} não encontrado")
    with open(path, "rb") as f:
        return f.read()


def _texts(ff):
    return {s["key"]: s["text"] for s in P.Zone(P.decompress_ff_bytes(ff)[1]).read_strings()}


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
    def test_aliased_texts_are_read_correctly(self):
        """Entradas que apontam para o texto de outra chave: o endereço errado trocava textos entre chaves."""
        for ff, key, text in (
                ("killhouse", "KILLHOUSE_CLIMB_THE_LADDER1", "Climb the ladder."),
                ("bog_a", "BOG_A_SECURE_THE_M1A1_ABRAMS", "Secure the M1A2 Abrams tank stranded in the bog."),
                ("code_post_gfx", "MENU_BURGUNDY_FRANCE_MP", "Burgundy, France"),
                ("code_post_gfx", "MENU_TOUJANE_TUNISIA_MP", "Toujane, Tunisia"),
                ("code_post_gfx", "CGAME_SB_PLAYERS", "&&1")):
            self.assertEqual(_texts(_ff(ff))[key], text, key)

    def test_other_texts_do_not_move(self):
        """Traduzir algumas chaves (menores, iguais e maiores) não pode mudar o texto de nenhuma outra."""
        for ff in ("code_post_gfx", "killhouse"):
            data = _ff(ff)
            before = _texts(data)
            keys = [k for k, v in before.items() if len(v) > 12][::7]
            tr = {k: ("Texto %d " % i) * (1 + i % 9) for i, k in enumerate(keys)}
            out, _rep = P.patch_ff_bytes(data, tr)
            after = _texts(out)
            for k, v in before.items():
                self.assertEqual(after[k].replace("^7", "").strip(), tr.get(k, v).replace("^7", "").strip(), k)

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


class TestReapply(unittest.TestCase):
    def test_pins_survive_reapply(self):
        """Regravar um .ff já traduzido (sem o original) não move os textos que outros dados do jogo apontam."""
        data = _ff("common")
        zone = P.Zone(P.decompress_ff_bytes(data)[1])
        en = {s["key"]: s["text"] for s in zone.read_strings() if not s["alias"]}
        first, rep = P.patch_ff_bytes(data, {k: v + " teste" for k, v in en.items() if " " in v})
        pins = rep["pins"]
        self.assertTrue(pins)

        def where(ff):
            z = P.Zone(P.decompress_ff_bytes(ff)[1])
            lay = [{(e.key_str, kind): rel for rel, kind, e in z.run_layout(run)[0]} for run in z.runs]
            return [lay[r].get((key, kind)) for r, _i, kind, key in pins]
        self.assertEqual(where(data), where(first))
        for tr in ({k: "Outro " + v for k, v in en.items()}, en):
            again, _rep = P.patch_ff_bytes(first, tr, pins=pins)
            self.assertEqual(where(data), where(again))


if __name__ == "__main__":
    unittest.main()
