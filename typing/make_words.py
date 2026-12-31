"""OFFICE 360 Typing: makes the word files typing/data/*.bin and data/langs.h from the word lists in downloads/typing-words
and the tables in languages.py.
Word lists: FrequencyWords by Hermit Dave (from OpenSubtitles), CC BY-SA 4.0, https://github.com/hermitdave/FrequencyWords
A word is stored as bytes: letter & 0x7F, 0x80 = the 'a' that is heard but not written, 0x81 = joiner (U+200D).
Record: letters shared with the word before, number of new letters, frequency (8*log2), new letters."""
import math, os, re, unicodedata
import languages as L
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(HERE, '..', 'downloads', 'typing-words')
Z = '\u0dca\u200d'
SI = re.compile('(?:[අ-ඎඑ-ඖ][ංඃ]?|[ක-ෆ](?:්(?:\u200d(?=[රය]))?|[ා-ෟෲෳ]?[ංඃ]?))+$')
TA = re.compile('(?:[அ-ஔ]|ஃ|[க-ஹ][ா-்]?)+$')

# The list was cut at every joined letter (ප්‍ර, ද්‍ය): these beginnings and the rest of the word are put together again.
JOIN = '''ප්:රශ්න රශ්ණ රධාන රතික්ෂේප රතිචාර රතිකාර රතිඵල රමාණ රමාද රදේශ රසිද්ධ රවෘත්ති රවේශ රයෝජන රවේසම රථම රබල රකාශ රතිපත්ති රදර්ශන රජා රීති රේම රිය රාණ රශංසා රභූ රමිති රවාහන රසූත රඥා රායෝගික රාර්ථනා රාදේශීය
ක්:රියාත්මක රියා රිස්තු රිකට් රීඩ රමය රමයක් රමයේ රමවත් රෝධ රූර රෙඩිට්
ග්:රහ රාම රන්ථ රීක රෑන්ඩ්
ශ්:රී රේෂ්ඨ රද්ධා රමය රාවක
ව්:යාපාර යාපෘති යායාම යවස්ථා යාකරණ යාජ
ද්:රව්ය රෝහි රව
ත්:රිකෝණ රස්ත
බ්:රිතාන් රවුන්'''
EXTRA = '''ප්‍රශ්නය 900 ප්‍රශ්න 900 ප්‍රශ්නයක් 1500 ව්‍යාපාරය 300 ව්‍යාපාර 400 ව්‍යාපාරික 200 අවශ්‍ය 1500 අවශ්‍යයි 1500 අවශ්‍යතා 200 අවශ්‍යතාව 100 අනිවාර්ය 100 අනිවාර්යයෙන් 300
ශ්‍රී 900 ලංකා 900 ලංකාව 700 ලංකාවේ 700 සිංහල 700 දෙමළ 400 ඉංග්‍රීසි 500 කොළඹ 500 මහනුවර 200 ගාල්ල 150 යාපනය 200 ආයුබෝවන් 500 ස්තුතියි 700 ස්තූතියි 700 බොහොම 700
විද්‍යාලය 300 විද්‍යාව 300 විද්‍යා 300 විද්‍යාත්මක 100 විශ්වවිද්‍යාලය 300 අධ්‍යාපන 300 අධ්‍යාපනය 300 අධ්‍යක්ෂ 200 අධ්‍යයනය 100 මාධ්‍ය 200 මාධ්‍යවේදී 50 වෛද්‍ය 300 වෛද්‍යවරයා 200 වෛද්‍යවරු 60 සත්‍ය 400 සත්‍යය 200 නිත්‍ය 60
කාර්ය 200 කාර්යය 150 කාර්යාලය 500 කාර්යාල 200 කාර්යාලයේ 200 සෞඛ්‍ය 300 මධ්‍යම 200 මධ්‍ය 100 සාමාන්‍ය 400 සාමාන්‍යයෙන් 300 මනුෂ්‍ය 150 මනුෂ්‍යයා 100 මනුෂ්‍යයෙක් 150 භාෂාව 200 රාජ්‍ය 300 ජාත්‍යන්තර 200 සංඛ්‍යා 100 සංඛ්‍යාව 100 න්‍යාය 60 නවකතාව 40
චිත්‍ර 150 චිත්‍රපටය 200 චිත්‍රපටි 150 මිත්‍ර 150 මිත්‍රයා 200 මිත්‍රයෙක් 100 මාත්‍ර 40 පුත්‍රයා 60 රාත්‍රී 250 රාත්‍රිය 200 රාත්‍රියේ 150 සූත්‍රය 60 ක්ෂේත්‍රය 150 යන්ත්‍ර 80 යන්ත්‍රය 150 ශාස්ත්‍ර 60 නක්ෂත්‍ර 40 සමුද්‍ර 40 චන්ද්‍ර 60 චන්ද්‍රිකා 40 කේන්ද්‍රය 60 රුද්‍ර 20 ඉන්ද්‍රිය 30 ජනාධිපති 200 අග්‍රාමාත්‍ය 150 අමාත්‍ය 200 අමාත්‍යාංශය 200 කාව්‍ය 40 දිව්‍ය 60 ද්‍රව්‍ය 200 මූල්‍ය 200 මූල්‍යය 40 මුද්‍රණය 80 මුද්‍රණ 80 සම්ප්‍රදාය 50 ආශ්‍රිත 40 පරිශ්‍රමය 20 විශ්‍රාම 60 ව්‍යවස්ථාව 60 අභ්‍යාස 80 අභ්‍යාසය 60 අභ්‍යන්තර 60 ඓතිහාසික 60 භාවිතය 80 භාවිතා 200 පිරිසිදු 100 අප්‍රේල් 100 පෙබරවාරි 80 ජනවාරි 100 මාර්තු 100 මැයි 100 ජූනි 100 ජූලි 100 අගෝස්තු 100 සැප්තැම්බර් 100 ඔක්තෝබර් 100 නොවැම්බර් 100 දෙසැම්බර් 100
සඳුදා 100 අඟහරුවාදා 100 බදාදා 100 බ්‍රහස්පතින්දා 100 සිකුරාදා 100 සෙනසුරාදා 100 ඉරිදා 150 පරිගණකය 150 පරිගණක 150 ලිපිනය 150 දුරකථන 150 අංකය 200 ගිණුම 150 ගිණුම් 150 මුදල් 400 විස්තර 200 පාරිභෝගික 150 ගනුදෙනුකරු 60 කළමනාකරු 100 කළමනාකරණය 80 සේවාව 150 සේවා 200 අයදුම්පත 60 ලියාපදිංචි 80
පුළුවන් 12000 ඊයේ 3000 ආවා 4000 සම්පූර්ණ 700 සම්පූර්ණයෙන් 700 කෑම 3500 වැඩ 6000 කවුද 6000 හැබැයි 3000 ආදරෙයි 1500 ආදරේ 1500 ඉස්තූති 300 ඉස්තුති 300 නැහැ 20000
නිමල් 60 කමල් 60 සුනිල් 60 කුමාර 100 කුමාරි 60 පෙරේරා 100 සිල්වා 100 ප්‍රනාන්දු 80 බණ්ඩාර 80 බණ්ඩාරනායක 40 රාජපක්ෂ 60 වික්‍රමසිංහ 60 දිසානායක 60 ජයවර්ධන 60 ගුණවර්ධන 40 සමන් 50 චමින්ද 40 නුවන් 40 කසුන් 40 දිල්ෂාන් 40 සඳුන් 30 තරිඳු 40 සචිත් 30 අනුරාධපුරය 60 කුරුණෑගල 60 රත්නපුරය 40 නුවරඑළිය 60 මාතර 60 හම්බන්තොට 40 බදුල්ල 40 ත්‍රිකුණාමලය 50 මඩකලපුව 40 කළුතර 40 ගම්පහ 50 මීගමුව 40'''
EXTRA_TA = '''வணக்கம் 700 நன்றி 700 தமிழ் 600 இலங்கை 400 கொழும்பு 300 யாழ்ப்பாணம் 200 ஆங்கிலம் 100 சிங்களம் 80 பள்ளிக்கூடம் 60 பாடசாலை 60 பல்கலைக்கழகம் 80 அலுவலகம் 100 நிறுவனம் 100 வாடிக்கையாளர் 60 கணினி 100 தொலைபேசி 100 முகவரி 100 இலக்கம் 60 திங்கட்கிழமை 50 செவ்வாய்க்கிழமை 50 புதன்கிழமை 50 வியாழக்கிழமை 50 வெள்ளிக்கிழமை 50 சனிக்கிழமை 50 ஞாயிற்றுக்கிழமை 50 எப்படி 400 இருக்கிறீர்கள் 200 இருக்கிறேன் 200 வாழ்த்துக்கள் 200 வாழ்த்துகள் 100 தமிழ்நாடு 80 தமிழர் 60 மொழி 80 எழுத்து 60 கடிதம் 60 விலை 80 பணம் 200 கணக்கு 80 சேவை 80 மாணவர்கள் 60 மாணவர் 60 ஆசிரியர் 80
அக்கா 200 அண்ணன் 100 சிவகுமார் 20 குமார் 60 ராஜா 60 கண்ணன் 40 லட்சுமி 40 முருகன் 40 சிவா 40 பிரியா 40 சுரேஷ் 40 ரமேஷ் 40 தண்ணீர் 400 சாப்பாடு 300 சாப்பிட்டீர்களா 60 மட்டக்களப்பு 60 திருகோணமலை 60 கண்டி 60 வவுனியா 40 சென்னை 80 மதுரை 60 போகிறேன் 80 வருகிறேன் 80 செய்கிறேன் 60 படிக்கிறேன் 40'''

