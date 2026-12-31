"""Makes brand/synonyms/ (one small file for each first letter) from the English synonym list of LibreOffice:
https://github.com/LibreOffice/dictionaries/blob/master/en/th_en_US_v2.dat (WordNet, Princeton University; licence in brand/synonyms/WordNet_license.txt).
Needs downloads/synonyms/th_en_US_v2.dat; run it only when the list changes. The build copies brand/synonyms/ into the document editor, brand/word_menu.js reads it.
An entry: "word": "n:book+1,volume+1;v:reserve+7,-cancel+7"  n v a r = noun verb adjective adverb; a leading - is an opposite;
A number and | at the start: the endings of the word itself. +number says which endings are right for the word (1 = -s, 2 = -ed, 4 = -ing, from the spelling dictionary), so irregular forms are never made up."""
import os, re, json, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SRC = os.path.join(ROOT, 'downloads', 'synonyms'); OUT = os.path.join(ROOT, 'brand', 'synonyms')
ends, rude = {}, set()
for l in open(os.path.join(ROOT, 'engine/dictionaries/en_US/en_US.dic'), encoding='utf-8', errors='replace'):
    w, _, f = l.strip().partition('/'); f = f.split()[0] if f.split() else ''
    if '!' in f: rude.add(w.lower())
    if w in ('do', 'go', 'have', 'be'): f = f.replace('S', '')      # does, goes, has
    ends[w] = ends.get(w, 0) | ('S' in f) | ('D' in f)*2 | ('G' in f)*4
RUDE = re.compile(r'\b(nigg\w*|fag\w*|spic|kike|chink|coon|darky|darkie|wop|dago|gook|cunt|fuck\w*|shit\w*|bitch\w*|whore|slut|bastard|asshole|retard|cripple|jap|paki|tart|prick|screw|bang|hump|jazz|roll in the hay)\b', re.I)
def clean(w): return not w.startswith('of ') and len(w) < 32 and w.lower() not in rude and not RUDE.search(w) and '|' not in w and not re.search(r'[,;:"\\+]', w)
sense = {}      # how many meanings a word has: common words have many, so rare ones are put after them
book = {}; L = open(os.path.join(SRC, 'th_en_US_v2.dat'), encoding='utf-8').read().split('\n'); i = 1
for l in L[1:]:
    m = re.fullmatch(r'([^(].*)\|(\d+)', l)
    if m: sense[m[1]] = int(m[2])
while i < len(L) and '|' in L[i]:
    word, n = L[i].rsplit('|', 1); n = int(n); senses = []
    for s in L[i+1:i+1+n]:
        kind, *items = s.split('|'); kind = {'(noun)': 'n', '(verb)': 'v', '(adj)': 'a', '(adv)': 'r'}.get(kind)
        got = {'': [], 'similar': [], 'related': [], 'antonym': []}
        for it in items:
            m = re.fullmatch(r'(.*?)(?: \((generic|similar|related|antonym)(?: term)?\))?', it); t, k = m[1].strip(), m[2] or ''
            t = re.sub(r'\((a|p|ip)\)$', '', t).strip()
            if k != 'generic' and t.lower() != word.lower() and clean(t): got[k].append(t)
        rank = got[''] + (got['related'] + got['similar'] if kind == 'a' else [])      # "related" words of nouns and verbs are of another kind (decide - decision)
        rank = sorted(dict.fromkeys(rank), key=lambda w: sense.get(w, 0) < 2)[:8]; anti = [a for a in dict.fromkeys(got['antonym'])][:1]
        if kind and (rank or anti): senses.append((kind, rank, anti))
    i += 1+n
    if senses and re.match(r"^[a-z][a-z' -]*$", word, re.I) and len(word) > 1:
        tag = lambda t, k: t + ('+%d' % ends[t] if ends.get(t) else '+1' if k == 'n' and re.fullmatch(r'\S+ \S+', t) and ends.get(t.split()[1], 0) & 1 else '')
        some = [s for k in dict.fromkeys(s[0] for s in senses) for s in [x for x in senses if x[0] == k][:6]]      # up to 6 meanings as noun, verb ...
        v = ';'.join(k+':'+','.join([tag(t, k) for t in r]+['-'+tag(t, k) for t in a]) for k, r, a in some)
        key = word.lower()
        if key not in book and ends.get(word): v = '%d|' % ends[word] + v
        book[key] = book[key]+';'+v if key in book else v
shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT); total = 0
for c in 'abcdefghijklmnopqrstuvwxyz':
    d = json.dumps({k: v for k, v in book.items() if k[0] == c}, ensure_ascii=False, separators=(',', ':')); p = f'kSynonyms("{c}",{d});\n'.encode('utf-8'); total += len(p)
    open(os.path.join(OUT, c+'.js'), 'wb').write(p)
shutil.copy(os.path.join(SRC, 'WordNet_license.txt'), OUT)
print(len(book), 'words,', round(total/1e6, 1), 'MB')
