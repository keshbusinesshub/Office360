/* OFFICE 360 Typing: Japanese. English letters -> kana -> the most likely sentence in kanji and kana.
   1. ja_kana: romaji, Hepburn or Japanese school spelling (shi/si, tsu/tu, konnichiwa/konnnichiha).
   2. ja_look: every dictionary word that can stand at a place of the sentence. Loose spelling is accepted at a price:
      long vowels left out (tokyo), zu for づ, wa / o / e for the particles は / を / へ (these are in the dictionary: make_ja.py).
   3. ja_suggest: the cheapest way through the sentence = cost of the words + cost of each pair of neighbours; then the next best ways.
   The file data/ja.bin is described in make_ja.py. A kana is one byte: letter - 0x3040, ー = 0x5B. */
#define KA(c) ((c) - 0x3040)
#define JAKANA 80
#define JATYPES 2700
#define JANODES 9000
#define JAHEAP 12000
typedef struct { int cost, total, next; short left, right; unsigned char from, to, kind; const unsigned char *text, *read; unsigned char nread; } JaNode;      /* kind: letters | kana at the end << 4, 0xFF = the kana as typed, 0xFE = in katakana */
static JaNode *jaN; static int jaCount, jaEnd[JAKANA + 1]; static unsigned char jaK[JAKANA + 4]; static int jaLen;
static const char JA_VOWEL[] = "?aaiiuueeooaaiiuueeooaaiiuueeooaaii?uueeooaiueoaaaiiiuuueeeoooaiueoaauuooaiueoaaieo?u";      /* the vowel of each kana, from ぁ to ゔ */
static int ja_vowel(int k) { return k > 0 && k < 0x55 ? JA_VOWEL[k] : '?'; }

