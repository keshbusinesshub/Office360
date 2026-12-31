"""Builds OFFICE 360 (app/) from the untouched ONLYOFFICE package (engine/).
Run:  python brand/build.py
OFFICE 360 is a modified version of ONLYOFFICE Desktop Editors 10.0.0 (AGPL-3.0)."""
import base64, ctypes, io, json, os, re, shutil, struct, subprocess, sys
from ctypes import wintypes as wt
import pymupdf
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC, APP, OUT = (os.path.join(ROOT, d) for d in ('engine', 'app', 'brand')); APP = os.path.abspath(os.environ.get('O360_APP', APP))
OLD, NEW = 'ONLYOFFICE', 'OFFICE 360'          # same length, so in-place patching is safe
MODIFIED = '2026-12-26'
NOTICE = (f'OFFICE 360 is a modified version (modified {MODIFIED}) based on the original ONLYOFFICE '
          'software developed by Ascensio System SIA. Licensed under GNU AGPL v3, without warranty. '
          'Not affiliated with or endorsed by Ascensio System SIA or Microsoft.')
assert len(OLD) == len(NEW)

def must(cond, msg):
    if not cond: sys.exit('BUILD FAILED: ' + msg)

def rd(p, mode='rb', **k):
    with open(p, mode, **k) as f: return f.read()

def wr(p, d):
    with open(p, 'wb') as f: f.write(d if isinstance(d, bytes) else d.encode('utf-8'))

# ---------- artwork ----------
# "Four apps" mark: one piece each for Word, Sheet, PowerPoint and PDF (256-unit grid; rounded corners tl, tr, br, bl)
TILE, HUES = '#F3F5FA', ('#2F6BFF', '#18A873', '#E5484D', '#F59A23')
PIECES = [((50, 34, 122, 122), (1, 0, 0, 1)), ((134, 50, 222, 122), (1, 1, 0, 0)),
          ((134, 134, 206, 222), (0, 1, 1, 0)), ((34, 134, 122, 206), (0, 0, 1, 1))]
def icon(size):
    s = size * 4; im = Image.new('RGBA', (s, s)); d = ImageDraw.Draw(im)
    small = size <= 24                             # tiny sizes: no tile, larger mark, so it stays readable
    k = s/256 * (1.3 if small else 1)
    if not small: d.rounded_rectangle((0, 0, s-1, s-1), s*.22, fill=TILE)
    for (box, r), c in zip(PIECES, HUES):
        d.rounded_rectangle([s/2+(v-128)*k for v in box], 22*k, fill=c, corners=tuple(map(bool, r)))
    return im.resize((size, size), Image.LANCZOS)

SIZES = [16, 20, 24, 32, 40, 48, 64, 128, 256]
def make_ico(path): icon(256).save(path, sizes=[(n, n) for n in SIZES], append_images=[icon(n) for n in SIZES[:-1]])

def piece(box, r, c, k=.088, q=22*.088):
    x, y, X, Y = (10+(v-128)*k for v in box); a, b, e, f = (q*v for v in r); n = lambda *v: ' '.join(f'{i:.4g}' for i in v)
    return (f'<path fill="{c}" d="M{n(x+a, y)}H{n(X-b)}Q{n(X, y, X, y+b)}V{n(Y-e)}Q{n(X, Y, X-e, Y)}H{n(x+f)}Q{n(x, Y, x, Y-f)}V{n(y+a)}Q{n(x, y, x+a, y)}Z"/>')
MARK = ''.join(piece(b, r, c) for (b, r), c in zip(PIECES, HUES))
def glyphs(x, y, h):
    """'OFFICE 360' as stroked paths: no font needed (Qt and browser render alike)."""
    G = {'O': (6, 'M1.8 0H4.2Q6 0 6 1.8V6.2Q6 8 4.2 8H1.8Q0 8 0 6.2V1.8Q0 0 1.8 0Z'), 'F': (4.6, 'M0 8V0H4.6M0 4H4'),
         'I': (0, 'M0 0V8'), 'C': (5.2, 'M5.2 0H1.8Q0 0 0 1.8V6.2Q0 8 1.8 8H5.2'), 'E': (4.6, 'M4.6 0H0V8H4.6M0 4H4'),
         '3': (4.8, 'M0 0H3.2Q4.8 0 4.8 1.6V2.4Q4.8 4 3.2 4H1M3.2 4Q4.8 4 4.8 5.6V6.4Q4.8 8 3.2 8H0'),
         '6': (5, 'M4.4 0H1.8Q0 0 0 1.8V6.2Q0 8 1.8 8H3.2Q5 8 5 6.4V5.4Q5 3.8 3.2 3.8H0')}
    G['0'] = G['O']; k = h/8; out = ''
    for ch in NEW:
        if ch == ' ': x += 3*k; continue
        w, p = G[ch]; out += f'<path transform="translate({x:.2f} {y}) scale({k:.3f})" d="{p}"/>'; x += (w+2.1)*k
    return out
def wordmark(c): return MARK + f'<g fill="none" stroke="{c}" stroke-width="1.35">{glyphs(21, 6.4, 7.2)}</g>'
def svg(body): return f'<svg width="85" height="20" viewBox="0 0 85 20" xmlns="http://www.w3.org/2000/svg">{body}</svg>'

# ---------- program files ----------
def strip_signature(b):
    """An edited program can't keep the vendor's signature; remove it cleanly."""
    b = bytearray(b); pe = struct.unpack_from('<I', b, 60)[0]; opt = pe+24
    must(struct.unpack_from('<H', b, opt)[0] == 0x20B, 'expected a 64-bit program')
    d = opt+112+4*8; off, size = struct.unpack_from('<II', b, d)
    if off: b = b[:off]; struct.pack_into('<II', b, d, 0, 0)
    struct.pack_into('<I', b, opt+64, 0)
    return bytes(b)

def patch_strings(b):
    n = 0
    for enc, z in (('latin1', b'\0'), ('utf-16le', b'\0\0')):      # standalone product name only
        a, c = z+OLD.encode(enc)+z, z+NEW.encode(enc)+z; n += b.count(a); b = b.replace(a, c)
    for tail in (' Desktop Editors', ' Editors'):                  # version info (Task Manager)
        for key in ('FileDescription', 'ProductName'):
            a = (key+'\0').encode('utf-16le')
            for m in list(re.finditer(re.escape(a)+rb'(?:\0\0)?'+re.escape((OLD+tail).encode('utf-16le')), b)):
                s = m.group().replace(OLD.encode('utf-16le'), NEW.encode('utf-16le')); b = b[:m.start()]+s+b[m.end():]; n += 1
    return b, n

def patch_logo(b):
    """The title-bar logo is stored as plain SVG, once per theme: swap it, padded to the same length."""
    hits = 0
    for m in list(re.finditer(rb'<svg [^>]*viewBox="0 0 85 20">.*?</svg>\s*', b, re.S)):
        c = '#fff' if b'fill="#fff"' in m.group() else '#444'
        new = svg(wordmark(c)).encode(); must(len(new) <= len(m.group()), 'new logo too large')
        b = b[:m.start()]+new.ljust(len(m.group()))+b[m.end():]; hits += 1
    # PNG copies used at 100-175% screen scaling
    for m in list(re.finditer(b'\x89PNG\r\n\x1a\n', b)):
        o = m.start(); w, h = struct.unpack_from('>II', b, o+16); room = struct.unpack_from('>I', b, o-4)[0]
        if (w, h) not in ((85, 20), (106, 25), (128, 30), (149, 35)): continue
        old = Image.open(io.BytesIO(b[o:o+room])).convert('RGBA')
        px = [q for q in struct.iter_unpack('4B', old.tobytes()) if q[3] > 200]; light = sum(q[0] for q in px)/len(px) > 150
        big = pymupdf.open('svg', svg(wordmark('#fff' if light else '#444')).encode())[0].get_pixmap(matrix=pymupdf.Matrix(8, 8), alpha=True)
        im = Image.frombytes('RGBa', (big.width, big.height), big.samples).convert('RGBA').resize((w, h), Image.LANCZOS)
        ink = (255,)*3 if light else (68,)*3
        hue = [tuple(bytes.fromhex(c[1:])) for c in HUES]
        def pick(R, G, B, A):                      # small palette: ink at a few opacities + the four colours
            if A > 40 and max(R, G, B)-min(R, G, B) > 60:
                i = min(range(4), key=lambda i: sum((x-y)**2 for x, y in zip((R, G, B), hue[i])))
                return steps + i*len(ops) + min(range(len(ops)), key=lambda j: abs(ops[j]-A))
            return round(A/255*(steps-1))
        for steps, ops in ((8, (120, 255)), (6, (120, 255)), (5, (120, 255)), (6, (255,)), (4, (255,))):
            pal = [ink+(round(255*i/(steps-1)),) for i in range(steps)]+[u+(v,) for u in hue for v in ops]
            q = Image.new('P', (w, h)); q.putpalette([v for c in pal for v in c[:3]])
            q.putdata([pick(*t) for t in struct.iter_unpack('4B', im.tobytes())])
            f = io.BytesIO(); q.save(f, 'PNG', optimize=True, bits=4, transparency=bytes(c[3] for c in pal))
            if f.tell() <= room: break
        must(f.tell() <= room, f'PNG logo {w}x{h} too large'); b = b[:o]+f.getvalue().ljust(room, b'\0')+b[o+room:]; hits += 1
    return b, hits

K = ctypes.WinDLL('kernel32', use_last_error=True)
ENUM = ctypes.WINFUNCTYPE(wt.BOOL, wt.HMODULE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
LANG = ctypes.WINFUNCTYPE(wt.BOOL, wt.HMODULE, ctypes.c_void_p, ctypes.c_void_p, wt.WORD, ctypes.c_void_p)
K.LoadLibraryExW.restype = wt.HMODULE; K.LoadLibraryExW.argtypes = [wt.LPCWSTR, wt.HANDLE, wt.DWORD]
K.EnumResourceNamesW.argtypes = [wt.HMODULE, ctypes.c_void_p, ENUM, ctypes.c_void_p]
K.EnumResourceLanguagesW.argtypes = [wt.HMODULE, ctypes.c_void_p, ctypes.c_void_p, LANG, ctypes.c_void_p]
for f in ('FindResourceW', 'LoadResource', 'LockResource', 'BeginUpdateResourceW'): getattr(K, f).restype = ctypes.c_void_p
K.FindResourceW.argtypes = [wt.HMODULE, ctypes.c_void_p, ctypes.c_void_p]
K.LoadResource.argtypes = K.SizeofResource.argtypes = [wt.HMODULE, ctypes.c_void_p]
K.LockResource.argtypes = [ctypes.c_void_p]; K.FreeLibrary.argtypes = [wt.HMODULE]
K.UpdateResourceW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, wt.WORD, ctypes.c_char_p, wt.DWORD]
K.EndUpdateResourceW.argtypes = [ctypes.c_void_p, wt.BOOL]; K.BeginUpdateResourceW.argtypes = [wt.LPCWSTR, wt.BOOL]

def ico_images(p):
    d = rd(p); n = struct.unpack_from('<H', d, 4)[0]; r = []
    for i in range(n):
        e = d[6+16*i:22+16*i]; size, off = struct.unpack('<II', e[8:]); r.append((e[:12], d[off:off+size]))
    return r

def replace_icon(exe, old_ico, new_ico):
    h = K.LoadLibraryExW(exe, None, 2); must(h, 'cannot open '+exe); names = []; icons = []
    def key(n): return n if n < 65536 else ctypes.wstring_at(n)
    def collect(lst):
        def cb(_h, t, n, _p):
            def lc(_a, _b, _c, lang, _d): lst.append((key(n), lang)); return True
            K.EnumResourceLanguagesW(h, t, n, LANG(lc), None); return True
        return ENUM(cb)
    cb1, cb2 = collect(names), collect(icons)
    K.EnumResourceNamesW(h, 14, cb1, None); K.EnumResourceNamesW(h, 3, cb2, None)
    def load(t, n):
        buf = ctypes.create_unicode_buffer(n) if isinstance(n, str) else None
        r = K.FindResourceW(h, ctypes.addressof(buf) if buf else n, t); return ctypes.string_at(K.LockResource(K.LoadResource(h, r)), K.SizeofResource(h, r))
    old = {im for _, im in ico_images(old_ico)}; target = []
    for n, lang in names:
        g = load(14, n); ids = [struct.unpack_from('<H', g, 6+14*i+12)[0] for i in range(struct.unpack_from('<H', g, 4)[0])]
        if any(load(3, i) in old for i in ids): target.append((n, lang))
    nxt = max(i for i, _ in icons if isinstance(i, int))+1; K.FreeLibrary(h)
    if not target: return 0
    u = K.BeginUpdateResourceW(exe, False); must(u, 'cannot update icon'); imgs = ico_images(new_ico)
    for n, lang in target:
        g = struct.pack('<HHH', 0, 1, len(imgs))
        for e, im in imgs:
            must(K.UpdateResourceW(u, 3, nxt, lang, im, len(im)), 'icon image'); g += e+struct.pack('<H', nxt); nxt += 1
        buf = ctypes.create_unicode_buffer(n) if isinstance(n, str) else None
        must(K.UpdateResourceW(u, 14, ctypes.addressof(buf) if buf else n, lang, g, len(g)), 'icon group')
    must(K.EndUpdateResourceW(u, False), 'saving icon'); return len(target)

def fix_pdf_edit_text():
    """PDF > Edit Text lost the words inside tables: the engine turned them into a table the editor cannot read.
    Switch its table builder off (CPage::m_bIsBuildTables), so cells arrive as normal text and lines."""
    d = os.path.join(APP, 'editors/sdkjs/pdf/src/engine'); p = os.path.join(d, 'drawingfile.wasm'); b = rd(p)
    on, off = bytes.fromhex('41013a009205'), bytes.fromhex('41003a009205')      # i32.const 1/0; i32.store8 offset=658
    must(b.count(on) == 1, 'PDF table switch not found (new engine version?)'); wr(p, b.replace(on, off))
    p = os.path.join(d, 'drawingfile.js'); s = rd(p).decode('utf-8'); start = '(function(window,undefined){'
    old = 'if(mode==2){data=ptr.getMemory(true);ptr.free();return data}'
    must(s.count(old) == 1 and s.count(start) == 1, 'PDF page reader not found (new engine version?)')
    s = s.replace(old, 'if(mode==2){var data=ptr.getMemory(true);ptr.free();return office360KeepOneLine(data)}')
    wr(p, s.replace(start, start+rd(os.path.join(OUT, 'pdf_edit_text.js')).decode('utf-8')))

