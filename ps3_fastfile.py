# -*- coding: utf-8 -*-
"""
ps3_fastfile.py — leitura e reinjeção de textos (localize) nos FastFiles do CoD4 de PS3.

Créditos: o formato descrito abaixo foi aprendido no código-fonte do CoD-FF-Tools, de primetime43
(https://github.com/primetime43/CoD-FF-Tools, GPL-3.0). Este módulo é uma implementação própria, escrita
do zero, sem código copiado de lá.

Formato do .ff (PS3, sem assinatura):
    "IWffu100" + versão u32 BE (1) + blocos [u16 BE tamanho][deflate cru + adler32] de 64 KB de zone.
    Fim: marcador 0x0001. A zone descompactada é completada com zeros até múltiplo de 64 KB.

Zone (big-endian):
    0x00 size (bytes do stream depois do cabeçalho de 0x24)   0x04 externalSize
    0x08 blockSize[7]  (0 TEMP, 1 RUNTIME, 2 LARGE_RUNTIME, 3 PHYSICAL_RUNTIME*, 4 VIRTUAL, 5 LARGE, 6 PHYSICAL)
         *o bloco 3 é carregado no FIM do stream, depois da lista de assets (dados de imagem "adiados")
    0x24 XAssetList {scriptStringCount, scriptStrings, assetCount, assets}
    0x34 ponteiros/strings dos script strings, XAsset[assetCount] {type, ptr}, depois os assets em ordem.

LocalizeEntry (tipo 0x18): struct {char* value; char* name} carregada no bloco TEMP; as strings vão para o
bloco VIRTUAL, contíguas e sem alinhamento. Ponteiro -1 = string em linha no stream; outro valor = alias
para uma string já existente: endereço = ((v - 1) & 0x1FFFFFFF) dentro do bloco (v - 1) >> 29 (4 = VIRTUAL).
(Modelo confirmado com os dados reais: 41 aliases das entradas e 208/208 células da video/subtitles.csv
caem exatamente no início de strings, e o tamanho do VIRTUAL termina exatamente no buffer do último rawfile.)

Toda zone termina com um rawfile (tipo 0x21) de tamanho 0: o buffer dele é a ÚLTIMA coisa do bloco VIRTUAL.

Estratégia de reinjeção (nenhum ponteiro de outro asset muda):
  1. Cada grupo contíguo de entradas localize ocupa exatamente os mesmos bytes no VIRTUAL de antes: as chaves
     continuam em linha e o espaço das strings em inglês é redistribuído entre as traduções que cabem.
  2. As traduções que não cabem viram alias para o buffer do rawfile final, que é aumentado (e o tamanho do
     bloco VIRTUAL e o 'size' do cabeçalho junto). O aumento é arredondado para múltiplo de 64 KB: assim todo o
     resto do stream (as texturas) continua nos mesmos blocos comprimidos do arquivo original.
  3. Strings que outros assets comprovadamente apontam (quando dá para saber o endereço do grupo) ficam fixas.
"""
import hashlib
import difflib
import os
import re
import struct
import zlib

FF_MAGIC = b"IWffu100"
BLOCK = 0x10000
HEADER_SIZE = 0x24
ASSET_LOCALIZE = 0x18
ASSET_RAWFILE = 0x21
ASSET_STRINGTABLE = 0x22
VIRTUAL = 4
NUM_BLOCKS = 7
PTR_INLINE = 0xFFFFFFFF
TEXT_ENCODING = "windows-1252"

_KEY_RE = re.compile(rb"^[A-Z0-9][ -~]*$")


class Ps3FastFileError(ValueError):
    pass


# =====================================================================================
# Compressão
# =====================================================================================
def read_ff_blocks(ff_bytes):
    """Devolve (versão, lista de blocos comprimidos crus, posição do fim)."""
    if ff_bytes[:8] != FF_MAGIC:
        raise Ps3FastFileError("Não é um FastFile de PS3 do CoD4 (cabeçalho IWffu100 ausente).")
    version = struct.unpack(">I", ff_bytes[8:12])[0]
    p = 12
    blocks = []
    n = len(ff_bytes)
    while p + 2 <= n:
        ln = (ff_bytes[p] << 8) | ff_bytes[p + 1]
        p += 2
        if ln == 1:
            break
        if ln == 0:
            raise Ps3FastFileError("Bloco não comprimido (0x0000) não suportado neste formato.")
        blocks.append(ff_bytes[p:p + ln])
        p += ln
    return version, blocks, p


def inflate_block(raw):
    return zlib.decompressobj(-15).decompress(raw)


