"""OFFICE 360 Typing: packs the Mozc dictionary (downloads/typing-words/mozc) into typing/data/ja.bin for japanese.h.
Source: github.com/google/mozc, src/data/dictionary_oss at the commit in downloads/typing-words/mozc/COMMIT (BSD licence; data from IPAdic, Copyright Nara Institute of Science and Technology).
Every word has a reading in kana, a cost (small = common) and a word type; a table says how well two word types follow each other.
Made smaller: rare words left out, 2672 word types put together to CLASSES types, costs in one byte.

ja.lz is ja.bin packed with a function of Windows (LZNT1, from Windows 7 on), with the full size in front; it goes into the program.

File: magic, CLASSES, place of table, place of index, place of words (5 x 4 bytes); table [left type][right type] in steps of 64;
index: for the first two kana of a reading (96 x 96) the place where these readings begin; words, sorted by reading:
  kana shared with the reading before, number of new kana, new kana, length of the entries (2 bytes), entries.
Entry: letters | kana at the end << 4 (0,0 = the reading in hiragana; 0,1 = in katakana), type (2 bytes, 0x8000 = another type towards the right follows), cost in steps of 32, letters."""
import ctypes, os, struct
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(HERE, '..', 'downloads', 'typing-words', 'mozc'); CLASSES = 1000
HIRA = {chr(c): c - 0x3040 for c in range(0x3041, 0x3095)}; HIRA['ー'] = 0x5B
katakana = lambda s: ''.join(chr(ord(c) + 96) if 'ぁ' <= c <= 'ゔ' else c for c in s)
# Written as they sound: "watashi wa", "gohan o", "gakkou e", "konnichiwa"
SOUND = [('わ', 'は', 283, 2600), ('お', 'を', 379, 1600), ('え', 'へ', None, 2600), ('こんにちわ', 'こんにちは', 2591, 1500), ('こんばんわ', 'こんばんは', 2591, 1500), ('いってきます', '行ってきます', 2591, 1500)]

# Words of everyday life that the source, made from web pages, puts behind a rarer word with the same reading
EVERYDAY = 'きのう 昨日 うみ 海 かわ 川 つき 月 やすい 安い きって 切手 なんじ 何時 おねがい お願い ふり 降り はし 橋 はな 花 あめ 雨 かみ 紙 さんじ 三時 ごじ 五時 くじ 九時 よじ 四時'.split()
# The usual way to write some words with English letters: long vowels left out
SHORT = 'ありがと ありがとう おはよ おはよう ときょ 東京 とうきょ 東京 きょと 京都 こひ コーヒー さよなら さようなら おめでと おめでとう どぞ どうぞ がっこ 学校 べんきょ 勉強 りょこ 旅行 しゅくだい 宿題'.split()

# Verbs that also help another verb: tabete miru, itte kuru. As helpers they are written in kana, alone in kanji.
HELPERS = 'みる いく 行く くる 来る おく'.split()
HELP_START, HELP_KANJI, ALONE_KANA = 3000, 2500, 1500           # prices: a helper at the beginning; a helper in kanji; the verb itself in kana

def rows():
    for i in range(10):
        for l in open(os.path.join(SRC, 'dictionary0%d.txt' % i), encoding='utf-8'):
            r, a, b, c, s = l.rstrip('\n').split('\t')[:5]; yield r, int(a), int(b), int(c), s

def classes(m, mass):
    """puts word types together that behave alike; the most frequent ones keep a type of their own"""
    x = np.concatenate([m, m.T], 1).astype(np.float32); x = np.minimum(x, 12000) / 100; w = (mass + mass.max() * 1e-9) ** .35
    order = np.argsort(-mass); order = np.concatenate([[0], order[order != 0]]); cen = x[order[:CLASSES]].copy(); own = CLASSES * 3 // 4; fixed = order[:own]
    for turn in range(25):
        d = (x ** 2).sum(1)[:, None] + (cen ** 2).sum(1)[None] - 2 * x @ cen.T; k = d.argmin(1); k[fixed] = np.arange(own)
        for j in range(own, CLASSES):
            i = np.flatnonzero(k == j)
            if len(i): cen[j] = np.average(x[i], axis=0, weights=w[i])
    t = np.zeros((CLASSES, len(m)), np.float64); ws = np.zeros(CLASSES); np.add.at(t, k, m * w[:, None]); np.add.at(ws, k, w); t /= np.maximum(ws, 1e-30)[:, None]
    o = np.zeros((CLASSES, CLASSES)); np.add.at(o.T, k, (t * w).T); o /= np.maximum(ws, 1e-30)[None]
    return k, np.clip(np.rint(o / 64), 0, 255).astype(np.uint8)