/* rows: what stands before a, i, u, e, o; the longest one that fits */
static const struct { const char *in; const wchar_t *out[5]; } JA_ROW[] = {
 {"shy",{L"しゃ",L"し",L"しゅ",L"しぇ",L"しょ"}},{"chy",{L"ちゃ",L"ち",L"ちゅ",L"ちぇ",L"ちょ"}},{"dzy",{L"ぢゃ",L"ぢ",L"ぢゅ",L"ぢぇ",L"ぢょ"}},{"xts",{L"っ",L"っ",L"っ",L"っ",L"っ"}},
 {"sh",{L"しゃ",L"し",L"しゅ",L"しぇ",L"しょ"}},{"sy",{L"しゃ",L"し",L"しゅ",L"しぇ",L"しょ"}},{"ch",{L"ちゃ",L"ち",L"ちゅ",L"ちぇ",L"ちょ"}},{"ty",{L"ちゃ",L"ち",L"ちゅ",L"ちぇ",L"ちょ"}},{"cy",{L"ちゃ",L"ち",L"ちゅ",L"ちぇ",L"ちょ"}},
 {"ts",{L"つぁ",L"つぃ",L"つ",L"つぇ",L"つぉ"}},{"th",{L"てゃ",L"てぃ",L"てゅ",L"てぇ",L"てょ"}},{"dh",{L"でゃ",L"でぃ",L"でゅ",L"でぇ",L"でょ"}},{"dz",{L"ざ",L"じ",L"づ",L"ぜ",L"ぞ"}},{"dy",{L"ぢゃ",L"ぢ",L"ぢゅ",L"ぢぇ",L"ぢょ"}},
 {"jy",{L"じゃ",L"じ",L"じゅ",L"じぇ",L"じょ"}},{"zy",{L"じゃ",L"じ",L"じゅ",L"じぇ",L"じょ"}},{"ky",{L"きゃ",L"き",L"きゅ",L"きぇ",L"きょ"}},{"gy",{L"ぎゃ",L"ぎ",L"ぎゅ",L"ぎぇ",L"ぎょ"}},{"ny",{L"にゃ",L"に",L"にゅ",L"にぇ",L"にょ"}},
 {"hy",{L"ひゃ",L"ひ",L"ひゅ",L"ひぇ",L"ひょ"}},{"by",{L"びゃ",L"び",L"びゅ",L"びぇ",L"びょ"}},{"py",{L"ぴゃ",L"ぴ",L"ぴゅ",L"ぴぇ",L"ぴょ"}},{"my",{L"みゃ",L"み",L"みゅ",L"みぇ",L"みょ"}},{"ry",{L"りゃ",L"り",L"りゅ",L"りぇ",L"りょ"}},{"ly",{L"りゃ",L"り",L"りゅ",L"りぇ",L"りょ"}},
 {"fy",{L"ふゃ",L"ふぃ",L"ふゅ",L"ふぇ",L"ふょ"}},{"xy",{L"ゃ",L"ぃ",L"ゅ",L"ぇ",L"ょ"}},{"xt",{L"っ",L"っ",L"っ",L"っ",L"っ"}},{"kw",{L"くぁ",L"くぃ",L"く",L"くぇ",L"くぉ"}},{"qu",{L"くぁ",L"くぃ",L"く",L"くぇ",L"くぉ"}},{"gw",{L"ぐぁ",L"ぐぃ",L"ぐ",L"ぐぇ",L"ぐぉ"}},
 {"",{L"あ",L"い",L"う",L"え",L"お"}},{"k",{L"か",L"き",L"く",L"け",L"こ"}},{"g",{L"が",L"ぎ",L"ぐ",L"げ",L"ご"}},{"s",{L"さ",L"し",L"す",L"せ",L"そ"}},{"z",{L"ざ",L"じ",L"ず",L"ぜ",L"ぞ"}},{"j",{L"じゃ",L"じ",L"じゅ",L"じぇ",L"じょ"}},
 {"t",{L"た",L"ち",L"つ",L"て",L"と"}},{"d",{L"だ",L"ぢ",L"づ",L"で",L"ど"}},{"n",{L"な",L"に",L"ぬ",L"ね",L"の"}},{"h",{L"は",L"ひ",L"ふ",L"へ",L"ほ"}},{"b",{L"ば",L"び",L"ぶ",L"べ",L"ぼ"}},{"p",{L"ぱ",L"ぴ",L"ぷ",L"ぺ",L"ぽ"}},
 {"f",{L"ふぁ",L"ふぃ",L"ふ",L"ふぇ",L"ふぉ"}},{"m",{L"ま",L"み",L"む",L"め",L"も"}},{"y",{L"や",L"い",L"ゆ",L"いぇ",L"よ"}},{"r",{L"ら",L"り",L"る",L"れ",L"ろ"}},{"l",{L"ら",L"り",L"る",L"れ",L"ろ"}},{"w",{L"わ",L"うぃ",L"う",L"うぇ",L"を"}},
 {"v",{L"ゔぁ",L"ゔぃ",L"ゔ",L"ゔぇ",L"ゔぉ"}},{"c",{L"か",L"し",L"く",L"せ",L"こ"}},{"q",{L"くぁ",L"くぃ",L"く",L"くぇ",L"くぉ"}},{"x",{L"ぁ",L"ぃ",L"ぅ",L"ぇ",L"ぉ"}}};