PDF_CODE = bytes.fromhex(   # the rest of CFontEmbedded::EncodeUnicode, up to where the changed part ends
       '488d91c0000000448b06e82901000085c00f85fa000000488d93b0000000448b07488bcbe80f010000e9e3000000418b2848'
       '8db9b0000000448bc5488bd7e8f500000085')
def fix_pdf_letters():
    """PDF > Edit Text broke Sinhala, Tamil and Hindi: these use many shapes per letter, and Word labels some shapes as a space.
    1. engine: two "spaces" in a row were merged and the second part was lost -> never merge (CContText::AddTextBack)
    2. editor: a "space" was never drawn -> draw it with its own shape (CPdfRunSpace.SetGrapheme); real spaces are blank anyway
    3. saving: the shape was looked up by letter, so all forms of a letter became one -> look it up by its number first
       (CFontEmbedded::EncodeUnicode: drop the jump that treats CID fonts differently)
       and when a CID font has no list of numbers, its codes are the numbers ("ffi" was saved as "f")
    4. typing: letters were taken one by one from the PDF's cut-down font, so vowel signs could not join
       -> type scripts whose letters join (Hebrew to Myanmar, Khmer) in the full font (CPdfDrawingPrototype.EnterText)
    5. saving: with the standard fonts (Helvetica, Times...) a letter was measured at the size of the text before it, so letters overlapped
       or spread out -> reload the font when the size changes, as for name and style (CPdfWriter::put_FontSize: also set m_bNeedUpdateTextFont)
    Saving runs from a snapshot of the editor (pdf/sdk-all.bin), so that is made again too; the other snapshots stay original."""
    for f, old, new in (('pdf/src/engine/drawingfile.wasm', bytes.fromhex('41204604402001410010a807'), bytes.fromhex('417f4604402001410010a807')),
                        ('word/sdk-all.js', b'd.prototype.qqc=function(){this.G_=AscFonts.kza}', b'd.prototype.qqc=function(f){this.G_=this.ZMb&&f}'),
                        ('word/sdk-all.js', b'[t];void 0!==v&&(q=', b'[t];void 0!==v&&!/[\\u0590-\\u109f\\u1780-\\u17ff\\u200c\\u200d]/.test(String.fromCodePoint(t))&&(q='),
                        ('../../converter/PdfFile.dll', bytes.fromhex('8b417883e80783f804762e')+PDF_CODE, bytes.fromhex('4883b9c800000000742f90')+PDF_CODE[:46]+bytes.fromhex('8b417883e80783f80477c78b0685c074c1e9cd000000')),
                        ('../../converter/PdfFile.dll', bytes.fromhex('f20f100a33c00f28c1f20f5c81780200000f540598da0500660f2f0578dc05007608f20f118978020000c3cccccccccc'),
                         bytes.fromhex('0f120a33c00f28c1f20f5c81780200000f540599da0500660f2f0579dc0500760e0f138978020000c6810803000001c3'))):
        p = os.path.normpath(os.path.join(APP, 'editors/sdkjs', f)); b = rd(p)
        if f.endswith('.dll'): b = strip_signature(b)
        must(b.count(old) == 1 and (len(old) == len(new) or f.endswith('.js')), 'PDF letter fix not found in '+f+' (new engine version?)'); wr(p, b.replace(old, new))
    sdk = os.path.join(APP, 'editors/sdkjs'); snap = os.path.join(sdk, 'pdf/sdk-all.bin'); os.remove(snap)
    subprocess.run([os.path.join(APP, 'converter/x2t.exe'), '-create-js-snapshots'], cwd=os.path.join(APP, 'converter'), stdin=subprocess.DEVNULL, timeout=120)
    must(os.path.exists(snap) and os.path.getsize(snap) > 4_000_000, 'PDF snapshot was not made')
    for k in ('word', 'cell', 'slide', 'visio'): shutil.copy2(os.path.join(SRC, 'editors/sdkjs', k, 'sdk-all.bin'), os.path.join(sdk, k, 'sdk-all.bin'))

def fix_pdf_font_names():
    """PDF > Edit Text, saving: three standard fonts are misspelled in PdfFile.dll, so italic Times was saved as wrong symbols.
    Times-Oblique -> Times-Italic, Times-BoldOblique -> Times-BoldItalic (one letter shorter: the length checks change too),
    Helvetice-BoldOblique -> Helvetica-BoldOblique (CPdfWriter::IsEmbeddedBase14, CPdfEditor::IsBase14, c_sStandardFontNames)
    Also: the font was looked up by name plus bold/italic marks; when these differed (bold italic Times) another font was used, again wrong
    symbols. These names already say bold/italic -> second lookup in CPdfWriter::GetBaseFont14 without the marks, as GetEmbeddedFont does"""
    p = os.path.join(APP, 'converter/PdfFile.dll'); b = strip_signature(rd(p)); h = bytes.fromhex
    names = [('Times-Oblique', 'Times-Italic\0'), ('Times-BoldOblique', 'Times-BoldItalic\0')]
    edits = [(o.encode(e), n.encode(e)) for o, n in names for e in ('latin1', 'utf-16le')] + [('Helvetice-BoldOblique'.encode('utf-16le'), 'Helvetica-BoldOblique'.encode('utf-16le'))]
    edits += [(h('4983fe0d752e488d0ddb162200'), h('4983fe0c752e488d0ddb162200')), (h('4983fb0d752d488d0df7501f00'), h('4983fb0c752d488d0df7501f00')),
              (h('4883fe08488d55c8490f43d74d3bf27523488d0dbc162200'), h('83fe08488d55c8490f43d74983fe107523488d0dbc162200')),
              (h('488bd34983fa087203488b134c3bdf7530488d0dd9501f00'), h('535a4983fa087203488b134983fb107530488d0dd9501f00')),
              (h('410fb684248d02000088442431410fb684248c02000088442430'), h('31c0909090909090908844243131c09090909090909088442430'))]
    for o, n in edits:
        must(b.count(o) == 1 and len(o) == len(n), 'PDF font name fix not found (new engine version?)'); b = b.replace(o, n)
    wr(p, b)

def wasm_edit(b, edits):
    """Replace code in a .wasm where the length changes: function and section sizes are written again."""
    def leb(i):
        r = k = 0
        while True:
            c = b[i]; i += 1; r |= (c & 127) << k; k += 7
            if c < 128: return r, i
    def enc(n):
        o = b''
        while n > 127: o += bytes([n & 127 | 128]); n >>= 7
        return o+bytes([n])
    out, i, used = b[:8], 8, [0]*len(edits)
    while i < len(b):
        t = b[i]; n, j = leb(i+1); end = j+n
        if t != 10: out += b[i:end]; i = end; continue
        cnt, k = leb(j); body = [enc(cnt)]
        for _ in range(cnt):
            m, k = leb(k); f = b[k:k+m]; k += m
            for x, (old, new) in enumerate(edits):
                if old in f: used[x] += f.count(old); f = f.replace(old, new)
            body += [enc(len(f)), f]
        body = b''.join(body); out += b'\x0a'+enc(len(body))+body; i = end
    must(used == [1]*len(edits), f'PDF engine code not found {used} (new engine version?)'); return out

def fix_pdf_lines():
    """PDF > Edit Text lost chart grid lines: when a drawing with several separate lines was trimmed to its page area, every line
    but the last was first turned into a closed loop (CGraphicsPath::GetSubPaths), and the trimming then dropped it.
    For line drawings (stroke only) leave open lines open; filled shapes and the trim area still get closed.
    CalcBooleanOperation passes "stroke only" in the lowest bit of the result address (always 0 otherwise)."""
    H = bytes.fromhex; eps = '447b14ae47e17a843f'; p = os.path.join(APP, 'editors/sdkjs/pdf/src/engine/drawingfile.wasm')
    gap = lambda a, c: f'20{a:02x}20{c:02x}a199{eps}66'                         # |a-c| >= 0.01
    start = H('230041206b22042400200041003602082000420037020041')
    wr(p, wasm_edit(rd(p), [
        (H('20064194046a2001108620'), H('20064194046a'+'2004410146'+'6a'+'2001108620')),     # address + (fill type == stroke)
        (H('02247f0a7c')+start, H('03247f0a7c017f'+'20004101712130'+'2000417e712100')+start),   # new local 48 = flag, address cleaned
        (H('024002400240'+gap(38, 44)+'0d00'), H('024002400240'+gap(38, 44)+gap(39, 43)+'72'+'203071'+'0d02'+gap(38, 44)+'0d00'))]))

def t1_codes(b, name):
    """Glyph number (as the engine counts) -> character code, read from the Type 1 font `name` inside b (PdfFile.dll)."""
    i = b.index(b'/FontName /'+name); s = b.rindex(b'%!PS-AdobeFont', 0, i); e = b.index(b'eexec', i)+5
    enc = {n: int(c) for c, n in re.findall(rb'dup (\d+) ?/(\w+) put', b[s:e])}
    while b[e] in b'\r\n ': e += 1
    r, o = 55665, bytearray()
    for c in b[e+6:e+6+int.from_bytes(b[e+2:e+6], 'little')]: o.append(c ^ (r >> 8)); r = ((c+r)*52845+22719) & 65535
    o = bytes(o); q = o.index(b'begin', o.index(b'/CharStrings'))+5; names = []
    while (m := re.compile(rb'\s*/([\w.]+) (\d+) \S+ ').match(o, q)):
        names.append(m[1]); q = re.compile(rb'\s*\S+').match(o, m.end()+int(m[2])).end()
    j = names.index(b'.notdef'); names[0], names[j] = names[j], names[0]
    codes = [enc.get(n, 0) for n in names]; must(len(codes) > 180 and codes.count(0) == 1, 'font table '+str(name)); return codes

O360_JS = """a.AscCommon.o360={dash:function(v){var n=v.length,i,s=0;for(i=0;i<n;i++)s+=v[i];if(!n||s<=0)return null;if(n%2){v=v.concat(v);n*=2}if(n>6||(n==6&&(Math.abs(v[4]-v[2])>99||Math.abs(v[5]-v[3])>99)))n=2;
if(n==2)return 1073741824+Math.min(16383,Math.round(v[0]/10))*16384+Math.min(16383,Math.round(v[1]/10));for(i=s=0;i<4;i++)s=s*128+(v[i]<=0?0:1+Math.max(0,Math.min(126,Math.round(126*Math.log(v[i]/50)/Math.log(1200)))));
return 1073741824+(n==4?1:2)*268435456+s},undash:function(c,w){var t=(c>>28)&3,v=[],i;if(!t)v=[((c>>14)&16383)/100,(c&16383)/100];else{for(i=3;i>=0;i--){var k=(c>>(7*i))&127;v.push(k?.05*Math.pow(1200,(k-1)/126):0)}if(t==2)v.push(v[2],v[3])}
for(i=0;i<v.length;i+=2)if(!v[i]){v[i]=w||.1;v[i+1]=Math.max(v[i+1]-v[i],v[i]/2)}return v.map(function(x){return 2*x})},
sym:{Symbol:[SYM0],ZapfDingbats:[SYM1]},win:[8364,0,8218,402,8222,8230,8224,8225,710,8240,352,8249,338,0,381,0,0,8216,8217,8220,8221,8226,8211,8212,732,8482,353,8250,339,0,382,376],
code:function(f,g,u){if(!u||1!=u.length||!f||0!==f.indexOf("Embedded: "))return u;f=f.substr(10);var c=this.sym[f];if(c)return c[g]?[c[g]]:u;c=u[0];if(!/^(Helvetica|Times|Courier)(-|$)/.test(f)||c<128||(c>159&&c<256))return u;
c=this.win.indexOf(c);return c<0?null:[c+128]}};"""