def read(*names):
    out = {}
    for n in names:
        for line in open(os.path.join(SRC, n), encoding='utf-8'):
            w, _, f = line.rstrip('\n').rpartition(' ')
            if w: w = unicodedata.normalize('NFC', w); out[w] = out.get(w, 0) + int(f)
    return out

def extra(words, text):
    p = text.split()
    for w, f in zip(p[::2], p[1::2]): w = unicodedata.normalize('NFC', w); words[w] = max(words.get(w, 0), int(f))

def sinhala():
    raw = {w: f for w, f in read('si_full.txt', 'si_ignored.txt').items() if SI.match(w)}
    joined = {}
    for line in JOIN.split('\n'):
        left, stems = line.split(':')
        for w in list(raw):
            for s in stems.split():
                if w.startswith(s) and (len(w) > len(s) + 1 or raw[w] > 30):
                    joined[left + '\u200d' + w] = raw[w]
                    if s not in ('රිය', 'රජා', 'රව', 'රාම', 'රාණ', 'රහ', 'රමය'): raw[w] = 0
                    break
    for w in 'ප් ක් ග් ව් ද් ත් ශ් බ් අවශ් ය යි විද් සත් වෛද් ්'.split(): raw[w] = 0       # the cut-off left halves
    words = {w: f for w, f in raw.items() if f >= 4 and not re.match('[යර]්', w)}
    words.update({w: f for w, f in joined.items() if f >= 3 and SI.match(w)})
    extra(words, EXTRA)
    return words