static int ja_aiueo(char c) { const char *p = c ? strchr("aiueo", c) : 0; return p ? p - "aiueo" : -1; }
static int ja_kana(const char *typed, wchar_t *out, int max) {
    char s[MAXIN + 4]; int i, n = 0, r, v; for (i = 0; typed[i] && i < MAXIN; i++) s[i] = low(typed[i]); s[i] = s[i + 1] = s[i + 2] = s[i + 3] = 0;
    for (i = 0; s[i] && n < max - 3;) {
        const char *p = s + i; const wchar_t *o = 0; int k = 0;
        if (*p == '-') { out[n++] = L'ー'; i++; continue; }
        if (*p == '\'') { i++; continue; }
        if (*p == 'n' && ja_aiueo(p[1]) < 0 && !(p[1] == 'y' && ja_aiueo(p[2]) >= 0)) { out[n++] = L'ん'; i += p[1] == '\'' || (p[1] == 'n' && ja_aiueo(p[2]) < 0 && p[2] != 'y') ? 2 : 1; continue; }
        if (*p == 'm' && p[1] && strchr("bpm", p[1])) { out[n++] = L'ん'; i++; continue; }
        if (ja_aiueo(*p) < 0 && (p[0] == p[1] || (p[0] == 't' && p[1] == 'c' && p[2] == 'h'))) { out[n++] = L'っ'; i++; continue; }
        for (r = 0; r < (int)(sizeof JA_ROW / sizeof *JA_ROW) && !o; r++) if ((k = lstrlenA(JA_ROW[r].in), !strncmp(p, JA_ROW[r].in, k)) && (v = ja_aiueo(p[k])) >= 0) o = JA_ROW[r].out[v], k++;
        if (!o) for (r = 0; r < (int)(sizeof JA_ROW / sizeof *JA_ROW) && !o; r++) if ((k = lstrlenA(JA_ROW[r].in)) && !strncmp(p, JA_ROW[r].in, k)) o = JA_ROW[r].out[*p == 't' && k == 1 ? 4 : k > 1 && (p[1] == 'h' || p[1] == 'y') ? 1 : 2];      /* no vowel yet */
        if (!o) { i++; continue; }
        while (*o) out[n++] = *o++;
        i += k;
    }
    out[n] = 0; return n;
}

