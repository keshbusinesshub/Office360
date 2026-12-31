"""Builds dist/OFFICE-360-Typing-Setup.exe. Needs: Python with Pillow, downloads/w64devkit (x86) and downloads/typing-words."""
import os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); BIN = os.path.join(ROOT, 'downloads', 'w64devkit', 'w64devkit', 'bin')
def icon():
    im = Image.new('RGBA', (256, 256), (0, 0, 0, 0)); d = ImageDraw.Draw(im); f = lambda s: ImageFont.truetype(r'C:\Windows\Fonts\Nirmala.ttc', s)
    d.rounded_rectangle((8, 8, 247, 247), 48, (37, 99, 235)); d.polygon([(247, 100), (247, 247), (100, 247)], (217, 79, 48)); d.rounded_rectangle((8, 8, 247, 247), 48, outline=None)
    d.text((88, 92), 'අ', (255, 255, 255), f(130), anchor='mm'); d.text((186, 184), 'த', (255, 255, 255), f(92), anchor='mm')
    mask = Image.new('L', im.size, 0); ImageDraw.Draw(mask).rounded_rectangle((8, 8, 247, 247), 48, 255); im.putalpha(mask)
    im.save(os.path.join(HERE, 'typing.ico'), sizes=[(s, s) for s in (16, 20, 24, 32, 48, 64, 128, 256)])
if __name__ == '__main__':
    env = dict(os.environ, PATH=BIN + os.pathsep + os.environ['PATH']); os.makedirs(os.path.join(HERE, 'build'), exist_ok=True); os.makedirs(os.path.join(ROOT, 'dist'), exist_ok=True)
    subprocess.check_call([sys.executable, 'make_words.py'], cwd=HERE); subprocess.check_call([sys.executable, 'make_ja.py'], cwd=HERE); icon()
    run = lambda *a: subprocess.check_call([os.path.join(BIN, a[0] + '.exe'), *a[1:]], cwd=HERE, env=env)
    run('windres', '-O', 'coff', 'typing.rc', 'build/typing.res')
    out = os.environ.get('O360_TYPING_OUT') or os.path.join(ROOT, 'dist', 'OFFICE-360-Typing-Setup.exe')
    run('gcc', '-O2', '-s', '-static', '-mwindows', '-w', '-DUNICODE', '-D_UNICODE', '-o', out, 'typing.c', 'build/typing.res', '-lgdi32', '-lole32', '-loleaut32', '-loleacc', '-luuid', '-lshlwapi', '-lshell32', '-ladvapi32', '-lcomctl32')
    print(out, os.path.getsize(out), 'bytes')