def letters(s):
    out = bytearray()
    for c in s:
        u = ord(c)
        if 0x4E00 <= u <= 0x9FFF: out += bytes((u >> 8, u & 255))
        elif 0x30A0 <= u <= 0x30FF: out.append(u - 0x3000)
        elif 0x3041 <= u < 0x308E: out.append(u - 0x3041)
        elif u < 0x10000: out += bytes((0x4D, u >> 8, u & 255))
        else: return None
    return bytes(out)

def entry(r, s, a, b, cost):
    if s == r: head, body = 0, b''
    elif s == katakana(r): head, body = 16, b''
    else:
        t = 0
        while t < min(len(r), len(s) - 1, 15) and r[-1 - t] == s[-1 - t] and s[-1 - t] in HIRA: t += 1
        n = len(s) - t; body = letters(s[:n])
        if n > 15 or body is None: return None
        head = n | t << 4
    return bytes((head,)) + struct.pack('<H', a | (b != a) << 15) + (struct.pack('<H', b) if b != a else b'') + bytes((min(255, round(cost / 32)),)) + body

def main(most=7200, away=4000):
    v = np.fromstring(open(os.path.join(SRC, 'connection_single_column.txt')).read(), dtype=np.int32, sep='\n'); n = v[0]; m = v[1:].reshape(n, n)
    ids = [l.rstrip('\n').split(' ', 1)[1] for l in open(os.path.join(SRC, 'id.def'), encoding='utf-8')]
    all_ = [r for r in rows() if all(c in HIRA for c in r[0]) and len(r[0]) <= 24]; to = next(i for i, x in enumerate(ids) if x.startswith('助詞,格助詞,一般') and x.endswith(',へ'))
    def odd(r, s, a):                                                   # endings of classical Japanese and particles in katakana: they cost nothing in the source and won by accident
        t = ids[a]; return len(r) == 1 and ('文語' in t or '下二' in t or (t.startswith('動詞,接尾,*,*,五段・サ行')) or (t.startswith('助詞') and s != r))
    all_ = [(r, a, b, c + 3000 * odd(r, s, a), s) for r, a, b, c, s in all_]
    all_ += [(r, i or to, i or to, c, s) for r, s, i, c in SOUND]
    find = lambda t: next(i for i, x in enumerate(ids) if x == t)
    all_.append(('こない', find('動詞,自立,*,*,カ変・来ル,未然形,来る'), find('助動詞,*,*,*,特殊・ナイ,基本形,ない'), 1500, '来ない'))      # it was lost behind 庫内, 構内, 校内
    helper = {i for i, x in enumerate(ids) if x.startswith('動詞,非自立') and x.split(',')[-1] in HELPERS}
    alone = {i for i, x in enumerate(ids) if x.startswith('動詞,自立') and x.split(',')[-1] in ('行く', '来る', '見る')}
    said = {i for i, x in enumerate(ids) if x.startswith('動詞,自立') and x.endswith('連用形,いう')}
    kana = lambda s: all(c in HIRA for c in s)
    all_ = [(r, a, b, c + HELP_KANJI * (a in helper and not kana(s)) + (ALONE_KANA if kana(s) else -min(c, 300)) * (a in alone) + 600 * (a in said), s) for r, a, b, c, s in all_]
    m = m.copy(); m[0, sorted(helper)] += HELP_START
    low = {}; at = {}
    for i, (r, a, b, c, s) in enumerate(all_):
        low[r] = min(low.get(r, 99999), c)
        if (r, s) not in at or c < all_[at[r, s]][3]: at[r, s] = i
    for r, s in zip(EVERYDAY[::2], EVERYDAY[1::2]):
        if (r, s) not in at: print('not in the source:', r, s); continue
        i = at[r, s]; _, a, b, c, _ = all_[i]; all_[i] = (r, a, b, max(0, min(c, low[r] - 900)), s)
    full = {}
    for r, a, b, c, s in all_:
        if s not in full or c < full[s][2]: full[s] = (a, b, c)
    all_ += [(r, full[s][0], full[s][1], max(0, min(full[s][2], low.get(r, 99999) - 150)), s) for r, s in zip(SHORT[::2], SHORT[1::2])]
    mass = np.zeros(n)
    for r, a, b, c, s in all_: mass[a] += np.exp(-c / 700); mass[b] += np.exp(-c / 700)
    mass += [3.0 * (x.startswith(('助動詞', '助詞')) and '文語' not in x) for x in ids]                 # the small words that hold a sentence together keep their own type
    mass[sorted(helper)] += 3.0                                                                          # the helpers too
    te, de = (next(i for i, x in enumerate(ids) if x == '助詞,接続助詞,*,*,*,*,' + s) for s in 'てで')
    if CLASSES >= n: k, table = np.arange(n), np.clip(np.rint(m / 64), 0, 255).astype(np.uint8)
    else: k, table = classes(m, mass)
    best = {}; words = {}
    for r, a, b, c, s in all_: best[r] = min(best.get(r, 99999), c)
    for r, a, b, c, s in all_:
        if c > most or c > best[r] + away or (s == katakana(r) != r and c > best[r] + 1500 and len(r) > 1): continue
        key = (s, int(k[a]), int(k[b])); d = words.setdefault(r, {}); d[key] = min(d.get(key, 99999), c)
    data = bytearray(); index = np.zeros(96 * 96 + 1, np.uint32); index[:] = 0xFFFFFFFF; at = 0; old = b''; bucket = -1; total = 0
    for code, r in sorted((bytes(HIRA[c] for c in r), r) for r in words):
        b = code[0] * 96 + (code[1] if len(code) > 1 else 0)
        if b != bucket: index[b] = len(data); bucket = b; old = b''
        e = b''
        for (s, a, z), c in sorted(words[r].items(), key=lambda x: x[1])[:40]:
            x = entry(r, s, a, z, c)
            if x: e += x; total += 1
        if not e: continue
        n0 = 0
        while n0 < min(len(old), len(code)) and old[n0] == code[n0]: n0 += 1
        data += bytes((n0, len(code) - n0)) + code[n0:] + struct.pack('<H', len(e)) + e; old = code
    last = len(data)
    for i in range(96 * 96, -1, -1):
        if index[i] == 0xFFFFFFFF: index[i] = last
        last = index[i]
    noun = int(k[1851]); name = int(k[1920]); head = 32
    out = struct.pack('<8I', 0x31414A4F, CLASSES, head, head + CLASSES ** 2, head + CLASSES ** 2 + index.nbytes, noun, name, int(k[te]) | int(k[de]) << 16) + table.tobytes() + index.tobytes() + data
    nt = ctypes.windll.ntdll; ws, x, size = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_ulong(); nt.RtlGetCompressionWorkSpaceSize(0x102, ctypes.byref(ws), ctypes.byref(x))
    pack = ctypes.create_string_buffer(len(out) * 2); assert not nt.RtlCompressBuffer(0x102, out, len(out), pack, len(pack), 4096, ctypes.byref(size), ctypes.create_string_buffer(ws.value))
    os.makedirs(os.path.join(HERE, 'data'), exist_ok=True); open(os.path.join(HERE, 'data', 'ja.lz'), 'wb').write(struct.pack('<I', len(out)) + pack.raw[:size.value]); open(os.path.join(HERE, 'data', 'ja.bin'), 'wb').write(out); print('ja.bin', len(words), 'readings', total, 'words', len(out), 'bytes, packed', size.value)
if __name__ == '__main__': main()