#define JA32(i) (((const unsigned *)DATA[JA])[i])
static int ja_pair(int right, int left) { return DATA[JA][JA32(2) + right * JA32(1) + left] << 6; }
static JaNode *ja_node(int from, int to, int left, int right, int cost) {
    JaNode *a; if (jaCount >= JANODES) return 0; a = jaN + jaCount; a->from = from; a->to = to; a->left = left; a->right = right; a->cost = cost; a->next = jaEnd[to]; jaEnd[to] = jaCount++; return a;
}
enum { JA_LONG = 1300, JA_SMALL = 4300, JA_TWIN = 300, JA_VOW = 2400, JA_KATA = 13000, JA_KATA1 = 1500, JA_RAW = 14000, JA_NO = 700 };     /* prices: long vowel left out; っ left out; zu for づ; o for a long う; unknown word in katakana, for each kana; one unknown kana; hono read as hon o */
/* may the kana t of the dictionary stand where k was typed, after the kana before? -1 = no */
static int ja_same(int k, int t, int before) {
    int v = ja_vowel(before); if (k == t) return 0;
    if ((k == (KA(L'ず')) && t == (KA(L'づ'))) || (k == (KA(L'じ')) && t == (KA(L'ぢ')))) return JA_TWIN;
    if (v == 'o' && t == (KA(L'う')) && (k == (KA(L'お')) || k == 0x5B)) return JA_VOW;
    if (t == 0x5B && k < 0x4B && ja_vowel(k) == v && (k == (KA(L'あ')) || k == (KA(L'い')) || k == (KA(L'う')) || k == (KA(L'え')) || k == (KA(L'お')))) return JA_VOW;
    if (t == 0x5B && v == 'o' && k == (KA(L'う'))) return JA_VOW;
    return -1;
}
/* may the kana t of the dictionary be left out in typing? */
static int ja_skip(int t, int before) {
    int v = ja_vowel(before);
    if (t == (KA(L'う'))) return v == 'o' || v == 'u' ? JA_LONG : -1;
    if (t == (KA(L'お'))) return v == 'o' ? JA_LONG : -1;
    if (t == 0x5B) return JA_LONG;
    if (t == (KA(L'い'))) return v == 'e' ? JA_SMALL : -1;
    return t == (KA(L'っ')) ? JA_SMALL : -1;
}
static void ja_look(int i) {
    static const int LEFT[] = {KA(L'う'), KA(L'お'), 0x5B, KA(L'い'), KA(L'っ')}; const unsigned char *data = DATA[JA] + JA32(4); const unsigned *index = (const unsigned *)(DATA[JA] + JA32(3));
    int first, a, b, d, s, z, left = jaLen - i;
    for (first = 0; first < 2; first++) for (a = 0; a < 96; a++) {
        int k0 = jaK[i], f = first ? k0 == (KA(L'ず')) ? KA(L'づ') : k0 == (KA(L'じ')) ? KA(L'ぢ') : 0 : k0, row[26][3]; unsigned char tok[26]; const unsigned char *p, *end; int dead = 99;
        if (!f) break;
        if (a) { for (b = 0; b < 5 && LEFT[b] != a; b++); if (!(left > 1 && ja_same(jaK[i + 1], a, f) >= 0) && !(b < 5 && ja_skip(a, f) >= 0)) continue; }
        b = f * 96 + a; p = data + index[b]; end = data + index[b + 1];
        row[0][0] = first ? JA_TWIN : 0; row[0][1] = row[0][2] = 1 << 28;
        while (p < end) {
            int share = p[0], n = share + p[1], len; const unsigned char *e, *stop; memcpy(tok + share, p + 2, p[1]); e = p + 2 + p[1]; len = e[0] | e[1] << 8; e += 2; stop = p = e + len;
            if (share >= dead) continue;
            dead = 99;
            for (d = share; d < n; d++) {
                int any = 0; row[d + 1][0] = row[d + 1][1] = row[d + 1][2] = 1 << 28;
                for (s = 0; s < 3; s++) if (row[d][s] < 1 << 28) {
                    int at = d - s, c; if (at < left) { c = d ? ja_same(jaK[i + at], tok[d], tok[d - 1]) : 0; if (c >= 0 && row[d][s] + c < row[d + 1][s]) row[d + 1][s] = row[d][s] + c, any = 1; }
                    if (d && s < 2 && (c = ja_skip(tok[d], tok[d - 1])) >= 0 && row[d][s] + c < row[d + 1][s + 1]) row[d + 1][s + 1] = row[d][s] + c, any = 1;
                }
                if (!any) { dead = d + 1; break; }
            }
            if (dead != 99) continue;
            for (s = 0; s < 3; s++) if (row[n][s] < 1 << 28) for (e = stop - len; e < stop;) {
                int k = e[0], l = e[1] | e[2] << 8, r = l & 0x7FFF, u; JaNode *x; e += 3; if (l & 0x8000) r = e[0] | e[1] << 8, e += 2; l &= 0x7FFF;
                x = ja_node(i, i + n - s, l, r, (*e++ << 5) + row[n][s]); if (!x) return;
                x->kind = k; x->text = e; x->read = 0; x->nread = n; for (u = k & 15, z = 0; z < u; z++) e += e[0] == 0x4D ? 3 : e[0] >= 0x4E && e[0] < 0xA0 ? 2 : 1;
                x->read = jaK + i; if (row[n][s]) { static unsigned char pool[16384]; static int used; if (used + n > (int)sizeof pool) used = 0; memcpy(pool + used, tok, n); x->read = pool + used; used += n; }      /* the reading of the dictionary, not the one typed */
            }
        }
    }
}
static wchar_t ja_char(int k, int kata) { return k == 0x5B ? 0x30FC : kata ? 0x30A0 + k : 0x3040 + k; }
static int ja_text(const JaNode *a, wchar_t *w) {
    int n = 0, i, u = a->kind & 15, t = a->kind >> 4; const unsigned char *e = a->text;
    if (a->kind >= 0xFE || !u) { int kata = a->kind == 0xFE || (a->kind < 0xFE && t); for (i = 0; i < a->nread; i++) w[n++] = ja_char(a->read[i], kata); return n; }
    for (i = 0; i < u; i++) { int c = *e++; if (c < 0x4D) w[n++] = 0x3041 + c; else if (c >= 0xA0) w[n++] = 0x3000 + c; else if (c == 0x4D) w[n++] = e[0] << 8 | e[1], e += 2; else w[n++] = c << 8 | *e++; }
    for (i = a->nread - t; i < a->nread; i++) w[n++] = ja_char(a->read[i], 0);
    return n;
}
typedef struct { int f, g, node, up; } JaWay;
/* jaBefore: the word typed just before ended in the te form (tabete, nonde): type of that ending, else 0. Then mimasu, ikimasu, kimasu are helpers, written in kana */
static int jaBefore, jaTails; static struct { wchar_t w[96]; int right; } jaTail[MAXC];
static int ja_te(const wchar_t *w) { int i, r; for (i = 0; i < jaTails; i++) if (!lstrcmpW(jaTail[i].w, w)) { r = jaTail[i].right; return r == (JA32(7) & 0xFFFF) || r == JA32(7) >> 16 ? r : 0; } return 0; }
/* the best readings of what was typed, best first; score = -cost / 8 */
static int ja_ways(const char *typed, Cand *c, int max) {
    static JaWay *way; static int *heap; static int bestR[JATYPES]; wchar_t kana[JAKANA + 4], w[256]; int i, j, n = 0, k, ways = 0, hn = 0, last, turns, noun, name;
    if (!DATA[JA]) return 0;
    if (!jaN) { jaN = HeapAlloc(GetProcessHeap(), 0, JANODES * sizeof *jaN); way = HeapAlloc(GetProcessHeap(), 0, JAHEAP * sizeof *way); heap = HeapAlloc(GetProcessHeap(), 0, (JAHEAP + 1) * sizeof *heap); if (!jaN || !way || !heap) return 0; }
    jaLen = ja_kana(typed, kana, JAKANA); if (!jaLen) return 0;
    for (i = 0; i < jaLen; i++) jaK[i] = kana[i] == 0x30FC ? 0x5B : kana[i] - 0x3040;
    noun = JA32(5); name = JA32(6); jaCount = 0; for (i = 0; i <= jaLen; i++) jaEnd[i] = -1;
    ja_node(0, 0, 0, jaBefore, 0)->total = 0;
    for (i = 0; i < jaLen; i++) {
        int from = jaCount, nr = 0, nl = JA32(1); static int done[JATYPES], right[JATYPES], cost[JATYPES]; JaNode *x; if (jaEnd[i] < 0) continue;
        for (k = 1; k <= jaLen - i && k <= 12; k++) { x = ja_node(i, i + k, name, name, JA_KATA + JA_KATA1 * k); if (x) x->kind = 0xFE, x->read = jaK + i, x->nread = k, x->text = 0; }      /* an unknown word: katakana */
        x = ja_node(i, i + 1, noun, noun, JA_RAW); if (x) x->kind = 0xFF, x->read = jaK + i, x->nread = 1, x->text = 0;
        ja_look(i);
        for (j = 0; j < nl; j++) bestR[j] = 1 << 30, done[j] = -1;
        for (j = jaEnd[i]; j >= 0; j = jaN[j].next) if (jaN[j].total < bestR[jaN[j].right]) bestR[jaN[j].right] = jaN[j].total;
        for (j = 0; j < nl; j++) if (bestR[j] < 1 << 30) right[nr] = j, cost[nr++] = bestR[j];
        for (j = from; j < jaCount; j++) { int l = jaN[j].left, q, b = 1 << 30; if (done[l] < 0) { for (q = 0; q < nr; q++) { int t = cost[q] + ja_pair(right[q], l); if (t < b) b = t; } done[l] = b; } jaN[j].total = done[l] + jaN[j].cost; }
    }
    /* the best ways, one after the other: from the end back to the beginning; total of a word = the cheapest way from the beginning to it */
    #define JA_PUSH(F, G, N, U) if (ways < JAHEAP) { int q = ++hn; way[ways].f = F; way[ways].g = G; way[ways].node = N; way[ways].up = U; while (q > 1 && way[heap[q / 2]].f > F) heap[q] = heap[q / 2], q /= 2; heap[q] = ways++; }
    for (j = jaEnd[jaLen]; j >= 0; j = jaN[j].next) { int g = ja_pair(jaN[j].right, 0); JA_PUSH(jaN[j].total + g, g, j, -1) }
    last = hn ? way[heap[1]].f + 5000 : 0;
    for (turns = 0; turns < 3000 && hn && n < max; turns++) {
        int top = heap[1], x = heap[hn--], q = 1, node; JaWay a = way[top];
        while (q * 2 <= hn) { int z = q * 2; if (z < hn && way[heap[z + 1]].f < way[heap[z]].f) z++; if (way[x].f <= way[heap[z]].f) break; heap[q] = heap[z]; q = z; } heap[q] = x;
        if (a.f > last) break;
        node = a.node;
        if (!node) { k = 0; for (j = a.up; j >= 0 && k < 90; j = way[j].up) k += ja_text(jaN + way[j].node, w + k); if (k > 90) k = 90; w[k] = 0; for (j = 0; j < n && memcmp(c[j].w, w, 2 * k + 2); j++); if (j == n && max > 1 && n < MAXC) { int t = a.up; while (t >= 0 && way[t].up >= 0) t = way[t].up; lstrcpyW(jaTail[n].w, w); jaTail[n].right = t >= 0 ? jaN[way[t].node].right : 0; jaTails = n + 1; } if (j == n) lstrcpyW(c[n].w, w), c[n++].score = -a.f / 8; continue; }
        for (j = jaEnd[jaN[node].from]; j >= 0; j = jaN[j].next) { int g = a.g + jaN[node].cost + ja_pair(jaN[j].right, jaN[node].left), f = g + jaN[j].total; if (f <= last) JA_PUSH(f, g, j, top) }
    }
    return n;
}
static int ja_suggest(const char *typed, Cand *c, int max) {
    static Cand more[1]; wchar_t kana[JAKANA + 4], w[JAKANA + 4]; char s[MAXIN + 8]; int i, j, n, len = lstrlenA(typed), tries = 0;
    n = ja_ways(typed, c, max - 2); if (!n) return 0;
    if (len == 1 || (len == 2 && low(typed[0]) == 'w')) {               /* typed alone, between spaces: watashi wa, hon o */
        char v = low(typed[len - 1]); const wchar_t *p = len == 2 && v == 'a' ? L"は" : v == 'o' ? L"を" : len == 1 && v == 'e' ? L"へ" : 0; if (p) n = add(c, n, max - 2, p, 0);
    }
    for (i = 1; i < len - 2 && tries < 4 && len < MAXIN - 2; i++) if (low(typed[i]) == 'n' && strchr("oeOE", typed[i + 1]) && low(typed[i - 1]) != 'n' && strchr("aiueo", low(typed[i - 1]))) {      /* honoyomu, nihoneiku: also hon + o, nihon + e */
        memcpy(s, typed, i + 1); s[i + 1] = '\''; lstrcpyA(s + i + 2, typed + i + 1); tries++;
        if (ja_ways(s, more, 1)) n = add(c, n, max - 2, more[0].w, more[0].score - JA_NO / 8);
    }
    len = ja_kana(typed, kana, JAKANA);
    for (i = 0; i < 2 && n < max; i++) {                                 /* always offered: only hiragana, only katakana */
        for (j = 0; j < len; j++) w[j] = i && kana[j] != 0x30FC ? kana[j] + 96 : kana[j]; w[len] = 0; for (j = 0; j < n && lstrcmpW(c[j].w, w); j++);
        if (j == n || memcmp(c[j].w, w, 2 * len + 2)) lstrcpynW(c[n].w, w, 96), c[n++].score = -9999;
    }
    return n;
}