def tamil():
    words = {w: f * 4 for w, f in read('ta_full.txt').items() if TA.match(w)}
    extra(words, EXTRA_TA)
    return words

def tokens(w, base, cons, signs):
    out = bytearray()
    for i, c in enumerate(w):
        if c == '\u200d': out.append(0x81); continue
        out.append(ord(c) - base)
        if cons[0] <= c <= cons[1] and not (i + 1 < len(w) and signs(w[i + 1])): out.append(0x80)
    return bytes(out)

def write(name, words, base, cons, signs, toks=None):
    toks = toks or (lambda w: tokens(w, base, cons, signs)); rows = sorted((toks(w), f) for w, f in words.items() if len(w) < 32)
    rows = [r for r in rows if len(r[0]) < 40]
    out, old = bytearray(), b''
    for t, f in rows:
        n = 0
        while n < min(len(old), len(t)) and old[n] == t[n]: n += 1
        out += bytes((n, len(t) - n, min(255, int(8 * math.log2(f + 1))))) + t[n:]; old = t
    os.makedirs(os.path.join(HERE, 'data'), exist_ok=True)
    open(os.path.join(HERE, 'data', name), 'wb').write(out)
    print(name, len(rows), 'words', len(out), 'bytes')

def keep(code, names, letters, least, fix=lambda w: w):
    ok = re.compile('[' + ''.join(letters) + ']+$'); words = {}
    for w, f in read(*names).items():
        w = fix(w)
        if f >= least and ok.match(w): words[w] = words.get(w, 0) + f
    extra(words, L.EXTRA[code]); return words

def by_letter(letters, vowel, no):                                      # letter -> its place in the table, 0x80 = short vowel that is not written
    place = {c: i + 1 for i, c in enumerate(letters)}
    return lambda w: b''.join(bytes((place[c], 0x82 if i == len(w) - 1 else 0x80)) if vowel and c not in no else bytes((place[c],)) for i, c in enumerate(w))

def hindi(w):
    out = bytearray()
    for i, c in enumerate(w):
        out.append(ord(c) - 0x900); n = w[i + 1] if i + 1 < len(w) else ''
        if ('क' <= c <= 'ह' or c == '़') and not ('\u093c' <= n <= '\u094d' and n != 'ऽ'): out.append(0x80)
    return bytes(out)