def deflate_block(data):
    """Comprime um bloco de 64 KB no formato do jogo (zlib sem os 2 bytes de cabeçalho; mantém o adler32)."""
    best = None
    for level in (9, 6, 1):
        c = zlib.compress(data, level)[2:]
        if best is None or len(c) < len(best):
            best = c
        if len(best) < 0xFFFF:
            break
    if len(best) >= 0xFFFF:
        raise Ps3FastFileError("Um bloco comprimido passou do limite de 64 KB do formato.")
    return best


def decompress_ff_bytes(ff_bytes):
    version, blocks, _ = read_ff_blocks(ff_bytes)
    return version, b"".join(inflate_block(b) for b in blocks), blocks


def decompress_ff(path):
    with open(path, "rb") as f:
        return decompress_ff_bytes(f.read())


def build_ff_bytes(version, zone, orig_blocks=None, orig_zone=None, shift_from=None, shift_blocks=0):
    """Monta o .ff. Blocos de 64 KB idênticos aos do original (na mesma posição, ou deslocados de
    'shift_blocks' blocos a partir de 'shift_from') reaproveitam o bloco comprimido original."""
    if len(zone) % BLOCK:
        zone = zone + b"\0" * (BLOCK - len(zone) % BLOCK)
    out = [FF_MAGIC, struct.pack(">I", version)]
    nblk = len(zone) // BLOCK
    for i in range(nblk):
        chunk = zone[i * BLOCK:(i + 1) * BLOCK]
        comp = None
        if orig_blocks is not None and orig_zone is not None:
            j = i
            if shift_from is not None and i * BLOCK >= shift_from + shift_blocks * BLOCK:
                j = i - shift_blocks
            if 0 <= j < len(orig_blocks) and orig_zone[j * BLOCK:(j + 1) * BLOCK] == chunk:
                comp = orig_blocks[j]
        if comp is None:
            comp = deflate_block(chunk)
        out.append(struct.pack(">H", len(comp)))
        out.append(comp)
    out.append(b"\x00\x01")
    return b"".join(out)


# =====================================================================================
# Parser da zone
# =====================================================================================
def _u32(z, o):
    return struct.unpack_from(">I", z, o)[0]


def is_alias(v):
    return v not in (0, PTR_INLINE) and (v >> 29) == VIRTUAL


def alias_offset(v):
    return (v - 1) & 0x1FFFFFFF


def make_alias(offset):
    return ((VIRTUAL << 29) | offset) + 1


class LocEntry(object):
    __slots__ = ("pos", "vptr", "text", "key", "end", "run", "idx")

    def __init__(self, pos, vptr, text, key, end):
        self.pos, self.vptr, self.text, self.key, self.end = pos, vptr, text, key, end
        self.run = self.idx = None

    @property
    def key_str(self):
        return self.key.decode("latin-1")


def _try_entry(z, p):
    if p < 0 or p + 8 > len(z):
        return None
    v, n = struct.unpack_from(">II", z, p)
    if n != PTR_INLINE:
        return None
    q = p + 8
    text = None
    if v == PTR_INLINE:
        e = z.find(b"\0", q, q + 32768)
        if e < 0:
            return None
        text = z[q:e]
        q = e + 1
    elif not (v == 0 or is_alias(v)):
        return None
    e = z.find(b"\0", q, q + 300)
    if e < 0:
        return None
    k = z[q:e]
    if len(k) < 2 or not _KEY_RE.match(k):
        return None
    return LocEntry(p, v, text, k, e + 1)


def _parse_n(z, p, n):
    out = []
    q = p
    for _ in range(n):
        e = _try_entry(z, q)
        if e is None:
            return None
        out.append(e)
        q = e.end
    return out