def fix_pdf_dashes_and_symbols():
    """PDF > Edit Text:
    1. dashed lines became solid: the PDF reader knew the dashes but did not hand them to the editor (CShape::ToBin)
       -> it now also writes them (line attribute 16: count, then lengths in 1/1000 mm); the editor packs them into the "dash type"
       number (2^30 and up, CLn.prstDash), so copying, undo and saving keep them, and unpacks them when drawing (CShapeDrawer.CheckDash)
    2. Symbol / ZapfDingbats letters (not included in the PDF) were saved as other symbols; also quotes, bullets and long dashes in
       Helvetica, Times, Courier: the Unicode number was written, not the font's own code -> send that code (CMetafile.tg);
       letters these fonts do not have are written in Arial, Times New Roman, Courier New. Widths are now measured by glyph number (PdfFile.dll)
       (a tick standing alone was lost: ticks got control-character numbers, and those count as blanks -> give them their Unicode characters)
    3. some programs label Symbol with the table for normal letters (WinAnsiEncoding), so alpha was read as "a" -> ignore it, as Adobe does"""
    H = bytes.fromhex; sdk = os.path.join(APP, 'editors/sdkjs')
    def leb(n):
        o = b''
        while n > 127: o += bytes([n & 127 | 128]); n >>= 7
        return o+bytes([n])
    ld = lambda o, op='28', al='02': H(op+al)+leb(o)                             # load from address + o
    out = H('2000')+ld(4); byte, num = H('10c801'), H('10c501')                   # writer; WriteBYTE, AddInt
    endattr = out+H('41fb01')+byte+out+H('410010a402')+H('2000')+ld(16)+H('2006')+ld(492)   # after the line width: end of attributes, then the colour
    start = H('020d7f017c230041206b2203240020002802002106200028')
    dash = (H('2006')+ld(512, '2d', '00')+H('41054604'+'40')+out+H('4110')+byte+out+H('2006')+ld(520)+H('2210')+num+H('4100210f')
            + H('02400340'+'200f20104e0d01')+out+H('2006')+ld(516)+H('200f4103746a2b0300'+'44'+'0000000000408f40'+'a2fc02')+num+H('200f41016a210f0c000b0b0b'))
    join = H('2000')+ld(32)+H('2103'+'0240'+'2000')+ld(20)+H('22044101470d00')
    symbol = (H('2000')+ld(160)+H('220304'+'7f'+'2003')+ld(4)+H('2d0000'+'220341d30046'+'200341da0046'+'72'+'05'+'4100'+'0b'+'2000')+ld(32)
              + H('410048'+'71'+'0440'+'41002105'+'20004100')+ld(1448, '36')+H('0b'))
    # ZapfDingbats: character code -> Unicode, for codes that still have the font's own name (list of names at 3095392), Gfx8BitFont::Gfx8BitFont
    def con(n):                                                                  # i32.const n
        o = b'\x41'
        while not -64 <= n < 64: o += bytes([n & 127 | 128]); n >>= 7
        return o+bytes([n & 127])
    pick = lambda val, cond: val+H('2003')+cond+H('1b2103')                       # local 3 = val if cond
    same = lambda c: H('2004')+con(c)+H('46')
    span = lambda a, n, u: pick(H('2004')+con(u-a)+H('6a'), H('2004')+con(a)+H('6b')+con(n)+H('49'))
    uni = H('2004')+con(0x26C0)+H('6a2103')+span(0x21, 94, 0x2701)+span(0x80, 14, 0x2768)+span(0xAC, 10, 0x2460)
    for c, u in ((0x25, 0x260E), (0x2A, 0x261B), (0x2B, 0x261E), (0x48, 0x2605), (0x6C, 0x25CF), (0x6E, 0x25A0), (0x73, 0x25B2), (0x74, 0x25BC), (0x75, 0x25C6), (0x77, 0x25D7),
                 (0xA8, 0x2663), (0xA9, 0x2666), (0xAA, 0x2665), (0xAB, 0x2660), (0xD5, 0x2192), (0xD6, 0x2194), (0xD7, 0x2195)): uni += pick(con(u), same(c))
    slot = H('2004410274')                                                       # code * 4
    ticks = (H('2000')+ld(160)+H('220304'+'7f'+'2003')+ld(4)+H('2d0000'+'41da0046'+'05'+'4100'+'0b'+'2000')+ld(32)+H('410048'+'71'+'0440'+'41212104'+'0340')
             + H('2000')+slot+H('6a')+ld(164)+H('2201')+H('450440052001')+slot+ld(3095392)+H('460440')+uni+H('200841f0006a')+slot+H('6a2003360200'+'0b0b')
             + H('200441016a220441ff01490d00'+'0b0b'))
    made = H('41c0d7c20141003602'+'0041bf36200841f0006a22031001')
    p = os.path.join(sdk, 'pdf/src/engine/drawingfile.wasm'); b = rd(p)
    b = wasm_edit(b, [(made, ticks+made), (start, H('030d7f017c027f')+start[5:]), (endattr, dash+endattr), (join, symbol+join)]); wr(p, b)

    p = os.path.join(APP, 'converter/PdfFile.dll'); b = strip_signature(rd(p)); codes = [t1_codes(b, n) for n in (b'StandardSymL', b'Dingbats')]
    # CPdfWriter::EncodeGID: measure with a small new function (in the free space after the code): number mode on, measure glyph, mode off
    fn = H('5356574883ec30'+'488bd9488bf2498bf8'+'c744242801000000488d542428488b01ff5048'+'488bcb488bd64c8bc7488b01ff90d8000000'
           + '8364242800488d542428488bcb488b01ff5048'+'4883c4305f5e5bc3')
    old = H('418b042489459b488b0f488b014c8d459b488d55c7ff90d8000000'); must(b.count(old) == 1, 'PDF measure code not found (new engine version?)')
    h = b.index(b'.text\0\0\0'); size, rva, raw, at = struct.unpack_from('<4I', b, h+8)
    i = b.index(old); free = at+size+15 & ~15; must(free+len(fn) <= at+raw and not any(b[free:at+raw]), 'no room in PdfFile.dll')
    call = H('488b0f488d55c74c8bc6e8'); new = (call+struct.pack('<i', free-(i+len(call)+4))).ljust(len(old), b'\x90')
    b = b[:i]+new+b[i+len(old):]; b = b[:free]+fn+b[free+len(fn):]; b = b[:h+8]+struct.pack('<I', free+len(fn)-at)+b[h+12:]; wr(p, b)

    p = os.path.join(sdk, 'word/sdk-all.js'); b = rd(p).decode('utf-8')
    js = O360_JS.replace('\n', '')
    for i, c in enumerate(codes): js = js.replace(f'SYM{i}', ','.join(map(str, c)))
    for o, n in (('a.AscCommon.mpd=wa;', 'a.AscCommon.mpd=wa;'+js),
                 ('case 2:p.rjf(r.rb());break;case 3:p.bH(r.Ya())}}for(;', 'case 2:p.rjf(r.rb());break;case 3:p.bH(r.Ya());break;case 16:var o3=[];for(var o4=r.Ya();0<o4;o4--)o3.push(r.Ya());p.B4d(AscCommon.o360.dash(o3))}}for(;'),
                 ('else if(this.Zi.nv&&this.Zi.nv()&&AscCommon.mpd[this.am.DL])', 'else if(this.am.DL>=1073741824)x=AscCommon.o360.undash(this.am.DL,this.rZa);else if(this.Zi.nv&&this.Zi.nv()&&AscCommon.mpd[this.am.DL])'),
                 ('this.aii=function(w){null!=w&&w!==b&&(q.Od(n),q.xZ(0,w),', 'this.aii=function(w){null!=w&&w!==b&&(q.Od(n),q.xZ(0,w>255?0:w),'),
                 ('AscFormat.Pa(L.DL)?Hb.DL=L.DL:', 'AscFormat.Pa(L.DL)?Hb.DL=L.DL>255?0:L.DL:'),
                 ('ZVa:function(pa,Ja,X,za){this.Memory.sa(Ya.Z3i);', 'ZVa:function(pa,Ja,X,za){var o3=za;za=AscCommon.o360.code(this.Xx.za,pa,za);if(null===za){var o4=this.Xx.za,o5=(/Bold/.test(o4)?1:0)|(/Obl|Ita/.test(o4)?2:0);'
                  'this.Memory.sa(Ya.vog);this.Memory.Zo(/: T/.test(o4)?"Times New Roman":/: C/.test(o4)?"Courier New":"Arial");this.Memory.sa(Ya.b4i);this.Memory.Ja(o5);this.Memory.sa(Ya.uog);this.Memory.lli(o3[0]);this.Memory.ge(Ja);this.Memory.ge(X);'
                  'this.Memory.sa(Ya.vog);this.Memory.Zo(o4);this.Memory.sa(Ya.b4i);this.Memory.Ja(Math.max(this.Xx.hf,0));return}this.Memory.sa(Ya.Z3i);')):
        must(b.count(o) == 1, f'PDF dash/symbol fix: {b.count(o)}x {o[:50]}'); b = b.replace(o, n)
    wr(p, b.encode('utf-8'))

# ---------- build ----------
def fix_pdf_box_width():
    """PDF > Edit Text: after bold, italic or another font, the end of the line was cut off. The text goes from the PDF's own font to the full
    font, which loads a moment later; the box was measured before that and never again -> measure it when the font is there (checkRunPdf in
    word/Editor/Run.js: checkExtentsByDocContent). Also do this for every font and paragraph in the box, not only the first one."""
    p = os.path.join(APP, 'editors/sdkjs/word/sdk-all.js'); b = rd(p)
    old = b'function(){G.Tcf[C.ec()]&&(delete G.Tcf[C.ec()],\r\ny.Xd.g1b(),C.$oa(),C.Ag(),C.ej())}'
    new = b'function(){delete G.Tcf[C.ec()];y.Xd.g1b();C.$oa();C.Bu&&C.Bu(!0);C.Ag();C.ej()}'
    must(b.count(old) == 1 and b.count(b'prototype.Bu=function(na,Fa)') == 1, 'PDF box width fix not found (new engine version?)'); wr(p, b.replace(old, new))

def fix_pdf_text_height():
    """PDF > Edit Text, saving: text moved up a little (0.2 to 1 pt, several pt when lines of different sizes made one paragraph). The PDF reader
    and the editor work out the height above a line of text in different ways, so the top of the box did not give the right line position.
    1. engine: hand over where the first and last line stand on the page, in the "space before/after" fields (always 0 in these boxes; CParagraph::ToBin)
    2. pdf_edit_text.js: use them to set the top of the box and the line height, then set these fields back to 0
    3. editor: in a PDF, a line with a fixed height stands at 80% of that height, whatever the font (private_RecalculateLineMetrics)"""
    H = bytes.fromhex; p = os.path.join(APP, 'editors/sdkjs/pdf/src/engine/drawingfile.wasm'); end = H('2b03102107'+'2001410110c801')
    wr(p, wasm_edit(rd(p), [(H('20002b03702107'+'2001410110c801'), H('200028028401'+'41086b'+'280200')+end),     # last text line -> m_dBot
                            (H('20002b03682107'+'2001410110c801'), H('200028028001'+'280200')+end)]))            # first text line -> m_dBot
    p = os.path.join(APP, 'editors/sdkjs/word/sdk-all.js'); b = rd(p)
    old = b'if(!Qb.mo){var Zc=ac.em+ac.Vu+ac.uA,'                                 # em, Vu, uA: above the line, below it, gap; a gap below 0 would lift the text
    must(b.count(old) == 1 and b.count(b'Asc.editor.Wj()?new AscPDF.') >= 1, 'PDF text height fix not found (new engine version?)')
    wr(p, b.replace(old, b'if(!Qb.mo&&Asc.SG===hc.ac.Ck&&Asc.editor&&Asc.editor.Wj&&Asc.editor.Wj()){var o3=ac.em+ac.Vu+ac.uA;ac.em=.8*o3;ac.Vu=Math.min(ac.Vu,.2*o3);ac.uA=.2*o3-ac.Vu}else '+old))

def fix_pdf_small_text():
    """PDF > Edit Text, saving: small raised or lowered letters (m2, H2O) got smaller and moved. The editor draws them at 65% of the size of the text
    and at a fixed height, but the PDF reader handed over the already small size, without decimals, and no height.
    1. engine: write the text size with decimals (CContText::ToBin)  2. pdf_edit_text.js: size / 0.65 and the true height for these letters
    (packed: size + 2^24, height + 276824064), the exact size for other text (10.5 was saved as 10)
    3. editor: unpack them; the difference from the fixed height goes into the setting "Position" (Wd)"""
    H = bytes.fromhex; p = os.path.join(APP, 'editors/sdkjs/pdf/src/engine/drawingfile.wasm')
    head = H('41e400'+'027f'+'2042'+'44000000000000f041'+'63'+'2042'+'440000000000000000'+'66'+'71'+'0440'+'2042')
    wr(p, wasm_edit(rd(p), [(head+H('ab0c010b41000b41e4006c22'), head+H('440000000000005940a2'+'44000000000000e03fa0'+'ab0c010b41000b22'))]))
    p = os.path.join(APP, 'editors/sdkjs/word/sdk-all.js'); b = rd(p)
    for o, n in ((b'case 2:t=p.Ya();0>t?k.rj=AscCommon.SD:0<t&&(k.rj=AscCommon.NB);break;',
                  b'case 2:t=p.Ya();0>t?k.rj=AscCommon.SD:0<t&&(k.rj=AscCommon.NB);134217728<Math.abs(t)&&k.Nb&&(k.Wd=(Math.abs(t)-276824064)/36000-(0>t?-.141:.35)*k.Nb*25.4/72);break;'),
                 (b'case 17:t=p.Ya()/100;t=2*t+.5>>0;t/=2;k.Nb=t;', b'case 17:t=p.Ya();16777216<=t?t=(t-16777216)/100:(t=2*(t/100)+.5>>0,t/=2);k.Nb=t;'),
                 (b'.slice(0,-1),G,C,Y.jqa())}else', b'.slice(0,-1),G,C,Y.jqa()*(void 0===Y.Wd?1:.65))}else')):
        must(b.count(o) == 1, f'PDF small text fix: {b.count(o)}x {o[:50]}'); b = b.replace(o, n)
    wr(p, b)

def fix_pdf_bold_font():
    """PDF > Edit Text: after bold or italic, "8", "9", "!", the quote sign and spaces were saved as wrong signs, and Times or Courier became Arial.
    For bold and italic the editor changes from the PDF's own font to a Windows font. The PDF reader names that font, but for the standard fonts it
    named ASCW3 (a font with a few marks only), Open Sans or Caladea. -> Helvetica: Arial, Times: Times New Roman, Courier: Courier New;
    ASCW3 for any other font: one of these three, by its name (Asc.editor.tGa: PDF font -> Windows font)"""
    p = os.path.join(APP, 'editors/sdkjs/word/sdk-all.js'); b = rd(p)
    o = b'x.DBc||(Asc.editor.tGa["Embedded: "+x.name]=T.Ifa())'
    n = (b'x.DBc||(Asc.editor.tGa["Embedded: "+x.name]=function(f,w){f=f.replace(/^[A-Z]{6}\\+/,"");'
         b'if(!/^(Helvetica|Times|Courier)(-(Roman|Bold|Italic|Oblique|BoldItalic|BoldOblique))?$/.test(f)&&w&&"ASCW3"!==w)return w;'
         b'return/courier|mono|consol|typewriter/i.test(f)?"Courier New":!/sans/i.test(f)&&/times|roman|serif|georgia|garamond|cambria|book|palatino/i.test(f)?'
         b'"Times New Roman":"Arial"}(x.name,T.Ifa()))')
    must(b.count(o) == 1, 'PDF bold font fix not found (new engine version?)'); wr(p, b.replace(o, n))