def korean(w):
    out = bytearray()
    for c in w: n = ord(c) - 0xAC00; out += bytes((1 + n // 588, 20 + n % 588 // 28)) + (bytes((40 + n % 28,)) if n % 28 else b'')
    return bytes(out)

def twice(forms):                                                       # Arabic and Urdu: a doubled letter is written once (Muhammad)
    f = forms.split(); have = {x.split(':')[0] for x in f}; return ' '.join(f + ['%s:%d' % (x[0] * 2, int(x[2:]) + 1) for x in f if x[1] == ':' and x[0] not in '-aeiou' and x[0] * 2 not in have])

def header():
    o = ['/* made by make_words.py from languages.py: do not edit */']; q = lambda t: 'L"%s"' % t
    def emit(code, rows): o.append('static const Emit %s_EMIT[] = {%s,{0,0}};' % (code, ','.join('{%d,"%s"}' % r for r in rows)))
    emit('HI', [(0x80, L.HI_VOWEL)] + [(ord(c) - 0x900, f) for c, f in L.HI.items()])
    o.append('static const Vow HI_V[] = {%s,{0,0,0}};' % ','.join('{"%s",0x%X,0x%X}' % (t, ord(s[0]), ord(s[1]) if len(s) > 1 else 0) for t, s in L.HI_V))
    o.append('static const Con HI_C[] = {%s,{0,0}};' % ','.join('{"%s",%s}' % (t, q(s)) for t, s in L.HI_C))
    for code, letters, vowel, no, rules in (('UR', L.UR, L.UR_VOWEL, L.UR_NOVOWEL, L.UR_RULES), ('AR', L.AR, L.AR_VOWEL, L.AR_NOVOWEL, L.AR_RULES), ('RU', L.RU, None, '', L.RU_RULES)):
        emit(code, ([(0x80, vowel), (0x82, L.UR_END if code == 'UR' else L.AR_END)] if vowel else []) + [(i + 1, twice(f) if vowel else f) for i, f in enumerate(letters.values())])
        o.append('static const wchar_t %s_ALPHA[] = %s;' % (code, q(''.join(letters)))); o.append('static const Rule %s_RULE[] = {%s,{0,0,0,0}};' % (code, ','.join('{"%s",%s,%s,%s}' % (r[0], *map(q, r[1:])) for r in L.rules(rules))))
    emit('KO', [(i + 1, f) for i, f in enumerate(L.KO_L + L.KO_V + L.KO_T)])
    os.makedirs(os.path.join(HERE, 'data'), exist_ok=True); open(os.path.join(HERE, 'data', 'langs.h'), 'w', encoding='utf-8', newline='\n').write('\n'.join(o) + '\n')

if __name__ == '__main__':
    header()
    clean = lambda w: re.sub('[\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0670\u0640]', lambda m: 'ً' if m[0] == '\u064b' else '', w)
    arab = lambda w: re.sub('ًً+', 'ً', re.sub('ى(?=[^ً])', 'ي', clean(w)))              # subtitles often write ى for ي
    urdu = lambda w: clean(w).translate({0x643: 'ک', 0x64A: 'ی', 0x649: 'ی', 0x629: 'ہ', 0x647: 'ہ', 0x623: 'ا', 0x625: 'ا', 0x64B: None})
    write('hi.bin', keep('hi', ('hi_full.txt',), L.HI, 2), 0, 0, 0, hindi)
    write('ur.bin', keep('ur', ('ur_full.txt', 'ur_ignored.txt'), L.UR, 1, urdu), 0, 0, 0, by_letter(L.UR, 1, L.UR_NOVOWEL))
    write('ar.bin', keep('ar', ('ar_50k.txt',), L.AR, 1, arab), 0, 0, 0, by_letter(L.AR, 1, L.AR_NOVOWEL))
    write('ru.bin', keep('ru', ('ru_50k.txt',), L.RU, 1), 0, 0, 0, by_letter(L.RU, 0, ''))
    write('ko.bin', keep('ko', ('ko_50k.txt',), ['가-힣'], 1), 0, 0, 0, korean)
    write('si.bin', sinhala(), 0xD80, 'කෆ', lambda c: '\u0dca' <= c <= '\u0ddf' or c in 'ෲෳ')
    write('ta.bin', tamil(), 0xB80, 'கஹ', lambda c: '\u0bbe' <= c <= '\u0bcd')