class Zone(object):
    """Zone de PS3 descompactada (somente o necessário para os textos)."""

    def __init__(self, data):
        self.data = data
        z = data
        self.size = _u32(z, 0)
        self.blocks = [_u32(z, 8 + 4 * i) for i in range(NUM_BLOCKS)]
        ssc, ssp, ac, ap = struct.unpack_from(">IIII", z, 0x24)
        if ac == 0 or ac > 200000 or ap != PTR_INLINE:
            raise Ps3FastFileError("Lista de assets inválida: o arquivo não parece uma zone do CoD4 de PS3.")
        p = 0x34
        if ssp == PTR_INLINE:
            ptrs = struct.unpack_from(">%dI" % ssc, z, p)
            p += 4 * ssc
            for x in ptrs:
                if x == PTR_INLINE:
                    p = z.index(b"\0", p) + 1
        self.types = list(struct.unpack_from(">%dI" % (2 * ac), z, p)[0::2])
        p += 8 * ac
        self.assets_start = p
        self.stream_end = self.size + HEADER_SIZE              # fim do stream (inclui os dados adiados)
        # os blocos 2 e 3 (LARGE_RUNTIME e PHYSICAL_RUNTIME: dados de imagem) vêm depois da lista de assets
        self.assets_end = self.stream_end - self.blocks[2] - self.blocks[3]
        self.runs = self._match_runs()
        self.final_rawfile = self._find_final_rawfile()
        self._anchors = None

    # --- grupos de localize -----------------------------------------------------------
    def _type_runs(self):
        runs = []
        prev = None
        for t in self.types:
            if t == ASSET_LOCALIZE:
                if prev == ASSET_LOCALIZE:
                    runs[-1] += 1
                else:
                    runs.append(1)
            prev = t
        return runs

    def _match_runs(self):
        z = self.data
        pos = self.assets_start
        result = []
        marker = b"\xff\xff\xff\xff"
        for n in self._type_runs():
            found = None
            search = pos
            while True:
                m = z.find(marker, search, self.assets_end)
                if m < 0:
                    break
                p = m - 4
                if p >= pos:
                    ents = _parse_n(z, p, n)
                    if ents and (n > 1 or ents[0].text is not None):
                        found = ents
                        break
                search = m + 1
            if not found:
                raise Ps3FastFileError(
                    "Não foi possível localizar um grupo de %d textos (localize) na zone." % n)
            ri = len(result)
            for i, e in enumerate(found):
                e.run, e.idx = ri, i
            result.append(found)
            pos = found[-1].end
        return result

    def entries(self):
        for r in self.runs:
            for e in r:
                yield e

    # --- rawfile final ------------------------------------------------------------------
    def _find_final_rawfile(self):
        """Localiza o último asset (rawfile) andando pelo stream a partir do último grupo de localize, ou
        procurando para trás a partir do fim da lista de assets."""
        if self.types[-1] != ASSET_RAWFILE:
            raise Ps3FastFileError("O último asset da zone não é um rawfile: formato inesperado.")
        z = self.data
        end = self.assets_end
        # procura de trás para frente por [nome][len][buffer=-1] cujo buffer termina exatamente em 'end'
        lo = max(self.assets_start, end - 0x4000000)
        hi = end
        while True:
            m = z.rfind(b"\xff\xff\xff\xff", lo, hi)
            if m < 0:
                break
            hi = m + 3
            p = m - 8
            if p < lo:
                break
            nptr, ln, bptr = struct.unpack_from(">III", z, p)
            if bptr != PTR_INLINE or ln > 0x4000000:
                continue
            q = p + 12
            name = None
            if nptr == PTR_INLINE:
                e = z.find(b"\0", q, end)
                if e < 0:
                    continue
                name = z[q:e]
                q = e + 1
            elif not is_alias(nptr):
                continue
            if q + ln + 1 == end:
                return {"pos": p, "nameptr": nptr, "name": name, "len": ln, "buf": q}
        raise Ps3FastFileError("Rawfile final da zone não encontrado.")

    # --- âncoras (endereço VIRTUAL do início de cada grupo) ---------------------------
    @staticmethod
    def run_layout(run):
        """Posições relativas (no VIRTUAL) de cada string do grupo: lista de (rel, 'v'|'k', entrada)."""
        mem = 0
        out = []
        for e in run:
            if e.text is not None:
                out.append((mem, "v", e))
                mem += len(e.text) + 1
            out.append((mem, "k", e))
            mem += len(e.key) + 1
        return out, mem

    def anchors(self, en_reference=None):
        """Endereço absoluto (VIRTUAL) do início de cada grupo, ou None quando nada permite deduzi-lo.

        1. Votação: cada alias propõe 'endereço - posição' para cada string de valor. O endereço certo é o único
           em que a maioria dos aliases do grupo cai no início de uma string; votos espalhados são coincidência e
           NÃO valem (aceitá-los trocaria textos entre chaves, como 'nome de mapa' virar uma fala).
        2. Grupos com 1 ou 2 aliases sem maioria: o alias repete o texto de uma chave anterior do mesmo grupo com
           nome quase igual (CLIMB_THE_LADDER1 -> CLIMB_THE_LADDER)."""
        if self._anchors is not None:
            return self._anchors
        pending = [(e, alias_offset(e.vptr)) for e in self.entries()
                   if is_alias(e.vptr) and self._rawfile_text(alias_offset(e.vptr)) is None]
        out = [None] * len(self.runs)
        layouts = [self.run_layout(run) for run in self.runs]
        # grupos maiores primeiro: explicam a maior parte dos aliases
        for ri in sorted(range(len(self.runs)), key=lambda i: -len(self.runs[i])):
            lay, size = layouts[ri]
            vstarts = {rel: e for rel, kind, e in lay if kind == "v"}
            # aliases que ainda não caem num grupo já resolvido
            left = [(e, off) for e, off in pending
                    if not any(a is not None and a <= off < a + layouts[i][1] for i, a in enumerate(out))
                    and e.run >= ri]
            counts = {}
            for e, off in left:
                for rel, tgt in vstarts.items():
                    if (tgt.run == e.run and tgt.idx >= e.idx) or off < rel:
                        continue
                    counts[off - rel] = counts.get(off - rel, 0) + 1
            if not counts:
                continue
            a, c = max(counts.items(), key=lambda kv: kv[1])
            if c >= 3 and c * 2 > len(left):
                out[ri] = a
                continue
            own = [(e, off) for e, off in left if e.run == ri]
            if not own or len(own) > 2:
                continue
            e, off = own[0]
            best = max(((difflib.SequenceMatcher(None, t.key_str, e.key_str).ratio(), rel)
                        for rel, t in vstarts.items() if t.idx < e.idx), default=(0, 0))
            if best[0] >= 0.85 and off >= best[1]:
                cand = off - best[1]
                if all((o - cand) in vstarts for _e, o in own):
                    out[ri] = cand
        self._anchors = out
        return out

    # --- leitura -------------------------------------------------------------------------
    def _rawfile_text(self, off):
        """Texto num endereço dentro do buffer do último rawfile (que fecha o bloco VIRTUAL), ou None. É onde
        ficam os textos longos de um .ff já traduzido; num .ff original nenhum texto aponta para lá."""
        rf = self.final_rawfile
        back = self.blocks[VIRTUAL] - off
        if not 0 < back <= rf["len"] + 1:
            return None
        p = rf["buf"] + rf["len"] + 1 - back
        return self.data[p:self.data.index(b"\0", p)]

    def read_strings(self, en_reference=None):
        """Lista de dicts {key, text, run, alias} na ordem da zone. O texto de entradas-alias é resolvido
        pela âncora do grupo de destino (ou pelo inglês de referência)."""
        anchors = self.anchors(en_reference)
        addr_to_text = {}
        for run, a in zip(self.runs, anchors):
            if a is None:
                continue
            lay, _ = self.run_layout(run)
            for rel, kind, e in lay:
                addr_to_text[a + rel] = e.text if kind == "v" else e.key
        out = []
        for e in self.entries():
            if e.text is not None:
                txt = e.text
            elif e.vptr == 0:
                txt = b""
            else:
                off = alias_offset(e.vptr)
                txt = self._rawfile_text(off)
                if txt is None:
                    txt = addr_to_text.get(off)
                if txt is None and en_reference is not None and e.key_str in en_reference:
                    txt = en_reference[e.key_str].encode(TEXT_ENCODING, "replace")
                if txt is None:
                    txt = b""
            out.append({"key": e.key_str, "text": txt.decode(TEXT_ENCODING, "replace"),
                        "run": e.run, "alias": e.text is None and e.vptr != 0})
        return out

    def read_video_subtitles_table(self):
        """Lê a stringtable 'video/subtitles.csv' (só existe no code_post_gfx). Devolve as linhas (listas de
        células) com os aliases resolvidos, ou None."""
        z = self.data
        i = z.find(b"video/subtitles.csv\x00", self.assets_start, self.assets_end)
        if i < 0 or i < 16:
            return None
        st = i - 16
        nptr, cols, rows, vptr = struct.unpack_from(">IIII", z, st)
        if nptr != PTR_INLINE or vptr != PTR_INLINE or not (0 < cols < 64 and 0 < rows < 100000):
            return None
        q = i + len("video/subtitles.csv") + 1
        ptrs = struct.unpack_from(">%dI" % (cols * rows), z, q)
        q += 4 * cols * rows
        # endereço do array (para resolver os aliases internos): VIRTUAL, o nome vem antes e o array alinha em 4
        cells_rel = {}
        texts = []
        mem = len("video/subtitles.csv") + 1
        mem = (mem + 3) & ~3
        mem += 4 * cols * rows
        for x in ptrs:
            if x == PTR_INLINE:
                e = z.index(b"\0", q)
                cells_rel[mem] = z[q:e]
                texts.append(z[q:e])
                mem += e + 1 - q
                q = e + 1
            else:
                texts.append(None)
        # âncora: a que faz os aliases caírem em células
        best = None
        alias_offs = [alias_offset(x) for x in ptrs if is_alias(x)]
        if alias_offs:
            counts = {}
            for off in alias_offs[:50]:
                for rel in cells_rel:
                    counts[off - rel] = counts.get(off - rel, 0) + 1
            best = max(counts.items(), key=lambda kv: kv[1])[0]
        out_rows = []
        for r in range(rows):
            row = []
            for c in range(cols):
                x = ptrs[r * cols + c]
                t = texts[r * cols + c]
                if t is None:
                    if x == 0:
                        t = b""
                    elif best is not None:
                        t = cells_rel.get(alias_offset(x) - best, b"")
                    else:
                        t = b""
                row.append(t.decode(TEXT_ENCODING, "replace"))
            out_rows.append(row)
        return out_rows

    # --- referências externas (strings que outros assets apontam) ---------------------
    def pinned_addresses(self, anchors):
        """Endereços (VIRTUAL) de strings dos grupos que algum dado posterior ao grupo aponta: elas não podem
        mudar de lugar nem de conteúdo. Só dá para saber nos grupos com âncora conhecida.
        Outros assets só compartilham nomes internos (mapa, arma, chave), que nunca têm espaço. Um "ponteiro" para
        uma frase é coincidência de bytes dentro de textura ou som, e não prende o texto."""
        z = self.data
        pinned = set()
        # os ponteiros de valor das próprias entradas de localize são reescritos: não contam
        own_ptr_pos = {e.pos for e in self.entries() if is_alias(e.vptr)}
        for run, a in zip(self.runs, anchors):
            if a is None:
                continue
            lay, size = self.run_layout(run)
            starts = {a + rel for rel, kind, e in lay if kind == "k" or b" " not in (e.text or b"")}
            p = run[-1].end
            end = self.assets_end
            while True:
                p = z.find(b"\x80", p, end - 3)
                if p < 0:
                    break
                if p not in own_ptr_pos:
                    v = _u32(z, p)
                    off = alias_offset(v)
                    if off in starts:
                        pinned.add(off)
                p += 1
        return pinned