def fix_pdf_joined_letters():
    """PDF > Edit Text: bold, italic or another font dropped letters when one shape in the PDF stands for several ("office" -> "ofce").
    1. engine: it kept only the first letter of each shape. Its full table (CharCodeToUnicode) is now kept as well: its address goes after the
       last entry of the font's letter table (CPdfFontList, both kinds of font), and GetGIDByUnicode writes the font's address to 1000
    2. pdf_edit_text.js (office360Letters) reads all letters from there; the editor uses them when it changes to a Windows font
    3. Sinhala, Tamil, Hindi, Arabic...: Word writes wrong or empty letters into the PDF for many shapes, so the word cannot be built again
       -> keep the PDF's own font and its shapes, and make them bolder or slanted. Marked by "complex script bold/italic" (jv, rr) of the text itself,
       which only a user's bold or italic sets (o360b; the engine copies bold into jv later, for all text); as font style 4 and 8 it goes to the screen (font class AG) and to the PDF (CPdfWriter::UpdateFont: NeedDoBold, NeedDoItalic).
       Another font name is not used for these letters."""
    H = bytes.fromhex; sdk = os.path.join(APP, 'editors/sdkjs')
    p = os.path.join(sdk, 'pdf/src/engine/drawingfile.wasm'); free = H('41df2f20011003'); b = rd(p)
    must(b.count(H('2006410274'+'10a6012208450d001a0340')) == 2, 'PDF letter table not found (new engine version?)')
    b = wasm_edit(b, [(H('200228022445'+'0d04'+'200228021c220045'), H('41e807'+'2002'+'360200'+'200228022445'+'0d04'+'200228021c220045'))])
    keep = H('2002'+'0440'+'2002'+'2006'+'410274'+'6a'+'2001'+'360200'+'05')+free+H('0b')
    for tail in ('2007280290014100200a1b360200200241016a22022006470d000b20080b2102', '20072f0190012002200a1b360200200241016a22022006470d000b20080b2102'):
        mid = H(tail+'41c0d7c20141003602'+'00'); b = wasm_edit(b, [(mid+free, mid+keep)])
    old = H('2006410274'+'10a6012208450d001a0340'); new = H('2006410274'+'41046a'+'10a6012208450d001a0340')
    b = wasm_edit(b, [(old+x, new+x) for x in (H('41c0d7c20141003602002001'), H('41c0d7c2014100360200200741'))]); wr(p, b)

    p = os.path.join(sdk, 'pdf/src/engine/drawingfile.js'); s = rd(p).decode('utf-8')
    for o, n in (('var ptr=this._getGIDByUnicode(ID);', 'Module["HEAP32"][250]=0;var ptr=this._getGIDByUnicode(ID);'),
                 ('res[np2]=np1}ptr.free();return res}', 'res[np2]=np1}ptr.free();return office360Letters(res,Module["HEAP32"])}')):
        must(s.count(o) == 1, 'PDF letter reader not found (new engine version?)'); s = s.replace(o, n)
    wr(p, s)

    p = os.path.join(sdk, 'word/sdk-all.js'); b = rd(p).decode('utf-8')
    js = ('AscCommon.o360.joined=/[\\u0600-\\u0dff\\u0f00-\\u109f\\u1780-\\u17ff\\u200c\\u200d\\ufb50-\\ufdff\\ufe70-\\ufefc]/;'
          'AscCommon.o360.table=function(f){try{return Asc.editor.md().Ge.file.Pcj(f.substr(10))||{}}catch(x){return{}}};'
          'AscCommon.o360.letters=function(w,t){var o=t.o360&&t.o360[w.trd()];if(o&&o[0]===w.ra)return o;'
          'return 64256<=w.ra&&64262>=w.ra?Array.from(String.fromCharCode(w.ra).normalize("NFKC")).map(function(c){return c.codePointAt(0)}):[w.ra]};'
          'AscCommon.o360.keep=function(l,t){var j=this.joined,s=Object.keys(t).some(function(c){return j.test(String.fromCodePoint(+c))});'
          'return s&&l.some(function(w){return w.iHb()&&(w.Xv()||j.test(String.fromCodePoint(w.ra)))})};')
    loop = 'for(var u=0;u<q.aa.length;u++){var w=q.aa[u];w.iHb()&&(q.Un(u,1),q.Ng(u,w.Xv()?new AscWord.yz(w.ra):new AscWord.Du(w.ra)))}'
    now = ('var o1=AscCommon.o360,o2=o1.table(x);v=v.xa();if(o1.keep(q.aa,o2)){v.Mb.Kw(x);v.Nf=void 0;v.Yc&&q.la.Yc&&!q.la.jv&&(v.Yc=void 0);v.ee&&q.la.ee&&!q.la.rr&&(v.ee=void 0);return v}'
           'for(var o3=q.fe.Selection,o4=[o3.Da,o3.Aa,q.fe.Wa],o5=[0],o6=0,u=0;u<q.aa.length;u++){var w=q.aa[u];if(w.iHb()){var o7=o1.letters(w,o2);q.Un(u,1);'
           'for(var o8=0;o8<o7.length;o8++)q.Ng(u+o8,AscCommon.Xv(o7[o8])?new AscWord.yz(o7[o8]):new AscWord.Du(o7[o8]));u+=o7.length-1;o6+=o7.length-1}o5.push(u+1)}'
           'o6&&(o3.Da=o5[o4[0]],o3.Aa=o5[o4[1]],q.fe.Wa=o5[o4[2]]);')
    for o, n, c in (('return c<0?null:[c+128]}};', 'return c<0?null:[c+128]}};'+js, 1), (loop, now, 1),
                    ('C.Ag();C.ej()}))}}}if(void 0===b&&this.la.Jy(a)', 'C.Ag();C.ej()}))}}return v}if(void 0===b&&this.la.Jy(a)', 1),
                    ('!1===this.Fa.mo&&(a.jv=a.Yc,a.rr=a.ee,', 'a.o360b=(this.la.Yc&&this.la.jv?4:0)|(this.la.ee&&this.la.rr?8:0);!1===this.Fa.mo&&(a.jv=a.Yc,a.rr=a.ee,', 1),
                    ('&&f(this,a),ww(this,a)', '&&(a=f(this,a)),ww(this,a)', 1), ('&&f(k,a),ww(k,a)', '&&(a=f(k,a)),ww(k,a)', 2),
                    ('return new AscFonts.yhh(b,(d?1:0)|(f?2:0),e)', 'return new AscFonts.yhh(b,(d?1:0)|(f?2:0)|(b&&0===b.indexOf("Embedded: ")?this.o360b||0:0),e)', 1),
                    ('this.ukb,x,!1,!1,!1,!1,G))&&!0!==G&&(q.hS.OMa=this.za', 'this.ukb,x,!1,!1,!!(u&4),!!(u&8),G))&&!0!==G&&(q.hS.OMa=this.za', 1),
                    ('this.Imb.Nb=za.Ib;this.cA(this.Imb)},aB:', 'this.Imb.Nb=za.Ib;this.Imb.o3=X&12;this.cA(this.Imb);this.Imb.o3=0},aB:', 1),
                    ('1==pa.Yc&&(Ja+=1);var X=Ba.SB(pa.Nf.za,Ja,this.XK);X=u(X,Ja);this.Xx.za!=X', '1==pa.Yc&&(Ja+=1);pa.o3&&(Ja+=pa.o3);var X=Ba.SB(pa.Nf.za,Ja,this.XK);X=u(X,Ja);this.Xx.za!=X', 1)):
        must(b.count(o) == c, f'PDF joined letters fix: {b.count(o)}x {o[:50]}'); b = b.replace(o, n)
    wr(p, b.encode('utf-8'))

    # CPdfWriter::UpdateFont, where it ends for a font from the PDF: call a small new function (in the free space after the code) that sets NeedDoBold and NeedDoItalic
    p = os.path.join(APP, 'converter/PdfFile.dll'); b = strip_signature(rd(p)); old = H('32db4c896720488b55ff'+'4883fa08'); must(b.count(old) == 1, 'PDF font change code not found (new engine version?)')
    fn = H('4c896720'+'8a8f88020000'+'c0e902'+'88ca'+'80e201'+'889799020000'+'d0e9'+'80e101'+'888f98020000'+'488b55ff'+'c3')
    h = b.index(b'.text\0\0\0'); size, rva, raw, at = struct.unpack_from('<4I', b, h+8); new = at+size
    must(new+len(fn) <= at+raw and not any(b[new:at+raw]), 'no room in PdfFile.dll'); i = b.index(old)+2
    b = b[:i]+b'\xe8'+struct.pack('<i', new-(i+5))+b'\x90'*3+b[i+8:]; b = b[:new]+fn+b[new+len(fn):]; wr(p, b[:h+8]+struct.pack('<I', size+len(fn))+b[h+12:])

