"""The four OFFICE 360 app icons (document, sheet, slides, pdf): our own drawings, layered colours with a letter badge. No other company's logo is used."""
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

N = 1024                                                       # drawing size; a 256-unit grid, scaled by 4
rgb = lambda c: tuple(bytes.fromhex(c[1:]))
def fade(a, b, slope=1.0):
    """Colour a (top left) to colour b (bottom right)."""
    g = Image.linear_gradient('L').resize((N, N)); h = g.transpose(Image.Transpose.ROTATE_90)
    m = Image.blend(g, h, .5 * slope)
    return Image.composite(Image.new('RGB', (N, N), rgb(b)), Image.new('RGB', (N, N), rgb(a)), m)
def shape(draw):
    m = Image.new('L', (N, N)); draw(ImageDraw.Draw(m)); return m
def box(x, y, X, Y, r=0, corners=None):
    return shape(lambda d: d.rounded_rectangle([v * 4 for v in (x, y, X, Y)], r * 4, fill=255, corners=corners))
def put(im, mask, a, b, inside=None, slope=1.0):
    if inside is not None: mask = ImageChops.multiply(mask, inside)
    im.paste(fade(a, b, slope), (0, 0), mask)
def shadow(im, mask, inside, power=70, blur=20, dy=12):
    m = ImageChops.offset(mask, 0, dy).filter(ImageFilter.GaussianBlur(blur)).point(lambda v: v * power // 255)
    im.paste((10, 15, 40), (0, 0), ImageChops.multiply(m, inside))
def badge(im, letter, a, b, small):
    x, y, X, Y = (8, 100, 148, 240) if small else (14, 122, 128, 236)
    m = box(x, y, X, Y, 26); shadow(im, m, im.getchannel('A')); put(im, m, a, b); im.putalpha(ImageChops.lighter(im.getchannel('A'), m))
    f = ImageFont.truetype('segoeuib.ttf', int((Y - y) * 4 * .74)); d = ImageDraw.Draw(im)
    center(d, letter, f, (x + X) * 2, (y + Y) * 2)
def center(d, t, f, x, y):
    l, u, r, b = d.textbbox((0, 0), t, font=f); d.text((x - (l + r) / 2, y - (u + b) / 2), t, font=f, fill='white')

def document(small):
    im = Image.new('RGBA', (N, N)); page = box(52, 16, 232, 240, 30)
    fold = shape(lambda d: d.polygon([(172 * 4, 0), (N, 0), (N, 76 * 4)], fill=255)); body = ImageChops.subtract(page, fold); im.putalpha(body)
    put(im, body, '#6FB7FF', '#1746C8')
    wave = shape(lambda d: d.ellipse([-60 * 4, 96 * 4, 330 * 4, 420 * 4], fill=255)); shadow(im, wave, body); put(im, wave, '#3E8BFF', '#1230A8', body)
    wave = shape(lambda d: d.ellipse([60 * 4, 168 * 4, 420 * 4, 460 * 4], fill=255)); shadow(im, wave, body); put(im, wave, '#2A62F0', '#0C1F7C', body)
    ear = ImageChops.multiply(shape(lambda d: d.polygon([(172 * 4, 16 * 4), (232 * 4, 76 * 4), (172 * 4, 76 * 4)], fill=255)), page); shadow(im, ear, body, 90, 14); put(im, ear, '#D9ECFF', '#8CC2FF')
    im.putalpha(ImageChops.lighter(body, ear))
    if not small:
        for y, X in ((58, 150), (84, 196)): im.paste((255, 255, 255), (0, 0), box(82, y, X, y + 11, 5).point(lambda v: v * 225 // 255))
    badge(im, 'D', '#2C63E8', '#0B1D78', small); return im

def sheet(small):
    im = Image.new('RGBA', (N, N)); body = box(36, 24, 240, 228, 34); im.putalpha(body); put(im, body, '#57D68A', '#0B6B45')
    cells = [((36, 24, 104, 92), '#B6F09A', '#7FDc7c'), ((104, 24, 172, 92), '#8BE58A', '#4CC774'), ((172, 24, 240, 92), '#5FD483', '#2FB068'),
             ((36, 92, 104, 160), '#6FDB86', '#38B86C'), ((104, 92, 172, 160), '#3FBF72', '#1F9A5C'), ((172, 92, 240, 160), '#27A565', '#13804F'),
             ((36, 160, 104, 228), '#2FA968', '#17784B'), ((104, 160, 172, 228), '#1C8C57', '#0F6B45'), ((172, 160, 240, 228), '#11744A', '#084D34')]
    for c, a, b in cells: put(im, box(*c), a, b, body, 1)
    im.paste((255, 255, 255), (0, 0), ImageChops.multiply(shape(lambda d: [d.rectangle([v * 4 for v in q], fill=120) for q in ((102, 24, 106, 228), (170, 24, 174, 228), (36, 90, 240, 94), (36, 158, 240, 162))]), body))
    im.putalpha(body); badge(im, 'S', '#1E9A5C', '#064430', small); return im

def slides(small):
    im = Image.new('RGBA', (N, N)); body = box(24, 34, 244, 206, 34); im.putalpha(body); put(im, body, '#FFB65C', '#E2431E')
    ring = (118, 52, 226, 160); q = [v * 4 for v in ring]
    d = shape(lambda d: d.ellipse(q, fill=255)); shadow(im, d, body); put(im, d, '#FFE3B3', '#FFC27A')
    put(im, shape(lambda d: d.pieslice(q, -90, 60, fill=255)), '#E8402A', '#A8121F'); put(im, shape(lambda d: d.pieslice(q, 60, 170, fill=255)), '#FF7A3C', '#E2431E')
    floor = box(24, 176, 244, 206, 34, (False, False, True, True)); put(im, floor, '#D8321F', '#9C1220', body)
    if not small:
        for y, X in ((62, 100), (86, 84)): im.paste((255, 255, 255), (0, 0), box(48, y, X, y + 11, 5).point(lambda v: v * 230 // 255))
    im.putalpha(body); badge(im, 'P', '#E4472B', '#8C0F1C', small); return im

def pdf(small):
    im = Image.new('RGBA', (N, N)); body = box(16, 16, 240, 240, 50); im.putalpha(body); put(im, body, '#E5281C', '#8E0610')
    x, y, X, Y, c = (56, 34, 200, 222, 54) if small else (62, 38, 194, 218, 46)
    page = ImageChops.subtract(box(x, y, X, Y, 16), shape(lambda d: d.polygon([((X - c) * 4, y * 4 - 4), (X * 4 + 4, y * 4 - 4), (X * 4 + 4, (y + c) * 4)], fill=255))); shadow(im, page, body, 90)
    im.paste((255, 255, 255), (0, 0), page)
    ear = shape(lambda d: d.polygon([((X - c) * 4, y * 4), ((X - c) * 4, (y + c) * 4), (X * 4, (y + c) * 4)], fill=255)); put(im, ear, '#FFC9C2', '#F28B82')
    if small:                                                  # too small for letters: red lines
        for v in (126, 170): im.paste(rgb('#C4161A'), (0, 0), box(80, v, 176, v + 22, 4))
    else:
        f = ImageFont.truetype('segoeuib.ttf', 58 * 4); d = ImageDraw.Draw(im); l, u, r, b = d.textbbox((0, 0), 'PDF', font=f)
        d.text(((x + X) * 2 - (l + r) / 2, (y + c + Y) * 2 - (u + b) / 2), 'PDF', font=f, fill='#B80F16')
    im.putalpha(body); return im

ICONS = {'document': document, 'sheet': sheet, 'slides': slides, 'pdf': pdf}
_made = {}
def app_icon(kind, size):
    k = kind, size <= 24
    if k not in _made: _made[k] = ICONS[kind](k[1])
    return _made[k].resize((size, size), Image.LANCZOS)