# =====================================================================================
# Reinjeção
# =====================================================================================
def _subset_exact(sizes, target):
    """Escolhe índices cuja soma é 'target' (ou o menor valor >= target alcançável). Devolve (índices, soma)."""
    if target <= 0:
        return [], 0
    total = sum(sizes)
    if total < target:
        return list(range(len(sizes))), total
    limit = min(total, target + 4096)
    mask = (1 << (limit + 1)) - 1
    reach = 1
    hist = []
    for s in sizes:
        hist.append(reach)
        reach = (reach | (reach << s)) & mask
    best = None
    for t in range(target, limit + 1):
        if (reach >> t) & 1:
            best = t
            break
    if best is None:
        return list(range(len(sizes))), total
    chosen = []
    t = best
    for i in range(len(sizes) - 1, -1, -1):
        if t == 0:
            break
        prev = hist[i]
        if (prev >> t) & 1:
            continue  # alcançável sem este item
        chosen.append(i)
        t -= sizes[i]
    if t != 0:
        return list(range(len(sizes))), total
    return chosen, best


def _pad_text(raw, n):
    """Acrescenta n bytes invisíveis no fim (pares '^7' e, se ímpar, um espaço)."""
    return raw + b"^7" * (n // 2) + (b" " if n % 2 else b"")


def encode_game_text(text):
    return text.encode(TEXT_ENCODING, "replace")


def rebuild_zone(zone, translations, en_reference=None, pad_to_block=True, log=None, pins=None):
    """Gera os bytes da zone com as traduções aplicadas.

    translations: {chave: texto final (já com \\n reais)}. Chaves ausentes mantêm o inglês.
    pins: pontos fixos do .ff ORIGINAL (report["pins"] de uma gravação feita a partir dele), para regravar um .ff
    já traduzido: nele os endereços dos grupos nem sempre podem mais ser deduzidos.
    Devolve (bytes_da_zone, relatório)."""
    z = zone.data
    anchors = zone.anchors(en_reference)
    pinned = zone.pinned_addresses(anchors)
    known_pins = {(r, i, kind) for r, i, kind, key in pins or ()
                  if r < len(zone.runs) and i < len(zone.runs[r]) and zone.runs[r][i].key_str == key}
    all_pins = set(known_pins)
    for r, (run, a) in enumerate(zip(zone.runs, anchors)):
        if a is not None:
            pos = {id(e): i for i, e in enumerate(run)}
            all_pins |= {(r, pos[id(e)], kind) for rel, kind, e in zone.run_layout(run)[0] if a + rel in pinned}
    strings = zone.read_strings(en_reference)
    text_of = {}
    i = 0
    for run in zone.runs:
        for e in run:
            text_of[(e.run, e.idx)] = strings[i]["text"]
            i += 1

    rf = zone.final_rawfile
    tail_base = zone.blocks[VIRTUAL]          # primeiro byte livre depois do buffer original
    tail = bytearray()
    tail_index = {}

    def tail_addr(raw):
        if raw not in tail_index:
            tail_index[raw] = tail_base + len(tail)
            tail.extend(raw + b"\0")
        return tail_index[raw]

    report = {"pins": sorted([r, i, kind, zone.runs[r][i].key_str] for r, i, kind in all_pins), "translated": 0, "inline": 0, "tail": 0, "kept_en": 0, "pinned_kept": 0, "padding": 0,
              "runs": len(zone.runs), "anchored_runs": sum(1 for a in anchors if a is not None)}

    def has_changes(run):
        return any(translations.get(e.key_str) is not None
                   and encode_game_text(translations[e.key_str]) != encode_game_text(text_of[(e.run, e.idx)])
                   for e in run)

    changed = [has_changes(run) for run in zone.runs]
    any_changed = any(changed)
    new_runs = []   # (start, end, bytes)
    for run, anchor, run_changed in zip(zone.runs, anchors, changed):
        # Grupo sem nenhum texto diferente do original fica exatamente como está, a não ser que tenha entradas
        # apontando para textos de outro grupo que vai mudar: essas precisam apontar para a posição nova.
        if not run_changed and not (any_changed and any(is_alias(e.vptr) for e in run)):
            report["kept_en"] += len(run)
            continue
        lay, _ = zone.run_layout(run)
        pinned_here = {(run[i].idx, kind) for r, i, kind in known_pins if zone.runs[r] is run}
        if anchor is not None:
            for rel, kind, e in lay:
                if anchor + rel in pinned:
                    pinned_here.add((e.idx, kind))

        # texto desejado de cada entrada
        want = []
        for e in run:
            key = e.key_str
            orig = encode_game_text(text_of[(e.run, e.idx)])
            if (e.idx, "v") in pinned_here:
                want.append(("pin", e.text))
                report["pinned_kept"] += 1
                report.setdefault("kept_keys", []).append(key)
                continue
            if key in translations and translations[key] is not None:
                raw = encode_game_text(translations[key])
                report["translated"] += 1
            else:
                raw = orig
                report["kept_en"] += 1
            if e.text is None and e.vptr == 0 and raw == b"":
                want.append(("null", None))
            else:
                want.append(("txt", raw))

        # segmentos: fronteiras nas strings fixas (valor fixo ou chave fixa)
        seg_bounds = []
        cur = []
        for e, w in zip(run, want):
            if w[0] == "pin":
                seg_bounds.append(cur)
                seg_bounds.append([("PINV", e)])
                cur = []
            else:
                cur.append(e)
            if (e.idx, "k") in pinned_here:
                seg_bounds.append(cur)
                seg_bounds.append([("PINK", e)])
                cur = []
        seg_bounds.append(cur)

        # orçamento de cada segmento = bytes originais de valores em linha do segmento
        decision = {}   # idx -> ('inline', raw) | ('alias', addr) | ('null',)
        for seg in seg_bounds:
            if seg and isinstance(seg[0], tuple):
                continue
            budget = sum(len(e.text) + 1 for e in seg if e.text is not None)
            cand = []
            for e in seg:
                kind, raw = want[e.idx]
                if kind == "null":
                    decision[e.idx] = ("null",)
                else:
                    cand.append((e, raw))
            sizes = [len(raw) + 1 for e, raw in cand]
            total = sum(sizes)
            if total <= budget:
                inline_set = set(range(len(cand)))
                slack = budget - total
            else:
                # tirar (mandar para o rawfile final) um subconjunto que some exatamente total-budget;
                # dá preferência às traduções mais longas
                need = total - budget
                order = sorted(range(len(cand)), key=lambda j: -sizes[j])
                chosen, got = _subset_exact([sizes[j] for j in order], need)
                removed = {order[j] for j in chosen}
                inline_set = set(range(len(cand))) - removed
                slack = got - need
            if slack and not inline_set:
                # nenhuma tradução coube no espaço deste trecho: ele fica como no original (inglês)
                for e in seg:
                    if e.idx in decision:
                        continue
                    if e.text is not None:
                        decision[e.idx] = ("inline", e.text)
                    elif e.vptr == 0:
                        decision[e.idx] = ("null",)
                    else:
                        decision[e.idx] = ("alias", tail_addr(encode_game_text(text_of[(e.run, e.idx)])))
                    report["kept_en"] += 1
                    report["no_room"] = report.get("no_room", 0) + 1
                    report.setdefault("kept_keys", []).append(e.key_str)
                continue
            if slack:
                # completa o espaço que sobrou com caracteres invisíveis na maior string em linha
                j = max(inline_set, key=lambda j: sizes[j])
                e, raw = cand[j]
                cand[j] = (e, _pad_text(raw, slack))
                report["padding"] += slack
            for j, (e, raw) in enumerate(cand):
                if j in inline_set:
                    decision[e.idx] = ("inline", raw)
                    report["inline"] += 1
                else:
                    decision[e.idx] = ("alias", tail_addr(raw))
                    report["tail"] += 1

        # serializa o grupo
        out = bytearray()
        for e in run:
            kind, raw = want[e.idx]
            if kind == "pin":
                out += struct.pack(">II", PTR_INLINE, PTR_INLINE) + e.text + b"\0" + e.key + b"\0"
                continue
            d = decision[e.idx]
            if d[0] == "inline":
                out += struct.pack(">II", PTR_INLINE, PTR_INLINE) + d[1] + b"\0" + e.key + b"\0"
            elif d[0] == "alias":
                out += struct.pack(">II", make_alias(d[1]), PTR_INLINE) + e.key + b"\0"
            else:
                out += struct.pack(">II", 0, PTR_INLINE) + e.key + b"\0"
        new_runs.append((run[0].pos, run[-1].end, bytes(out)))

    # --- monta o stream novo -----------------------------------------------------------
    pieces = []
    cursor = 0
    for start, end, blob in new_runs:
        pieces.append(z[cursor:start])
        pieces.append(blob)
        cursor = end

    # rawfile final: buffer = conteúdo original + NUL + strings novas (+ preenchimento até múltiplo de 64 KB)
    tail_bytes = bytes(tail)
    buf_start = rf["buf"]
    stream_delta_runs = sum(len(b) - (e - s) for s, e, b in new_runs)
    if tail_bytes:
        grow = len(tail_bytes)
        if pad_to_block:
            total_delta = stream_delta_runs + grow
            extra = (-total_delta) % BLOCK
            grow += extra
            tail_bytes += b"\0" * extra
        new_len = rf["len"] + grow
        pieces.append(z[cursor:rf["pos"] + 4])
        pieces.append(struct.pack(">I", new_len))
        pieces.append(z[rf["pos"] + 8:zone.assets_end])
        pieces.append(tail_bytes)
        cursor = zone.assets_end
    else:
        grow = 0
    pieces.append(z[cursor:])
    new = bytearray(b"".join(pieces))

    delta = len(new) - len(z)
    # cabeçalho: size e bloco VIRTUAL
    struct.pack_into(">I", new, 0, zone.size + delta)
    struct.pack_into(">I", new, 8 + 4 * VIRTUAL, zone.blocks[VIRTUAL] + grow)
    # a zone descompactada sempre é múltipla de 64 KB (zeros no fim)
    stream_len = zone.stream_end + delta
    new = bytes(new[:stream_len])
    if len(new) % BLOCK:
        new += b"\0" * (BLOCK - len(new) % BLOCK)
    report["tail_bytes"] = len(tail)
    report["virtual_growth"] = grow
    report["stream_delta"] = delta
    report["first_change"] = new_runs[0][0] if new_runs else None
    return new, report


# =====================================================================================
# Verificação
# =====================================================================================
def verify_rebuilt(orig_zone, new_bytes, translations, en_reference=None):
    """Reabre a zone gerada e confere: mesma quantidade de assets/grupos, cada chave com o texto esperado,
    e o mesmo total de bytes de strings em cada grupo (as posições do resto do VIRTUAL não mudam).
    Devolve lista de problemas (vazia = OK)."""
    problems = []
    nz = Zone(new_bytes)
    if nz.types != orig_zone.types:
        problems.append("lista de assets mudou")
    if len(nz.runs) != len(orig_zone.runs):
        problems.append("quantidade de grupos de texto mudou")
        return problems
    for a, b in zip(orig_zone.runs, nz.runs):
        if Zone.run_layout(a)[1] != Zone.run_layout(b)[1]:
            problems.append("grupo em 0x%X mudou de tamanho no VIRTUAL" % a[0].pos)
    for i in range(NUM_BLOCKS):
        if i != VIRTUAL and nz.blocks[i] != orig_zone.blocks[i]:
            problems.append("bloco %d mudou de tamanho" % i)
    # dados depois da lista de assets (texturas) idênticos
    if orig_zone.data[orig_zone.assets_end:orig_zone.stream_end] != new_bytes[nz.assets_end:nz.stream_end]:
        problems.append("dados de textura (bloco adiado) diferentes")
    # resolve todos os textos lendo o buffer do rawfile e os grupos
    tail_base = orig_zone.blocks[VIRTUAL]
    rf = nz.final_rawfile
    buf = new_bytes[rf["buf"]:rf["buf"] + rf["len"] + 1]
    orig_len = orig_zone.final_rawfile["len"] + 1
    tail = buf[orig_len:]
    old_strings = {s["key"]: s["text"] for s in orig_zone.read_strings(en_reference)}
    for e in nz.entries():
        key = e.key_str
        if e.text is not None:
            got = e.text
        elif e.vptr == 0:
            got = b""
        else:
            off = alias_offset(e.vptr)
            if off >= tail_base:
                rel = off - tail_base
                end = tail.find(b"\0", rel)
                got = tail[rel:end]
            else:
                # alias original mantido: só vale se nenhum texto mudou de lugar
                if any(a[0].pos != b[0].pos or orig_zone.data[a[0].pos:a[-1].end] != new_bytes[b[0].pos:b[-1].end]
                       for a, b in zip(orig_zone.runs, nz.runs)):
                    problems.append("%s ainda aponta para o endereço antigo" % key)
                continue
        exp = translations.get(key)
        exp_raw = encode_game_text(exp) if exp is not None else encode_game_text(old_strings.get(key, ""))
        g = got
        if g != exp_raw and g.startswith(exp_raw):
            pad = g[len(exp_raw):]
            if pad.endswith(b" "):
                pad = pad[:-1]
            if pad == b"^7" * (len(pad) // 2):
                g = exp_raw
        if g != exp_raw:
            problems.append("texto errado em %s: %r != %r" % (key, got[:80], exp_raw[:80]))
    return problems


def sha1_bytes(data):
    return hashlib.sha1(data).hexdigest()


def patch_ff_bytes(ff_bytes, translations, en_reference=None, log=None, compact=False, pins=None):
    """Aplica as traduções num .ff de PS3 inteiro (bytes). Devolve (novo_ff_bytes, relatório)."""
    version, blocks, _ = read_ff_blocks(ff_bytes)
    zone_data = b"".join(inflate_block(b) for b in blocks)
    zone = Zone(zone_data)
    new_zone, report = rebuild_zone(zone, translations, en_reference, pad_to_block=not compact, pins=pins)
    kept = set(report.get("kept_keys", []))
    effective = {k: v for k, v in translations.items() if k not in kept}
    problems = verify_rebuilt(zone, new_zone, effective, en_reference)
    if problems:
        raise Ps3FastFileError("Falha na verificação da zone gerada: " + "; ".join(problems[:8]))
    delta = len(new_zone) - len(zone_data)
    shift_blocks = delta // BLOCK if delta % BLOCK == 0 else 0
    shift_from = zone.final_rawfile["buf"] if shift_blocks else None
    ff = build_ff_bytes(version, new_zone, blocks, zone_data, shift_from, shift_blocks)
    # confere a descompressão do resultado
    v2, z2, _ = decompress_ff_bytes(ff)
    if z2 != new_zone:
        raise Ps3FastFileError("Falha na verificação da compressão do .ff gerado.")
    report["ff_size"] = len(ff)
    report["orig_ff_size"] = len(ff_bytes)
    return ff, report


def extract_ff_strings(ff_path, en_reference=None):
    """Lê os textos de um .ff de PS3: (lista de {key,text,...}, linhas da video/subtitles.csv ou None)."""
    _, zone_data, _ = decompress_ff(ff_path)
    zone = Zone(zone_data)
    return zone.read_strings(en_reference), zone.read_video_subtitles_table()


# --- .str (formato StringEd, igual ao exportado pelo OAT no PC) -----------------------
def escape_str_value(text):
    return text.replace("\\", "\\\\").replace('"', '\\"').replace("\r", "").replace("\n", "\\n")


def build_str_text(ff_name, strings):
    lines = [
        '// Dumped from PS3 fastfile "%s" (MW1 Translation Studio PS3).\n' % ff_name,
        'VERSION             "1"\n',
        'CONFIG              "C:/trees/cod3/cod3/bin/StringEd.cfg"\n',
        'FILENOTES           ""\n\n',
    ]
    seen = set()
    for s in strings:
        if s["key"] in seen:
            continue
        seen.add(s["key"])
        lines.append("REFERENCE           %s\n" % s["key"])
        lines.append('LANG_ENGLISH        "%s"\n\n' % escape_str_value(s["text"]))
    lines.append("ENDMARKER\n")
    return "".join(lines)


def str_value_to_game_text(value):
    """Desfaz os escapes do .str (\\n, \\", \\\\) como o jogo faria ao compilar."""
    return re.sub(r'\\(["n\\])', lambda m: {"n": "\n"}.get(m.group(1), m.group(1)), value)