def fix_pdf_page_corner():
    """PDF > Edit Text (and all else drawn on a page), saving: pages whose corner is not at 0,0 (cropped pages).
    The program draws from 0,0 and has to move everything to the real corner: x = left of the crop box, y = its top - page height.
    It did so only when the page itself has a CropBox, with a formula that is right only when the MediaBox starts at 0,0, so text landed off the page;
    and pictures (saved as patterns, which are placed from 0,0 whatever the drawing position) were never moved, so they were cut off.
    PdfFile.dll gets small functions at the end of its code: corner() -> xmm4, xmm5 from the page's boxes (0,0 for normal pages: nothing changes);
    one for CPdfEditor::EditPage (two places; after undoing what the page's own content left, so the order is right too), one for a cleared page, one for pictures.
    Redaction had the same fault: on such pages the text under the black box stayed in the saved file. Three more functions: areas() gives the areas to the
    remover in the page's own numbers (as CPdfReader does), after() places the black boxes, height() does the same for text changed with Edit Text before.
    Redaction also dropped the last lines of a drawing with several separate lines or shapes: it counted the points and the closings, but not the gap marks
    between the parts, and stopped too early. gaps() is "all entries - points", used only by the three redaction loops."""
    H = bytes.fromhex; p = os.path.join(APP, 'converter/PdfFile.dll'); b = bytearray(strip_signature(rd(p)))
    # room: make the code section 512 bytes longer in the file (its last memory page has space), so all later sections move by 512
    pe = struct.unpack_from('<I', b, 60)[0]; n = struct.unpack_from('<H', b, pe+6)[0]; opt = pe+24; sec = opt+struct.unpack_from('<H', b, pe+20)[0]
    size, rva, raw, at = struct.unpack_from('<4I', b, sec+8); start = rva+size+15 & ~15; end = at+raw; more = 512
    must(b[sec:sec+5] == b'.text' and struct.unpack_from('<I', b, opt+36)[0] == more and start+more-16 <= struct.unpack_from('<I', b, sec+40+12)[0], 'no room in PdfFile.dll')
    foff = lambda r: next(r-v+o for v, o, z in (struct.unpack_from('<I', b, sec+40*i+12)+struct.unpack_from('<I', b, sec+40*i+20)+struct.unpack_from('<I', b, sec+40*i+16) for i in range(n)) if v <= r < v+z)
    dbg, dbgn = struct.unpack_from('<2I', b, opt+112+6*8)
    for i in range(dbgn//28):
        o = foff(dbg)+28*i+24; v = struct.unpack_from('<I', b, o)[0]
        if v >= end: struct.pack_into('<I', b, o, v+more)
    for i in range(1, n):
        o = sec+40*i+20; v = struct.unpack_from('<I', b, o)[0]
        if v: struct.pack_into('<I', b, o, v+more)
    struct.pack_into('<I', b, opt+4, struct.unpack_from('<I', b, opt+4)[0]+more); struct.pack_into('<I', b, sec+16, raw+more)
    b[end:end] = bytes(more)

    def find(h, count=1):
        h = H(h); must(b.count(h) == count, f'PDF page corner code: {b.count(h)}x {h.hex()[:40]}'); i = -1; r = []
        for _ in range(count): i = b.index(h, i+1); r.append(i-at+rva)
        return r if count > 1 else r[0]
    get_box = find('48895c2410'+'56'+'4883ec20'+'33c0'+'488bda'+'488902'+'48894208'+'48894210'+'48894218'+'498bd0')
    t1, t2 = find('0f104530'+'0f11442428'+'f20f104528'+'f20f11442420', 2)                        # EditPage: CPage::Transform(matrix) is called 38 bytes on
    cm, cm2 = (t+43+struct.unpack_from('<i', b, t+39-rva+at)[0] for t in (t1, t2)); must(cm == cm2, 'PDF page corner: cm')
    a1, a2 = find('4584ff'+'7471'+'8b542468', 2)                                                 # EditPage: the old move (skipped from now on, its place is used below)
    code = bytearray(); base = start; pos = lambda: base+len(code)
    def put(*h):
        for x in h: code.extend(H(x) if isinstance(x, str) else b'\xe8'+struct.pack('<i', x[0]-(pos()+5)))
    def func():
        code.extend(b'\xcc'*(-len(code) % 16)); return pos()
    corner = func()
    put('53', '4881ec90000000', '488bd9')                                                       # push rbx; sub rsp,90h; rbx = page
    put('48b8'+b'MediaBox'.hex(), '4889442460', '488364246800', '48c744247008000000', '48c74424780f000000')  # std::string at rsp+60h
    put('4c8d442460', '488d542420', (get_box,))                                                 # rsp+20h = MediaBox: left, bottom, right, top
    put('48b8'+b'CropBox\0'.hex(), '4889442460', 'c644247007', '488bcb', '4c8d442460', '488d542440', (get_box,))   # rsp+40h = CropBox
    put('f20f10642440', 'f20f5d642450', 'f20f106c2458', 'f20f5f6c2448', 'f20f10442420', 'f20f5d442430', 'f20f104c2438', 'f20f5f4c2428')  # left and top of both (corners can be in any order)
    put('488b442440', '480b442448', '480b442450', '480b442458', '7506', '0f28e0', '0f28e9')     # no CropBox: use the MediaBox
    put('f20f5fe0', 'f20f5de9', 'f20f5c6c2438', 'f20f586c2428')                                 # not outside the page; y = top - (page top - page bottom)
    put('4881c490000000', '5b', 'c3')
    track = func()  # rcx = page: note the drawing position "1 0 0 1 xmm0 xmm1" as the current one (CGrState::m_oMatrix), without writing it
    put('488b81c8000000', '48b9000000000000f03f', '488908', '48894818', '4883600800', '4883601000', 'f20f114020', 'f20f114828', 'c3')
    edit = func()   # rcx = page; matrix at rbp+10h; its x and y go to the caller's rsp+28h: corner * matrix
    put('53', '4883ec20', '488bd9', (corner,), '488bcb', '0f57c0', '0f57c9', (track,), '660f14e4', '660f14ed', '0f104510', '660f59c4', '0f104d20', '660f59cd', '660f58c1', '0f104d30', '660f58c1', '0f11442458', '4883c420', '5b', 'c3')
    clear = func()  # rcx = page: write "1 0 0 1 x y cm" unless both are 0
    put('53', '4883ec40', '488bd9', (corner,), '488bcb', '0f57c0', '0f57c9', (track,), '66480f7ee0', '66480f7eea', '480bc2', '7429', 'f20f11642428', 'f20f116c2430',
        'b801000000', 'f20f2ac8', 'f20f114c2420', '0f57d2', '0f57db', '488bcb', (cm,), '4883c440', '5b', 'c3')
    pic = func()    # rcx = page; position at rbp-80h and the caller's rsp+78h, goes to the pattern matrix at rbp+50h
    put('4883ec28', (corner,), 'f20f586580', 'f20f58ac24a8000000', 'f20f116550', 'f20f116d58', '4883c428', 'c3')
    must(len(code) <= more-16, 'PDF page corner code too long'); o = start-rva+at; must(not any(b[o:o+len(code)]), 'PdfFile.dll space in use'); b[o:o+len(code)] = code
    struct.pack_into('<I', b, sec+8, start-rva+len(code))
    def done(at_):
        must(len(code) <= 113, 'PDF page corner code too long'); o = at_+5-rva+at; b[o:o+113] = code+b'\xcc'*(113-len(code))
    a = find('f20f5c45a7'+'f2410f108fa0000000'); get_height = a+struct.unpack_from('<i', b, a-4-rva+at)[0]     # called just before this
    a = find('33d2'+'488b4d38'+'488b4928'+'e8'); font_type = a+15+struct.unpack_from('<i', b, a+11-rva+at)[0]     # end of CPdfEditor::Redact
    d = find('488d55a8'+'488d8d10020000'+'e8'); set_redact = d+16+struct.unpack_from('<i', b, d+12-rva+at)[0]
    base = a1+5; code.clear(); areas = pos()  # rdx = areas (x, y, x, y...), page of the file at rbp-18h: x += crop left - media left; y -= media bottom
    put('488b45e8', '488b4018', 'f20f104020', 'f20f5c00', 'f20f104808', '4c8b02', '4c3b4208', '7324', 'f20f10d0', 'f2410f5810', 'f2410f1110',
        'f2410f105008', 'f20f5cd1', 'f2410f115008', '4983c010', 'ebd6'); code.extend(b'\xe9'+struct.pack('<i', set_redact-(pos()+5)))
    done(a1); base = a2+5; code.clear(); after = pos()  # rcx = page: the new content stands at 0,0, what follows is meant from the corner
    put('53', '4883ec20', '488bd9', (corner,), '488bcb', '0f57c0', '0f57c9', 'f20f5cc4', 'f20f5ccd', (track,), '33d2', '488bcb', '4883c420', '5b')
    code.extend(b'\xe9'+struct.pack('<i', font_type-(pos()+5)))
    height = pos() # CPdfWriter::AddRedact: y counts from the page height, not from the top of the crop box
    put('4883ec28', '498b4e18', (get_height,), 'f20f1145df', '4c8b0f', '488b4708', '4883c428', 'c3')
    gaps = pos()   # rcx = CGraphicsPath: number of entries that are not points (closings and gaps)
    def iat(name):  # address of an imported function: its slot(s) hold the place of its name
        o = b.index(name); must(b.count(name) == 1, 'PdfFile.dll import '+name.decode())
        v = next(o-f+v for v, f, z in (struct.unpack_from('<I', b, sec+40*i+12)+struct.unpack_from('<I', b, sec+40*i+20)+struct.unpack_from('<I', b, sec+40*i+16) for i in range(n)) if f <= o < f+z)
        t = struct.pack('<Q', v-2); return [k for k in range(end+more & ~7, len(b)-8, 8) if b[k:k+8] == t]
    def rvas(name): return [k-f+v for k in iat(name) for v, f, z in (struct.unpack_from('<I', b, sec+40*i+12)+struct.unpack_from('<I', b, sec+40*i+20)+struct.unpack_from('<I', b, sec+40*i+16) for i in range(n)) if f <= k < f+z]
    def calls(name): t = rvas(name); return [(m.start()-at+rva, x) for m in re.finditer(b'\xff\x15', b[:end]) for x in [m.start()-at+rva+6+struct.unpack_from('<i', b, m.start()+2)[0]] if x in t]
    points = calls(b'?GetPointCount@CGraphicsPath@Aggplus@@QEBAKXZ\0'); closes = calls(b'?GetCloseCount@CGraphicsPath@Aggplus@@QEBAIXZ\0')
    must(len(closes) == 3 and points, f'PDF redaction count {len(closes)} {len(points)}')
    put('53', '4883ec20', '488b5908', '8b1b'); code.extend(b'\xff\x15'+struct.pack('<i', points[0][1]-(pos()+6))); put('29c3', '89d8', '4883c420', '5b', 'c3')
    done(a2)
    def patch(r, old, new):
        o = r-rva+at; must(b[o:o+len(H(old))] == H(old) and len(new) == len(H(old)), 'PDF page corner place'); b[o:o+len(new)] = new                 # EditPage: skip the old move ...
    call = lambda r, f: b'\xe8'+struct.pack('<i', f-(r+5))
    for r in (a1, a2): patch(r, '4584ff7471', H('4584ffeb71'))
    for r, page in ((t1, '498bcc'), (t2, '498bce')):                                              # ... and add the right one to the matrix
        must(b[r-rva+at+35:r-rva+at+38] == H(page), 'PDF page corner page register'); patch(r, '0f1045300f11442428', H(page)+call(r+3, edit)+b'\x90')
    c = find('41837f4000'+'745a'+'498b4d28'+'488b11'+'ff5220'); patch(c, '41837f4000745a498b4d28', H('498b4d28')+call(c+4, clear)+b'\xeb\x56')
    q = find('f20f116550'+'f20f116d58'+'f2440f115c2438'); patch(q, 'f20f116550f20f116d58', H('488b4f18')+call(q+4, pic)+b'\x90')
    old = b[a+10-rva+at:a+15-rva+at].hex(); patch(a+10, old, call(a+10, after)); old = b[d+11-rva+at:d+16-rva+at].hex(); patch(d+11, old, call(d+11, areas))
    h = find('4c8b0f'+'488b4708'+'492bc1'+'48c1f803'+'4885c0'+'7470'); patch(h, '4c8b0f488b4708', call(h, height)+b'\x90\x90')
    for c, _ in closes: patch(c, b[c-rva+at:c-rva+at+6].hex(), call(c, gaps)+b'\x90')
    wr(p, bytes(b))

def fix_pdf_redact_box():
    """PDF > Apply Redactions on screen: on pages whose MediaBox does not start at height 0 the black box was drawn too high or low, often off the page.
    CPdfReader::DrawPageOnRenderer took "crop top + media bottom - y", but y is kept as "crop top - media bottom - y on the page". The four corners: + -> -"""
    p = os.path.join(APP, 'editors/sdkjs/pdf/src/engine/drawingfile.wasm'); b = rd(p)
    m = [x for x in re.finditer(rb'\x20(.)\x2b\x03\x38\x20(.)\x2b\x03\x08(\xa0)\x20.\x20.\x41.\x72\x6a\x2b\x03\x00\xa1', b, re.S) if x[1] == x[2]]
    must(len(m) == 4 and m[3].start()-m[0].start() < 2000, f'PDF redaction box {len(m)}'); b = bytearray(b)
    for x in m: b[x.start(3)] = 0xa1
    wr(p, bytes(b))

def fix_pdf_open_password():
    """PDFs locked with RC4 or 128-bit AES that also have another owner password lost their pages when they were opened with the normal password, edited with
    Edit PDF and saved. PdfFile.dll (CEncrypt::UpdateKey) tried the password only as the owner's, and the save stopped half-way when that was wrong.
    Now it then tries it as the normal password too, with its own check, as it already did for 256-bit AES. The lock itself and the owner password stay the same."""
    p = os.path.join(APP, 'converter/PdfFile.dll'); b = bytearray(strip_signature(rd(p))); H = bytes.fromhex
    pe = struct.unpack_from('<I', b, 60)[0]; sec = pe+24+struct.unpack_from('<H', b, pe+20)[0]
    size, addr, raw, at = struct.unpack_from('<IIII', b, sec+8); must(b[sec:sec+5] == b'.text', 'PdfFile.dll looks different')
    start = H('488b41084c8b70184d85f6'+'751c'+'488d5028'+'48837a1810'+'7203'+'488b12'+'448b4038'+'e8'); must(b.count(start) == 1, 'PDF password check not found (new engine version?)')
    i = b.index(start); normal = i+13; target = lambda o: o+5+struct.unpack_from('<i', b, o+1)[0]           # normal: tries this+8 -> +28h; needs rax, rcx
    check = target(i+len(start)-1); must(b[i+len(start)+4] == 0xe9, 'PDF password check is different'); end = target(i+len(start)+4)
    call = H('448bc7'+'488d9510050000'+'488bce'+'e8'); at2 = [m.start()+len(call)-1 for m in re.finditer(re.escape(call), b[i:i+0x400])]
    at2 = [i+k for k in at2 if target(i+k) == check and b[i+k+5] == 0xe9 and target(i+k+5) == end]; must(len(at2) == 2, f'PDF owner password check {len(at2)}')
    here = at+size+15 & ~15; c = bytearray(H('84c0'+'0f85'))                                              # right: done
    c += struct.pack('<i', end-(here+len(c)+4)); c += H('488b4608'+'488bce'+'e9'); c += struct.pack('<i', normal-(here+len(c)+4))
    must(here+len(c) <= at+raw and not any(b[here:at+raw]), 'no room in PdfFile.dll'); b[here:here+len(c)] = c
    for k in at2: struct.pack_into('<i', b, k+6, here-(k+10))
    struct.pack_into('<I', b, sec+8, here+len(c)-at); wr(p, bytes(b))

def fix_pdf_owner_check():
    """The same older PDF locks: a password that is only the normal one was noted as the owner's, so a PDF whose owner does not allow changes could be edited
    without asking for the owner password (any text was accepted as one). 256-bit AES was right. Now the note is "no" in this case, on screen and when saving."""
    H = bytes.fromhex; p = os.path.join(APP, 'editors/sdkjs/pdf/src/engine/drawingfile.wasm')
    # the end of the block (0b) is also reached by the right owner password of 256-bit AES, so the "no" goes before it: this+12 = 0; return 1
    wr(p, wasm_edit(rd(p), [(H('450d01'+'0b2000410136020c41010c010b'), H('450d01'+'2000410036020c41010c02'+'0b2000410136020c41010c010b'))]))
    p = os.path.join(APP, 'converter/PdfFile.dll'); b = strip_signature(rd(p)); old = H('85c0741f488b442478c70001000000b801000000e9')
    must(b.count(old) == 1, 'PDF owner check not found (new engine version?)'); wr(p, b.replace(old, H('85c0741f488b442478c70000000000b801000000e9')))

def fix_save_passwords():
    """Saving a locked file as .pptm, .ppsx, .xltm or .xlsb lost its password without a word: ascdocumentscore.dll has a small table that says which
    file types get the password, and these were left out, although the converter can lock them. Table: 0 = yes, 1 = no, first entry = type 0x41."""
    p = os.path.join(APP, 'ascdocumentscore.dll'); b = bytearray(strip_signature(rd(p))); code = bytes.fromhex('8b013d010200007f2c742783e8413dc90000007720488d15')
    must(b.count(code) == 1, 'password table not found (new engine version?)'); t = b.index(code)+0x40
    for kind in (0x81, 0x87, 0x101, 0x103, 0x106): must(b[t+kind-0x41] == 0, 'password table is different')
    for kind in (0x84, 0x85, 0x107, 0x108): must(b[t+kind-0x41] == 1, 'password table is different'); b[t+kind-0x41] = 0
    wr(p, bytes(b))

def fix_xltm_type():
    """Excel refused .xltm files with macros: the converter left the type of an ordinary macro workbook in them. It replaces only the type of a workbook
    without macros. Now, when the new type is .xltm (its name has 0x37 letters), it also replaces the type of a macro workbook."""
    p = os.path.join(APP, 'converter/x2t.exe'); b = bytearray(strip_signature(rd(p))); H = bytes.fromhex
    pe = struct.unpack_from('<I', b, 60)[0]; sec = pe+24+struct.unpack_from('<H', b, pe+20)[0]
    parts = [struct.unpack_from('<IIII', b, sec+40*i+8) for i in range(struct.unpack_from('<H', b, pe+6)[0])]                   # size, address, file size, file place
    rva = lambda o: next(o-f+a for _v, a, z, f in parts if f <= o < f+z)
    size, addr, raw, at = parts[0]; must(b[sec:sec+5] == b'.text', 'x2t.exe looks different')
    old, to = 'application/vnd.ms-excel.sheet.macroEnabled.main+xml', 'application/vnd.ms-excel.template.macroEnabled.main+xml'
    name = (b'\0\0'+old.encode('utf-16le')+b'\0\0'); must(b.count(name) == 1 and len(to) == 0x37 and len(old) == 0x34, 'file type name not found'); name = rva(b.index(name)+2)
    call = H('4c8d45b0488d55d0488bcee8'); i = [m.start()+len(call)-1 for m in re.finditer(re.escape(call), b[at:at+raw])]
    i = [at+k for k in i if b.rfind(H('81eb05010000'), at+k-0x80, at+k) > 0 and b.rfind(H('41b84d000000'), at+k-0x80, at+k) > 0 and b.rfind(H('41b834000000'), at+k-0x80, at+k) > 0]
    must(len(i) == 1, 'file type code not found (new engine version?)'); i = i[0]; real = rva(i)+5+struct.unpack_from('<i', b, i+1)[0]
    here = at+size+15 & ~15; me = here-at+addr; c = bytearray()
    def rel(op, target): c.extend(op+struct.pack('<i', target-(me+len(c)+len(op)+4)))
    c += H('5356574883ec40'+'488bd9'+'498bf0'); rel(b'\xe8', real)                    # save registers; replace(dir, from, to) as before
    c += H('48837e1037'+'7500'); jump = len(c)                                          # new type is not .xltm: done
    rel(H('488d05'), name); c += H('4889442420'+'48c744243034000000'+'48c744243834000000'+'488bcb'+'488d542420'+'4c8bc6'); rel(b'\xe8', real)
    c[jump-1] = len(c)-jump; c += H('4883c4405f5e5bc3')
    must(here+len(c) <= at+raw and not any(b[here:at+raw]), 'no room in x2t.exe'); b[here:here+len(c)] = c
    struct.pack_into('<i', b, i+1, me-(rva(i)+5)); struct.pack_into('<I', b, sec+8, here+len(c)-at); wr(p, bytes(b))

def fix_export_type():
    """The page gets the same answer (1) for a cancelled save and for a finished PDF or picture, so it could not warn that the new file has no password.
    Now a finished export answers with its file type (0x201 pdf, 0x209 pdf/a, 0x401 jpg, 0x405 png); cancel stays 1 and an error stays 2."""
    p = os.path.join(APP, 'ascdocumentscore.dll'); b = bytearray(strip_signature(rd(p)))
    old = bytes.fromhex('81fb78560000740a85db41b8020000007506'+'41b801000000')          # r8d = ebx is 0x5678 (cancel) or 0 ? 1 : 2
    must(b.count(old+bytes.fromhex('ba01000000ff90b0000000')) == 1 and b.count(bytes.fromhex('41f786dc05000000040000')) >= 1, 'end of save not found (new engine version?)')
    new = bytes.fromhex('6a024158'+'85db'+'450f4486dc050000'+'6681fb7856'+'7503'+'41ffc8')     # r8 = 2; ebx is 0: r8d = file type; cancel: r8d = 1
    must(len(new) == len(old), 'end of save: length'); i = b.index(old); b[i:i+len(old)] = new; wr(p, bytes(b))

def fix_locked_pdf_source():
    """A locked PDF saved as pictures failed, and saved as Word or a text type it gave an EMPTY file without a word: ascdocumentscore.dll did not give the
    converter the password of the PDF. It has a place for that password (job+0xD8) that stays empty for PDFs. When it is empty and the converter reads the
    opened file itself (job+0x118 has its name), the password of the document (job+0x98) is now sent as m_sPassword."""
    p = os.path.join(APP, 'ascdocumentscore.dll'); b = bytearray(strip_signature(rd(p))); H = bytes.fromhex
    pe = struct.unpack_from('<I', b, 60)[0]; sec = pe+24+struct.unpack_from('<H', b, pe+20)[0]
    size, addr, raw, at = struct.unpack_from('<IIII', b, sec+8); must(b[sec:sec+5] == b'.text', 'ascdocumentscore.dll looks different')
    code = H('4983bde800000000'+'746e'+'41f7042400020000'+'750a'+'4983bd2801000000'+'745a')      # job+0xD8 empty? skip; writes the tags
    must(b.count(code) == 1, 'password of the open file not found (new engine version?)'); i = b.index(code); rva = lambda o: o-at+addr
    # taken from the code that follows: lea rdx,<m_sPassword>; call add text; lea rdx,job+0xD8; call add string; lea rdx,</m_sPassword>
    parts = ((0x1e, '49c7c0ffffffff488d15'), (0x2c, '488d4c2448ff15'), (0x37, '498d95d8000000488d4c2448ff15'), (0x49, '49c7c0ffffffff488d15'))
    for o, h in parts: must(b[i+o:i+o+len(h)//2] == H(h), 'code that writes the password is different')
    to = lambda o: rva(i+o)+4+struct.unpack_from('<i', b, i+o)[0]                                   # address used by the instruction whose number is at o
    open_tag, add_text, add_string, close_tag = to(0x28), to(0x33), to(0x45), to(0x53)
    here = at+size+15 & ~15; me = rva(here); c = bytearray()
    def rel(op, target): c.extend(H(op)+struct.pack('<i', target-(me+len(c)+len(op)//2+4)))
    c += H('4883ec28'); skips = []
    for cond, jump in (('4983bde800000000', '75'), ('4983bd2801000000', '74'), ('4983bda800000000', '74')): c += H(cond+jump+'00'); skips.append(len(c))
    c += H('4983c8ff'); rel('488d15', open_tag); c += H('488d4c2478'); rel('ff15', add_text)
    c += H('498d9598000000'+'488d4c2478'); rel('ff15', add_string)
    c += H('4983c8ff'); rel('488d15', close_tag); c += H('488d4c2478'); rel('ff15', add_text)
    for k in skips: c[k-1] = len(c)-k
    c += H('4983bde800000000'+'488d642428'+'c3')                                                       # the compare that was replaced, then return (lea keeps its result)
    must(here+len(c) <= at+raw and not any(b[here:at+raw]), 'no room in ascdocumentscore.dll'); b[here:here+len(c)] = c
    b[i:i+8] = b'\xe8'+struct.pack('<i', me-(rva(i)+5))+H('0f1f00'); struct.pack_into('<I', b, sec+8, here+len(c)-at); wr(p, bytes(b))

def add_macro_warning():
    """Saving a file with macros (.xlsm, .docm, .pptm ...) makes a new file without them, and the original program does not say so.
    brand/macro_warning.js shows a message first; it is put at the end of the four editor pages (in the PDF editor only for passwords)."""
    js = rd(os.path.join(OUT, 'macro_warning.js')).decode('utf-8')
    for k in ('documenteditor', 'spreadsheeteditor', 'presentationeditor', 'pdfeditor'):
        p = os.path.join(APP, 'editors/web-apps/apps', k, 'main/index.html'); b = rd(p).decode('utf-8'); i = b.rfind('</body>')
        must(i > 0, 'editor page end '+k); wr(p, (b[:i]+'<script>\n'+js+'</script>\n'+b[i:]).encode('utf-8'))

def add_word_menu():
    """The right-click menu of documents, laid out like Microsoft Word's (see the top of brand/word_menu.js)."""
    p = os.path.join(APP, 'editors/web-apps/apps/documenteditor/main/index.html'); b = rd(p).decode('utf-8'); a, z = '<!--word-menu-->', '<!--/word-menu-->'
    b = re.sub(a+'.*?'+z+'\n?', '', b, flags=re.S); i = b.rfind('</body>'); must(i > 0, 'document page end')
    wr(p, (b[:i]+a+'<script>\n'+rd(os.path.join(OUT, 'word_menu.js')).decode('utf-8')+'</script>'+z+'\n'+b[i:]).encode('utf-8'))
    shutil.copytree(os.path.join(OUT, 'synonyms'), os.path.join(os.path.dirname(p), 'synonyms'), dirs_exist_ok=True)      # English synonyms (WordNet), made by brand/synonyms.py

def tab_svg(kind):
    """Small icon for the window tabs (drawn by Qt at 15-30 pixels, so a simple version: colour tile and white sign)."""
    a, b, sign = {'document': ('#5FA8FF', '#1230A8', '<path d="M5.4 4.4H7.8Q11 4.4 11 8T7.8 11.6H5.4Z"/>'),
                  'sheet': ('#6FDB86', '#085A3A', '<path d="M10.6 5.4Q9.9 4.3 8.1 4.3 5.7 4.3 5.7 6.1 5.7 7.5 8 7.9 10.5 8.4 10.5 9.9 10.5 11.7 8 11.7 6 11.7 5.3 10.4"/>'),
                  'slides': ('#FFA64D', '#B3141F', '<path d="M5.9 12.3V4.4H8.6Q10.9 4.4 10.9 6.7T8.6 9H6"/>'),
                  'pdf': ('#E5281C', '#8E0610', '<path d="M4.7 3.7H9L11.3 6V12.3H4.7ZM6.4 8H9.6M6.4 10.1H9.6" stroke-width="1.1"/>')}[kind]
    return (f'<svg width="15" height="15" viewBox="0 0 16 16" xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="a" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{a}"/>'
            f'<stop offset="1" stop-color="{b}"/></linearGradient></defs><rect width="16" height="16" rx="3.5" fill="url(#a)"/><g fill="none" stroke="#fff" stroke-width="1.7">{sign}</g></svg>').encode()

FAMILY = {'document': 'doc docm docx dotm dotx fodt odt ott rtf txt', 'sheet': 'csv fods ods ots xls xlsb xlsm xlsx xltm xltx', 'slides': 'fodp odp otp potm potx pps ppsm ppsx ppt pptm pptx', 'pdf': 'pdf docxf oform'}
def add_app_icons():
    """Own icons for documents, sheets, slides and PDF (brand/app_icons.py): icon files for shortcuts and file types, window tabs, start page and file lists."""
    sys.dont_write_bytecode = True; from app_icons import ICONS, app_icon
    d = os.path.join(APP, 'icons'); os.makedirs(d, exist_ok=True)
    for k in ICONS: app_icon(k, 256).save(os.path.join(d, k+'.ico'), sizes=[(n, n) for n in SIZES], append_images=[app_icon(k, n) for n in SIZES[:-1]])
    p = os.path.join(APP, 'editors.exe'); b = bytearray(rd(p)); done = []                # tab icons: SVG with its length in front
    for m in re.finditer(rb'<svg', bytes(b)):
        i = m.start(); x = b.rfind(b'<?xml', max(0, i-300), i); i = x if x > 0 else i; n = struct.unpack_from('>I', b, i-4)[0]; old = bytes(b[i:i+n])
        if n > 9000 or not old.rstrip().endswith(b'</svg>') or not re.search(rb'width="15(px)?"', old): continue
        kind = next((k for c, k in ((b'#446995', 'document'), (b'#3A8056', 'sheet'), (b'#B75B44', 'slides'), (b'#AA5252', 'pdf')) if c.lower() in old.lower()), None)
        if kind: new = tab_svg(kind); must(len(new) <= n, f'tab icon {kind} {len(new)} > {n}'); b[i:i+n] = new.ljust(n); done.append(kind)
    must(sorted(done) == ['document', 'pdf', 'pdf', 'sheet', 'slides'], f'tab icons: {done}'); wr(p, bytes(b))
    p = os.path.join(APP, 'index.html'); s = rd(p).decode('utf-8'); defs = css = ''
    def symbol(name, body):
        nonlocal s; s, n = re.subn(rf'(<symbol id="{name}" [^>]*>).*?</symbol>', lambda m: m[1]+body+'</symbol>', s, flags=re.S); must(n == 1, f'start page icon {name}: {n}')
    for k, names in FAMILY.items():
        f = io.BytesIO(); app_icon(k, 192).save(f, 'PNG', optimize=True); png = 'data:image/png;base64,'+base64.b64encode(f.getvalue()).decode()
        defs += f'<symbol id="app360-{k}" viewBox="0 0 256 256"><image width="256" height="256" href="{png}"/></symbol>'
        symbol({'document': 'docx', 'sheet': 'xlsx', 'slides': 'pptx', 'pdf': 'pdf'}[k]+'-big', f'<use href="#app360-{k}" x="4" y="0" width="100" height="100"/>')
        css += ','.join('.doc-format.'+n for n in names.split())+f'{{background:url({png}) center/24px 24px no-repeat!important}}'       # lists of files
        for n in names.split(): symbol(n, f'<use href="#app360-{k}" x="0" y="3" width="24" height="24"/>')
    i = s.index('<symbol id="docx-big"'); s = s[:i]+defs+s[i:]
    s = s.replace('</head>', '<style>.doc-type-item .format-label{display:none!important}'+css+'</style></head>', 1)       # the new icons already show the type
    wr(p, s)

def page_block(k, mark, js):
    """puts a script at the end of an editor page, between marks, so it can be renewed"""
    p = os.path.join(APP, 'editors/web-apps/apps', k, 'main/index.html'); b = rd(p).decode('utf-8'); a, z = f'<!--{mark}-->', f'<!--/{mark}-->'
    b = re.sub(a+'.*?'+z+'\n?', '', b, flags=re.S); i = b.rfind('</body>'); must(i > 0, 'editor page end '+k)
    wr(p, (b[:i]+a+'<script>\n'+js+'</script>'+z+'\n'+b[i:]).encode('utf-8'))

EDITORS = ('documenteditor', 'spreadsheeteditor', 'presentationeditor', 'pdfeditor')

def add_ribbon():
    """The ribbon laid out like Microsoft's (brand/ribbon.js); Sinhala and Tamil: no red lines, letters ready before typing (brand/sinhala.js); Update now in the File menu (brand/update_button.js)."""
    js = ''.join(rd(os.path.join(OUT, f)).decode('utf-8') for f in ('ribbon.js', 'sinhala.js', 'update_button.js'))
    for k in EDITORS: page_block(k, 'ribbon', js)

def add_kesh_article():
    """=kesh() and Enter, like =rand() in Microsoft Word: puts the products and services of KESH BUSINESS HUB into the file (brand/kesh.js; not in the PDF editor)."""
    for k in EDITORS[:3]: page_block(k, 'kesh-article', rd(os.path.join(OUT, 'kesh.js')).decode('utf-8'))

def add_formulas():
    """Excel functions that the spreadsheet engine does not have (brand/formulas.js), with their help texts."""
    p = os.path.join(APP, 'editors/sdkjs/cell/sdk-all.js'); js = rd(os.path.join(OUT, 'formulas.js')).decode('utf-8'); b = rd(p)
    for x in ('AscCommonExcel', '.F3i=', '.Gdb=', '.aha=', '.uYa=', '.iuj='): must(x.encode() in b, f'{x} not found in the spreadsheet engine (new engine version?)')
    wr(p, b+b'\n'+js.encode('utf-8'))
    p = os.path.join(APP, 'editors/web-apps/apps/spreadsheeteditor/main/resources/formula-lang/en_desc.json'); d = json.loads(rd(p).decode('utf-8-sig'))
    for line in rd(os.path.join(OUT, 'formulas_help.txt')).decode('utf-8').splitlines():
        if line.strip() and line[0] != '#': n, a, t, ad = line.split('\t'); d[n] = {'a': a, 'd': t, 'ad': ad}
    for n in re.findall(r"^    (?:def|tree)\('\w+', '([\w.]+)'", js, flags=re.M): must(n == 'O360CALL' or n in d, 'no help text for '+n)
    wr(p, json.dumps(d, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))

def fix_start_order():
    """Now and then a file stayed on the grey loading picture for good. Ten files of the page use another file while they load without naming it, so the loader sometimes ran them too early:
    "Cannot read properties of undefined (reading 'extend')" or "applicationPixelRatio is not a function". Fault of ONLYOFFICE 10.0.0; found 2026-12-31 by delaying files on purpose
    (without this fix Word, Excel, PowerPoint and PDF then stop every time) and by reading every start file with a parser. Now each file names what it needs."""
    c = 'common/main/lib/component/'; base, utils = c+'BaseView', 'common/main/lib/util/utils'
    need = {c+'ColorPaletteExt': [base], c+'HSBColorPicker': [base], c+'MaskedField': [base], c+'TextareaField': [base], 'common/main/lib/view/ExtendedColorDialog': [c+'Window'], 'pdfeditor/main/app/view/FormSettings': [base],
            c+'DimensionPicker': [utils], c+'ComboBoxFonts': [utils, 'common/main/lib/controller/Desktop'], 'documenteditor/main/app/controller/Main': [utils], 'presentationeditor/main/app/controller/Main': [utils]}
    for f, add in need.items():
        p = os.path.join(APP, 'editors/web-apps/apps', f+'.js'); s = rd(p, 'r', encoding='utf-8', newline='')
        m = re.search(r'define\(\[(.*?)[\s,]*\]', s, re.S); must(m and not any(f"'{x}'" in m[1] for x in add), f'start order {f}: new version?')
        wr(p, (s[:m.end(1)] + (',' if m[1].strip() else '') + ','.join(f"'{x}'" for x in add) + s[m.end(1):]).encode('utf-8'))

def fix_first_complex_letter():
    """Typing Sinhala, Tamil, Arabic...: the first letter in an empty paragraph went into a piece of its own, so it did not join with the next (also when opened in Microsoft Word).
    The engine asked "is this letter complex script?" only when the paragraph had text; now it always asks."""
    r = re.compile(rb'(\w+)\|\|!(\w+)&&!(\w+)\|\|\((\w+)=(\w+)\((\w+)\)\?\6:\1=(\w+)\(\6\),')
    for k in ('word', 'slide', 'cell'):
        p = os.path.join(APP, 'editors/sdkjs', k, 'sdk-all.js'); b, n = r.subn(rb'!\2&&!\3||(\4=\1?\1:\5(\6)?\6:\1=\7(\6),', rd(p)); must(n == 1, f'first letter fix {k}: {n} (new engine version?)'); wr(p, b)

def fix_emoji():
    """The engine keeps an emoji as one number above 65535, but three places cut it to 16 bits or read its first half twice, so another character came out:
    1. Excel: typing in a cell. 2. all: text with "All caps" or "Small caps" (wrong on the screen). 3. all: the writer for custom data inside a file (customXml); found by reading, our test file was saved right without this too."""
    for k in ('word', 'slide', 'cell'):
        p = os.path.join(APP, 'editors/sdkjs', k, 'sdk-all.js'); b = rd(p)
        b, n = re.subn(rb'(=(\w+)\.charCodeAt\((\w+)\);55296<=(\w+)&&57343>=\4&&\(\4=65536\+\(\(\4&1023\)<<10\|1023&\2\.charCodeAt\()\3\+\+\)', rb'\1++\3)', b); must(n == 1, f'emoji writer {k}: {n} (new engine version?)')
        b, n = re.subn(rb'(?<!,\w=)(String\.fromCharCode\((\w+)\)\.toUpperCase\(\)\.charCodeAt\(0\))', rb'(65535<\2?\2:\1)', b); must(n == 3, f'emoji capitals {k}: {n} (new engine version?)')
        if k == 'cell':
            b, n = re.subn(rb'(?<=W=)String\.fromCharCode\((v(?:\[G\])?)\)(?=[;,]this\.\w+\(W\))', rb'(65535<\1?String.fromCodePoint(\1):String.fromCharCode(\1))', b); must(n == 2, f'emoji in a cell: {n} (new engine version?)')
        wr(p, b)

def renew_snapshots():
    """Saving replays the edits in a second engine that starts from these files; they must hold the same changes as the engine, or the saved file differs from the screen."""
    sdk = os.path.join(APP, 'editors/sdkjs'); keep = {k: rd(os.path.join(sdk, k, 'sdk-all.bin')) for k in ('pdf', 'visio')}
    for k in ('word', 'cell', 'slide'): os.remove(os.path.join(sdk, k, 'sdk-all.bin'))
    subprocess.run([os.path.join(APP, 'converter/x2t.exe'), '-create-js-snapshots'], cwd=os.path.join(APP, 'converter'), stdin=subprocess.DEVNULL, timeout=120)
    for k in ('word', 'cell', 'slide'): p = os.path.join(sdk, k, 'sdk-all.bin'); must(os.path.exists(p) and os.path.getsize(p) > 4_000_000, f'{k} snapshot was not made')
    for k, b in keep.items(): wr(os.path.join(sdk, k, 'sdk-all.bin'), b)

def add_kesh_suite():
    """Kesh Ultimate Suite (plugins/kesh-suite): our own spreadsheet tools, as a plugin with its own ribbon tab.
    brand/kesh_bridge.js goes into the spreadsheet page; it gives the plugin what the plugin API lacks (see the top of that file)."""
    guid = '{8E1C5A60-7D0B-4B7E-9C36-4B45534B5355}'; src = os.path.join(ROOT, 'plugins', 'kesh-suite'); must(guid.encode() in rd(os.path.join(src, 'config.json')), 'Kesh suite guid')
    dst = os.path.join(APP, 'editors/sdkjs-plugins', guid); shutil.rmtree(dst, ignore_errors=True); shutil.copytree(src, dst)
    p = os.path.join(APP, 'editors/web-apps/apps/spreadsheeteditor/main/index.html'); b = rd(p).decode('utf-8'); a, z = '<!--kesh-bridge-->', '<!--/kesh-bridge-->'
    b = re.sub(a+'.*?'+z+'\n?', '', b, flags=re.S); i = b.rfind('</body>'); must(i > 0, 'spreadsheet page end')
    wr(p, b[:i]+a+'<script>\n'+rd(os.path.join(OUT, 'kesh_bridge.js')).decode('utf-8')+'</script>'+z+'\n'+b[i:])

HELP = 'https://office.keshbusinesshub.com/'
UPDATE = 'office360-update:now'      # opens the window of our update program (updater/), which is not part of the office programs: they stay offline

def add_help_and_about():
    """Help and About are ours and work offline (text: website/public/help.json, the same as on the help desk site).
    No button leads to the ONLYOFFICE website any more; the name, address and licence of the original maker stay in About."""
    apps = os.path.join(APP, 'editors/web-apps/apps'); names = {'documenteditor': 'Word', 'spreadsheeteditor': 'Excel', 'presentationeditor': 'PowerPoint', 'pdfeditor': 'PDF'}
    p = os.path.join(apps, 'api/documents/index.html'); b = rd(p).decode('utf-8')
    for a, z in (('goback: { url: "onlyoffice.com" }', 'goback: { url: "%s" }' % HELP),
                 ('url: "https://helpdesk.onlyoffice.com/?desktop=true"', 'url: "%s?app="+({word:"Word",cell:"Excel",slide:"PowerPoint",pdf:"PDF"}[urlParams["doctype"]]||"")' % HELP)):
        must(b.count(a) == 1, 'start page of the editors: '+a); b = b.replace(a, z)
    wr(p, b.encode('utf-8'))
    n = 0; link = re.compile(r"(?:https?://(?:www|helpcenter|support|community|api|helpdesk)\.onlyoffice\.com|mailto:[a-z]+@onlyoffice\.com)[^\s'\"<>]*")
    for d, _, fs in os.walk(apps):
        for f in fs:
            if f.endswith(('.js', '.html')):
                q = os.path.join(d, f); t = rd(q)
                if b'onlyoffice.com' not in t: continue
                t = t.decode('utf-8'); lines = t.split('\n')
                for i, l in enumerate(lines):
                    if not l.lstrip().startswith(('*', '//')): lines[i], k = link.subn(HELP, l); n += k
                wr(q, '\n'.join(lines).encode('utf-8'))
    must(n > 15, f'links to our help desk: {n}')
    about = json.loads(rd(os.path.join(ROOT, 'website/public/help.json')))
    p = os.path.join(apps, 'common/main/lib/view/About.js'); b = rd(p).decode('utf-8')
    a = """'<table id="id-about-licensor-info" cols="3" style="width: 100%;" class="margin-bottom">',"""; must(b.count(a) == 1, 'about page')
    # OFFICE 360 comes first, the maker's logo and address follow below it
    first = """'<table id="id-about-licensor-logo" cols="1" style="width: 100%; margin-top: 20px;">',"""; must(b.count(first) == 1, 'about logo')
    b = b.replace(first, """'<div style="text-align:center;padding-top:26px"><img src="../../common/main/resources/img/office360.png" width="72" height="72" alt=""><div style="font-size:24px;font-weight:600;margin-top:6px">OFFICE 360</div></div>',
                '"""+first[1:])
    shutil.copy(os.path.join(ROOT, 'website/public/office360.png'), os.path.join(apps, 'common/main/resources/img/office360.png'))
    q = os.path.join(apps, 'common/main/lib/controller/Desktop.js'); t = rd(q).decode('utf-8'); z = 'if ( filemenu.miNew.visible && !!cancreatenew ) {'
    must(t.count(z) == 1, 'online templates in the File menu'); wr(q, t.replace(z, 'if ( false ) { // the templates come from the internet').encode('utf-8'))
    b = b.replace(a, """'<div style="text-align:center;line-height:1.6;max-width:460px;margin:22px auto 0;padding:0 20px;user-select:text">',
                    '<div style="font-size:14px;font-weight:bold">Kesh Business Hub LLC</div>',
                    '<div>OFFICE 360 is free for home and business use, with no account and no payment. It works without internet, and your files stay on your computer.</div>',
                    '<div style="margin-top:12px"><a href="%s" target="_blank" style="display:inline-block;padding:5px 16px;border:1px solid currentColor;border-radius:4px;text-decoration:none">Update now</a></div>',
                    '<div style="margin-top:12px"><a href="%s" target="_blank">Help desk: office.keshbusinesshub.com</a></div>',
                    '<div style="margin-top:18px;opacity:.75">%s</div></div>',
                '""" % (UPDATE, HELP, NOTICE)+a[1:])
    b, k = re.subn(r"""'<a href="<%= publisherurl %>".*?</a>',""", "'',", b); must(k == 2, 'about links'); b = b.replace("supportemail: '"+HELP, "supportemail: '")
    wr(p, b.encode('utf-8'))
    css = ('body{font:15px/1.6 "Segoe UI",sans-serif;color:#1b2333;background:#fff;margin:0;padding:28px 34px;max-width:680px}h1{font-size:26px;font-weight:600;margin:0 0 14px}'
           'li{margin:0 0 8px}a{color:#1f57d6}.foot{margin-top:32px;padding-top:14px;border-top:1px solid #dfe4ee;color:#566079;font-size:13px}')
    esc = lambda x: x.replace('&', '&amp;').replace('<', '&lt;')
    page = lambda t, h: ('<!doctype html><html lang="en"><head><meta charset="utf-8"><title>%s</title><style>%s</style></head><body><h1>%s</h1>%s<p class="foot">Kesh Business Hub LLC. '
        'More help: <a href="%s" target="_blank">office.keshbusinesshub.com</a> (opens in your web browser).</p></body></html>' % (esc(t), css, esc(t), h, HELP)).encode('utf-8')
    for k, app in names.items():
        d = os.path.join(apps, k, 'main/resources/help/en'); os.makedirs(d, exist_ok=True); toc = []
        for group, head in ((app, app), ('Start', 'OFFICE 360')):
            for i, t in enumerate(x for x in about['topics'] if x['app'] == group):
                toc.append({'src': t['id']+'.htm', 'name': t['t'], **({'headername': head} if not i else {})})
                wr(os.path.join(d, t['id']+'.htm'), page(t['t'], '<ol>'+''.join('<li>'+esc(x)+'</li>' for x in t['s'])+'</ol>'))
        toc.append({'src': 'about.htm', 'name': 'About OFFICE 360'})
        wr(os.path.join(d, 'about.htm'), page('About OFFICE 360', f"<p>{esc(about['about'])}</p><p>It is free for home and business use, with no account and no payment.</p><p>{esc(NOTICE)}</p>"))
        wr(os.path.join(d, 'Contents.json'), json.dumps(toc, ensure_ascii=False).encode('utf-8'))

APP_COLORS = {'446995': '185ABD', '3A8056': '107C41', '40865C': '107C41', 'B75B44': 'C43E1C', 'AA5252': 'B3261E',   # Word, Excel, PowerPoint, PDF
              '38567A': '134A9C', '336B49': '0C6334', '854535': 'A33317', '8D4444': '8E1D17'}
WHITE = {'toolbar-header-*': '#EAEAEA', 'border-toolbar-active-panel-top': '#EAEAEA', 'background-pane': '#EAEAEA', 'background-pane-additional': '#EAEAEA', 'canvas-background': '#EAEAEA',
         'background-statusbar': '#F5F5F5', 'border-toolbar': '#D1D1D1', 'border-divider': '#D1D1D1', 'text-toolbar-header': '#242424', 'icon-toolbar-header': '#242424', 'text-normal': '#242424',
         'highlight-button-hover': '#F0F0F0', 'highlight-button-pressed': '#E0E0E0', 'highlight-button-pressed-hover': '#D6D6D6', 'border-regular-control': '#C7C7C7',
         'canvas-cell-title-background': '#F0F0F0', 'canvas-cell-title-border': '#D8D8D8', 'canvas-ruler-margins-background': '#EAEAEA'}


def add_colors():
    """The colours of Microsoft 365, measured from Word and Excel: the app colours in every theme, the light greys in the theme "White"."""
    apps = os.path.join(APP, 'editors/web-apps/apps'); n = w = 0; pat = re.compile('#('+'|'.join(APP_COLORS)+')', re.I)
    for d, _, fs in os.walk(apps):
        for f in fs:
            if not f.endswith(('.css', '.html')) and f != 'Themes.js': continue
            q = os.path.join(d, f); t = old = rd(q).decode('utf-8')
            t, k = pat.subn(lambda m: '#'+APP_COLORS[m[1].upper()], t); n += k
            m = re.search(r':root \.theme-white\{--toolbar-header-document[^}]*\}', t)
            if m:
                s = m[0]
                for name, v in WHITE.items():
                    s, k = re.subn(r'(--'+name.replace('*', '(?:document|spreadsheet|presentation|pdf|visio)')+r':)#[0-9A-Fa-f]{6}(?=[;}])', r'\g<1>'+v, s); must(k >= 1, f'{f}: colour {name}')
                t = t[:m.start()]+s+t[m.end():]; w += 1
            if f == 'Themes.js':   # colours remembered from an older version are read again
                for a, z in (("if (!s || get_ui_theme_name(s) !== theme_id) {", "if (!s || get_ui_theme_name(s) !== theme_id || s.indexOf('o360c') < 0) {"),
                             ('colors: get_current_theme_colors(),', 'colors: get_current_theme_colors(), o360c: 2,'), ('Object.assign({id:id, colors', 'Object.assign({id:id, o360c: 2, colors')):
                    must(t.count(a) == 1, 'Themes.js: '+a); t = t.replace(a, z)
            if t != old: wr(q, t.encode('utf-8'))
    must(n > 100 and w >= 5, f'colours {n}, white themes {w}')


def cut_internet_and_scripts():
    """The programs never go online, and no page can start other programs.
    1. The browser engine sends all web traffic to a dead address (the start option --log-severity=disable becomes --proxy-server=[::1]:9).
    2. The picture downloader (kernel_network.dll) answers "failed"; its second way, starting PowerShell, is gone.
    3. The AI functions callToolFunction (runs PowerShell/cmd scripts) and _createProcess (starts any program) no longer answer.
    4. Update, cloud, template and add-on addresses inside the programs lead nowhere. 5. Add-ons and video parts that need the internet are left out."""
    f = os.path.join(APP, 'ascdocumentscore.dll'); b = bytearray(strip_signature(rd(f)))
    o = struct.unpack_from('<I', b, 0x3c)[0]; z = o+24+struct.unpack_from('<H', b, o+20)[0]
    (tv, ta, tr, tp), (rv, ra, rr, rp) = (struct.unpack_from('<4I', b, z+40*i+8) for i in (0, 1))
    new = b'--proxy-server\0[::1]:9\0'; must(rr-rv >= len(new) and not any(b[rp+rv:rp+rr]), 'room for the offline option')
    b[rp+rv:rp+rv+len(new)] = new; struct.pack_into('<I', b, z+48, rv+len(new)); cave = ra+rv
    def uses(txt, ops=(b'\x48\x8d\x0d', b'\x48\x8d\x15')):
        i = b.find(b'\0'+txt+b'\0'); must(i > 0, 'text '+txt.decode()); t = i+1-rp+ra; r = []
        for op in ops:
            p = b.find(op, tp)
            while 0 <= p < tp+tr:
                if p+7-tp+ta+struct.unpack_from('<i', b, p+3)[0] == t: r.append(p)
                p = b.find(op, p+1)
        return sorted(r)
    def aim(p, d): struct.pack_into('<i', b, p+3, cave+d-(p+7-tp+ta))
    name = uses(b'--log-severity')[0]; val = [x for x in uses(b'disable') if name-80 < x < name]; must(len(val) == 1, 'offline option'); aim(name, 0); aim(val[0], 15)
    for t in (b'callToolFunction', b'_createProcess'):          # the page asks by name; the comparison now looks for a name that does not exist
        q = [p for p in uses(t, (b'\x48\x8d\x15',)) if b[p+7:p+10] in (b'\x48\x8b\xcb', b'\x48\x8b\xce', b'\x48\x8b\xcf', b'\x49\x8b\xcc', b'\x49\x8b\xcd', b'\x49\x8b\xce', b'\x49\x8b\xcf', b'\x48\x8d\x4d', b'\x48\x8d\x8d', b'\x48\x8b\x4d')]
        must(len(q) == 1, f'{t} is compared {len(q)}x'); aim(q[0], 0)
    p = 0xfa954-ta+tp; must(b[p:p+2] == b'\xff\x15', 'script start'); b[p:p+6] = b'\x33\xc0\x90\x90\x90\x90'   # CreateProcess of the script tool: "failed"
    wr(f, bytes(b))
    f = os.path.join(APP, 'converter/kernel_network.dll'); b = bytearray(strip_signature(rd(f))); must(b[55134:55136] == b'\xff\x25', 'downloader'); b[55134:55140] = b'\xb8\x05\x40\x00\x80\xc3'
    a = 'powershell.exe '.encode('utf-16le'); must(b.count(a) == 1, 'PowerShell downloader'); i = b.find(a); b[i:i+28] = 'no-internet.no'.encode('utf-16le'); wr(f, bytes(b))
    for f in ('editors.exe', 'ascdocumentscore.dll'):
        b = bytearray(rd(os.path.join(APP, f))); n = 0
        for old, new in (('onlyoffice.com', 'office.invalid'), ('onlyoffice.github.io', 'office-addon.invalid'), ('onlyoffice-plugins.github.io', 'office-addon-shop12.invalid0'[:28]), ('github.com/ONLYOFFICE/onlyoffice', 'office.invalid/ONLYOFFICE/online'), ('github.com/ONLYOFFICE-PLUGINS', 'office.invalid/ONLYOFFICE-PLU')):
            for e in ('latin-1', 'utf-16le'):
                x, y = old.encode(e), new.encode(e); must(len(x) == len(y), 'address length '+old); i = b.find(x)
                while i >= 0:
                    if b[max(0, i-60 if e == 'latin-1' else i-120):i].replace(b'\0', b'').rfind(b'://') >= 0 and b'schemas.' not in b[max(0, i-20):i].replace(b'\0', b''): b[i:i+len(x)] = y; n += 1
                    i = b.find(x, i+len(x))
        must(n >= 5, f'{f}: {n} addresses'); wr(os.path.join(APP, f), bytes(b))
    for g in ('38E022EA-AD92-45FC-B22B-49DF39746DB4', '440EBF13-9B19-4BD8-8621-05200E58140B', '7327FC95-16DA-41D9-9AF2-0E7F449F6800', 'AA2EA9B6-9EC2-415F-9762-634EE8D9A95E', 'BE5CBF95-C0AD-4842-B157-AC40FEDD9840'):
        shutil.rmtree(os.path.join(APP, 'editors/sdkjs-plugins', '{'+g+'}'))      # YouTube, OCR (loads its languages online), Translator, Plugin Manager, online Thesaurus
    for x in ('access_mms', 'ftp', 'https', 'http', 'rist', 'rtp', 'satip', 'udp'): os.remove(os.path.join(APP, 'plugins/access', f'lib{x}_plugin.dll'))
    for x in ('control/libnetsync', 'misc/libaudioscrobbler', 'services_discovery/libsap'): os.remove(os.path.join(APP, 'plugins', x+'_plugin.dll'))

def add_updater():
    """The update program (updater/update.c). setup.ps1 copies it to a folder of its own; nothing in the office programs uses the internet."""
    sys.path.insert(0, os.path.join(ROOT, 'updater')); import build as updater
    updater.build(os.path.join(ROOT, 'updater/build/OFFICE360Update.exe')); d = os.path.join(APP, 'updater'); os.makedirs(d, exist_ok=True); shutil.copy(os.path.join(ROOT, 'updater/build/OFFICE360Update.exe'), d)

def main():
    r = subprocess.run(['robocopy', SRC, APP, '/MIR', '/MT:16', '/R:1', '/W:1', '/NFL', '/NDL', '/NJH', '/NJS', '/NP'], capture_output=True)
    must(r.returncode < 8, 'copy failed (is OFFICE 360 still open?)')
    ico = os.path.join(OUT, 'office360.ico'); make_ico(ico); icon(256).save(os.path.join(OUT, 'office360.png'))
    for exe in ('editors.exe', 'DesktopEditors.exe'):
        p = os.path.join(APP, exe); b, n = patch_strings(strip_signature(rd(p))); must(n, 'name not found in '+exe)
        logos = 0
        if exe == 'editors.exe': b, logos = patch_logo(b); must(logos == 10, f'logo matches: {logos}')
        wr(p, b); print(exe, 'names', n, 'logos', logos, 'icons', replace_icon(p, os.path.join(SRC, 'app.ico'), ico))
    wr(os.path.join(APP, 'app.ico'), rd(ico))

    p = os.path.join(APP, 'index.html'); s = rd(p).decode('utf-8')
    def sub(a, b, count=1):
        nonlocal s; must(s.count(a) == count, f'start page: {s.count(a)}x {a[:60]!r}'); s = s.replace(a, b)
    sub('<title>ONLYOFFICE Documents</title>', '<title>OFFICE 360</title>')
    sub('O(r,()=>Fe().appname)', 'O(r,()=>"OFFICE 360")')
    sub('<div class=about-copyright><div class=about-footer-row>', '<div class=about-copyright><div class=about-footer-row></div>'
        '<div class=about-field style="line-height:1.45"><b>Kesh Business Hub LLC</b><br>OFFICE 360 is free for home and business use. It works without internet, and your files stay on your computer.<br>'
        f'<a class=about-link target=_blank href="{UPDATE}" style="display:inline-block;margin:8px 0;padding:4px 14px;border:1px solid;border-radius:4px;text-decoration:none">Update now</a><br><a class=about-link target=_blank rel=noreferrer href="{HELP}">Help desk: office.keshbusinesshub.com</a></div><div class=about-field style="margin-top:10px;line-height:1.45">{NOTICE}')
    sub('when(){return Fe().link}', 'when(){return ""}'); sub('https://templates-embed.onlyoffice.com/', 'https://office.invalid/')
    s = s.replace('Welcome to ONLYOFFICE Desktop Editors!', 'Welcome to OFFICE 360!').replace('Welcome to ONLYOFFICE!', 'Welcome to OFFICE 360!')
    m = re.search(r'<symbol id="idx-logo".*?</symbol>', s, re.S); must(m, 'about logo')
    s = s.replace(m.group(), '<symbol id="idx-logo" width="52" height="45" viewBox="-1 0 22 20" fill="none">'+MARK+'</symbol>')
    # offline suite: no online updater (it would overwrite this build)
    sub('Xg(n==="on")', 'Xg(!1)'); os.remove(os.path.join(APP, 'updatesvc.exe'))
    # offline suite: hide online-only entries (cloud storage, AI services)
    sub('</head>', '<style>.menu-item:has(>a[href$="/aichat"]),.menu-item:has(>a[href$="/aitools"]),.menu-item:has(>a[href$="/clouds"]),'
        '.menu-item:has(>a[href$="/templates"]),.tool-menu .menu-item.separator{display:none!important}</style></head>')
    wr(p, s)
    hd = os.path.join(APP, 'editors/web-apps/apps/common/main/resources/img/header')
    wr(os.path.join(hd, 'header-logo_s.svg'), svg(wordmark('#fff'))); wr(os.path.join(hd, 'dark-logo_s.svg'), svg(wordmark('#444')))
    wr(os.path.join(APP, 'NOTICE.txt'), NOTICE+'\nSource: https://github.com/ONLYOFFICE/DesktopEditors (v10.0.0); changes: brand/build.py, brand/pdf_edit_text.js, brand/macro_warning.js, brand/word_menu.js, brand/synonyms (English synonyms: WordNet 2.1, Princeton University, by way of LibreOffice; licence: editors/web-apps/apps/documenteditor/main/synonyms/WordNet_license.txt), brand/ribbon.js, brand/sinhala.js, brand/kesh.js, brand/formulas.js, brand/formulas_help.txt, brand/kesh_bridge.js, plugins/kesh-suite, website/public/help.json. All our changes can be downloaded from '+HELP+'files/OFFICE-360-source.zip\n')
    fix_pdf_edit_text()
    fix_pdf_lines()
    fix_pdf_font_names()
    fix_pdf_dashes_and_symbols()
    fix_pdf_box_width(); fix_pdf_text_height(); fix_pdf_small_text(); fix_pdf_bold_font(); fix_pdf_joined_letters(); fix_pdf_letters(); fix_pdf_page_corner(); fix_pdf_redact_box(); fix_save_passwords(); fix_xltm_type(); fix_export_type(); fix_locked_pdf_source(); fix_pdf_open_password(); fix_pdf_owner_check(); add_macro_warning(); add_word_menu(); add_app_icons(); add_kesh_suite()
    add_colors()
    add_help_and_about(); add_ribbon(); add_kesh_article(); add_formulas(); fix_start_order(); fix_first_complex_letter(); fix_emoji(); renew_snapshots()
    shutil.rmtree(os.path.join(APP, 'editors/sdkjs-plugins/{9DC93CDB-B576-4F0C-B55E-FCC9C48DD007}'))      # AI Tools: needs an online AI account
    cut_internet_and_scripts(); add_updater()
    lic = os.path.join(OUT, 'LICENSE.txt'); must(os.path.exists(lic), 'LICENSE.txt missing'); wr(os.path.join(APP, 'LICENSE.txt'), rd(lic))
    print('BUILD OK ->', APP)
if '--kesh' in sys.argv: add_kesh_suite(); print('KESH SUITE OK')      # only the plugin, into an app/ that is already built
else: main()
