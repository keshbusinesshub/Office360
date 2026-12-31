/* OFFICE 360 Typing: turns Sinhala, Tamil, Hindi, Urdu, Arabic, Korean, Russian or Japanese written in English letters into real letters.
   Two ways together: (1) a list of real words, compared letter by letter with what was typed, so loose
   spelling works (oyata -> ඔයාට); (2) fixed rules for words that are not in the list (names). Japanese is different: japanese.h.
   No C library is needed besides string.h, so it runs on every Windows from 7 on. */
#include <windows.h>
#include <string.h>
#define MAXIN 80
#define MAXTOK 44
#define MAXC 9
enum { EN, SI, TA, HI, UR, AR, KO, RU, JA, NLANG };                        /* tables of HI and later: languages.py -> data/langs.h */
static const char *const CODE[NLANG] = {"en", "si", "ta", "hi", "ur", "ar", "ko", "ru", "ja"};
typedef struct { wchar_t w[96]; int score; } Cand;
typedef struct { unsigned char tok; const char *forms; } Emit;      /* forms: "th:0 t:4"  cost in tenths; "-" = nothing typed */

static const Emit SI_EMIT[] = {
 {0x80,"a:0 -:16 e:16 A:2"},{0x81,"-:0"},{0x4A,"-:0"},
 {0x05,"a:0"},{0x06,"aa:0 a:3 A:3"},{0x07,"ae:0 A:0 a:7 e:12"},{0x08,"aee:0 aae:0 Ae:0 ae:3 a:9 A:4 ee:14"},
 {0x09,"i:0"},{0x0A,"ii:0 ee:1 I:1 i:4"},{0x0B,"u:0"},{0x0C,"uu:0 oo:1 U:1 u:4"},{0x0D,"ru:0 ri:1 R:3"},
 {0x11,"e:0"},{0x12,"ee:0 ea:2 E:1 e:2 eh:3"},{0x13,"ai:0 ayi:2 ei:5"},{0x14,"o:0"},{0x15,"oo:0 oe:1 O:1 o:2 oh:3"},{0x16,"au:0 ou:1 aw:3"},
 {0x4F,"aa:0 a:3 A:3 ah:6"},{0x50,"ae:0 A:0 a:5 e:10"},{0x51,"aee:0 aae:0 Ae:0 ae:2 a:8 ea:8 A:4"},
 {0x52,"i:0 y:7"},{0x53,"ii:0 ee:1 I:1 i:4"},{0x54,"u:0 -:12"},{0x56,"uu:0 oo:1 U:1 u:4"},{0x58,"ru:0 ri:2 R:3 ur:5"},{0x72,"ruu:0 ru:3"},
 {0x59,"e:0"},{0x5A,"ee:0 ea:2 E:1 e:2"},{0x5B,"ai:0 ei:4 e:8"},{0x5C,"o:0"},{0x5D,"oo:0 oe:1 O:1 o:2"},{0x5E,"au:0 ou:1 aw:3"},
 {0x02,"ng:0 n:2 m:3 x:0"},{0x03,"h:0 -:8"},
 {0x1A,"k:0 c:4 q:4"},{0x1B,"kh:0 k:4 K:1"},{0x1C,"g:0"},{0x1D,"gh:0 g:4 G:1"},{0x1E,"ng:0 n:3"},{0x1F,"ng:1 nng:0 g:9"},
 {0x20,"ch:0 c:3"},{0x21,"chh:0 Ch:0 ch:3"},{0x22,"j:0"},{0x23,"jh:0 j:5"},{0x24,"ny:0 gn:1 kn:2 n:5"},{0x25,"gn:0 kn:3 jn:1 n:8 ny:3"},{0x26,"nj:1"},
 {0x27,"t:0 T:0"},{0x28,"T:1 th:6 t:5"},{0x29,"d:0 D:0"},{0x2A,"dh:5 d:6 D:2"},{0x2B,"N:0 n:3"},{0x2C,"nd:2 nnd:0"},
 {0x2D,"th:0 t:4"},{0x2E,"thh:0 Th:0 th:2 t:7"},{0x2F,"dh:0 d:1 th:12"},{0x30,"Dh:0 dh:2 d:4"},{0x31,"n:0"},{0x33,"ndh:0 nd:1"},
 {0x34,"p:0"},{0x35,"ph:0 P:1 p:4 f:8"},{0x36,"b:0"},{0x37,"bh:0 b:3 B:2"},{0x38,"m:0"},{0x39,"mb:0 B:0 b:12"},
 {0x3A,"y:0 -:14"},{0x3B,"r:0"},{0x3D,"l:0"},{0x40,"w:0 v:0 -:14"},{0x41,"sh:0 s:4 S:1"},{0x42,"Sh:0 sh:1 s:5 S:2"},{0x43,"s:0 z:2"},
 {0x44,"h:0 -:14"},{0x45,"L:0 l:2"},{0x46,"f:0 ph:2 F:0"},{0,0}};

static const Emit TA_EMIT[] = {
 {0x80,"a:0 -:16 e:12"},{0x4D,"-:0"},{0x03,"q:0 h:3 -:2"},
 {0x05,"a:0"},{0x06,"aa:0 A:1 a:3"},{0x07,"i:0 e:7"},{0x08,"ii:0 ee:1 I:1 i:3"},{0x09,"u:0 o:9"},{0x0A,"uu:0 oo:1 U:1 u:3"},
 {0x0E,"e:0 ye:4"},{0x0F,"ee:0 ae:1 ea:2 E:1 e:2 yae:4"},{0x10,"ai:0 ay:3 ei:3"},{0x12,"o:0"},{0x13,"oo:0 oa:2 O:1 o:2"},{0x14,"au:0 ow:2 ou:2 av:3"},
 {0x3E,"aa:0 A:1 a:3"},{0x3F,"i:0 y:7"},{0x40,"ii:0 ee:1 I:1 i:3"},{0x41,"u:0 -:14"},{0x42,"uu:0 oo:1 U:1 u:3"},
 {0x46,"e:0"},{0x47,"ee:0 ae:1 ea:2 E:1 e:2"},{0x48,"ai:0 ei:2 ay:3 e:6 a:9"},{0x4A,"o:0"},{0x4B,"oo:0 oa:2 O:1 o:2"},{0x4C,"au:0 ow:2 ou:2"},
 {0x15,"k:0 g:1 h:4 c:4 kh:3 gh:3 q:5"},{0x19,"n:0 ng:0"},{0x1A,"s:0 ch:1 c:2 sh:3 j:6 z:6"},{0x1C,"j:0"},{0x1E,"nj:0 ny:0 gn:1 n:1"},
 {0x1F,"t:0 d:0 T:0 D:0"},{0x23,"N:0 n:3"},{0x24,"th:0 dh:1 t:3 d:4"},{0x28,"n:0 nh:0 N:4"},{0x29,"n:0"},
 {0x2A,"p:0 b:1 f:4 ph:3 bh:3"},{0x2E,"m:0"},{0x2F,"y:0 i:8"},{0x30,"r:0"},{0x31,"R:0 r:1 t:4 tr:3 dr:0 d:6"},{0x32,"l:0"},{0x33,"L:0 l:2"},
 {0x34,"zh:0 z:1 l:4 L:3"},{0x35,"v:0 w:0"},{0x36,"sh:0"},{0x37,"sh:0 Sh:0"},{0x38,"s:0 S:0"},{0x39,"h:0"},{0,0}};

typedef struct { const char *in; wchar_t whole, sign; } Vow;
typedef struct { const char *in; const wchar_t *out; } Con;
typedef struct { const char *in; const wchar_t *at[3]; } Rule;       /* at the start, in the middle, at the end of a word */
#include "data/langs.h"

typedef struct { char n, c, s[4]; } Form;
static Form FORM[NLANG][256][16];
static const unsigned char *DATA[NLANG]; static int DSIZE[NLANG];

static void load_emit(int lang, const Emit *e) {
    for (; e->forms; e++) {
        const char *p = e->forms; int k = 0;
        while (*p) {
            Form *f = &FORM[lang][e->tok][k++]; f->n = 0; f->c = 0;
            if (*p == '-') p++; else while (*p != ':') f->s[(int)f->n++] = *p++;
            p++;
            while (*p >= '0' && *p <= '9') f->c = f->c * 10 + *p++ - '0';
            if (*p == ' ') p++;
        }
        FORM[lang][e->tok][k].n = -1;
    }
}
static void engine_init(void) {
    int l, t; for (l = 1; l < JA; l++) for (t = 0; t < 256; t++) FORM[l][t][0].n = -1;
    load_emit(SI, SI_EMIT); load_emit(TA, TA_EMIT); load_emit(HI, HI_EMIT); load_emit(UR, UR_EMIT); load_emit(AR, AR_EMIT); load_emit(KO, KO_EMIT); load_emit(RU, RU_EMIT);
}
static char low(char c) { return c >= 'A' && c <= 'Z' ? c + 32 : c; }
static int same(char typed, char form) { return typed == form ? 0 : low(typed) == form ? 5 : -1; }
static int indic(int lang) { return lang == SI || lang == TA || lang == HI; }
static int is_cons(int lang, int t) { return !indic(lang) ? 0 : lang == SI ? t >= 0x1A && t <= 0x46 : t >= 0x15 && t <= 0x39; }
static int virama(int lang) { return lang == SI ? 0x4A : lang == TA || lang == HI ? 0x4D : 0; }

/* ---- rules ---- */
static const Vow SI_V[] = {{"aae",0xD88,0xDD1},{"aee",0xD88,0xDD1},{"aa",0xD86,0xDCF},{"ae",0xD87,0xDD0},{"Ae",0xD88,0xDD1},{"AE",0xD88,0xDD1},{"au",0xD96,0xDDE},{"A",0xD87,0xDD0},{"a",0xD85,0},
 {"ii",0xD8A,0xDD3},{"I",0xD8A,0xDD3},{"i",0xD89,0xDD2},{"uu",0xD8C,0xDD6},{"U",0xD8C,0xDD6},{"u",0xD8B,0xDD4},{"ee",0xD92,0xDDA},{"ea",0xD92,0xDDA},{"E",0xD92,0xDDA},{"e",0xD91,0xDD9},
 {"oo",0xD95,0xDDD},{"oe",0xD95,0xDDD},{"ou",0xD96,0xDDE},{"O",0xD95,0xDDD},{"o",0xD94,0xDDC},{0,0,0}};
static const Vow TA_V[] = {{"aa",0xB86,0xBBE},{"ai",0xB90,0xBC8},{"au",0xB94,0xBCC},{"ae",0xB8F,0xBC7},{"A",0xB86,0xBBE},{"a",0xB85,0},{"ii",0xB88,0xBC0},{"I",0xB88,0xBC0},{"i",0xB87,0xBBF},
 {"uu",0xB8A,0xBC2},{"U",0xB8A,0xBC2},{"u",0xB89,0xBC1},{"ee",0xB8F,0xBC7},{"ea",0xB8F,0xBC7},{"ei",0xB90,0xBC8},{"E",0xB8F,0xBC7},{"e",0xB8E,0xBC6},{"oo",0xB93,0xBCB},{"oa",0xB93,0xBCB},{"ou",0xB94,0xBCC},{"O",0xB93,0xBCB},{"o",0xB92,0xBCA},{0,0,0}};
static const Con SI_C[] = {{"nng",L"ඟ"},{"ksh",L"ක්ෂ"},{"chch",L"ච්ච"},{"tth",L"ත්ත"},{"th",L"ත"},{"Th",L"ථ"},{"dh",L"ද"},{"Dh",L"ධ"},{"sh",L"ශ"},{"Sh",L"ෂ"},{"SH",L"ෂ"},{"ch",L"ච"},{"Ch",L"ඡ"},{"kh",L"ඛ"},{"gh",L"ඝ"},{"bh",L"භ"},{"ph",L"ඵ"},{"jh",L"ඣ"},
 {"gn",L"ඥ"},{"ny",L"ඤ"},{"k",L"ක"},{"g",L"ග"},{"c",L"ක"},{"j",L"ජ"},{"t",L"ට"},{"T",L"ඨ"},{"d",L"ද"},{"D",L"ඩ"},{"N",L"ණ"},{"n",L"න"},{"p",L"ප"},{"b",L"බ"},{"B",L"ඹ"},{"m",L"ම"},{"y",L"ය"},{"r",L"ර"},{"l",L"ල"},{"L",L"ළ"},{"w",L"ව"},{"v",L"ව"},{"s",L"ස"},{"z",L"ස"},{"h",L"හ"},{"f",L"ෆ"},{"q",L"ක"},{"x",L"ක්ස"},{0,0}};
static const Con TA_C[] = {{"ngk",L"ங்க"},{"ng",L"ங்க"},{"ndr",L"ன்ற"},{"nth",L"ந்த"},{"ndh",L"ந்த"},{"nj",L"ஞ்ச"},{"nd",L"ண்ட"},{"nt",L"ண்ட"},{"ny",L"ஞ"},{"gn",L"ஞ"},{"ksh",L"க்ஷ"},{"tth",L"த்த"},{"tr",L"ற்ற"},{"th",L"த"},{"dh",L"த"},{"zh",L"ழ"},{"sh",L"ஷ"},{"ch",L"ச"},{"kh",L"க"},{"gh",L"க"},{"ph",L"ப"},{"bh",L"ப"},
 {"k",L"க"},{"g",L"க"},{"c",L"ச"},{"s",L"ச"},{"S",L"ஸ"},{"j",L"ஜ"},{"t",L"ட"},{"d",L"ட"},{"N",L"ண"},{"n",L"ன"},{"p",L"ப"},{"b",L"ப"},{"m",L"ம"},{"y",L"ய"},{"r",L"ர"},{"R",L"ற"},{"l",L"ல"},{"L",L"ள"},{"z",L"ழ"},{"v",L"வ"},{"w",L"வ"},{"h",L"ஹ"},{"f",L"ஃப"},{"q",L"க"},{"x",L"க்ஸ"},{0,0}};

static int starts(const char *s, const char *p) { int n = 0; while (p[n]) { if (s[n] != p[n]) return 0; n++; } return n; }
/* Urdu, Arabic, Russian: the longest rule that fits */
static void rules_plain(int lang, const char *s, wchar_t *out, int n) {
    const Rule *t = lang == UR ? UR_RULE : lang == AR ? AR_RULE : RU_RULE, *r; int pass, k = 0, start = n == 0;
    while (*s && n < 84) {
        if (lang != RU && s[0] == s[1] && !strchr("aeiou", low(s[0]))) { s++; continue; }          /* a doubled letter is written once */
        for (pass = 0, k = 0; pass < 2 && !k; pass++) for (r = t; r->in; r++) {
            char q[5]; int i; for (i = 0; i < 4 && s[i]; i++) q[i] = pass ? low(s[i]) : s[i]; q[i] = 0;
            if (!(k = starts(q, r->in))) continue;
            if (lang == RU && k == 2 && r->in[1] == 'y' && strchr("aeiou", r->in[0]) && s[2] && strchr("aeou", low(s[2]))) { k = 0; continue; }      /* maya: ma + ya */
            lstrcpyW(out + n, r->at[start ? 0 : s[k] ? 1 : 2]); n += lstrlenW(out + n); break;
        }
        s += k ? k : 1; start = 0;
    }
    out[n] = 0;
}
typedef struct { const char *in; int i; } Part;
static int part(const Part *p, const char *s, int *i) { int k; for (; p->in; p++) if ((k = starts(s, p->in))) { *i = p->i; return k; } return 0; }
static void rules_korean(const char *in, wchar_t *out, int n) {
    static const Part B[] = {{"kk",1},{"gg",1},{"tt",4},{"dd",4},{"pp",8},{"bb",8},{"ss",10},{"jj",13},{"ch",14},{"sh",9},{"g",0},{"n",2},{"d",3},{"r",5},{"l",5},{"m",6},{"b",7},{"v",7},{"s",9},{"j",12},{"z",12},{"k",15},{"c",15},{"q",15},{"x",15},{"t",16},{"p",17},{"f",17},{"h",18},{0,0}},
        V[] = {{"yeo",6},{"yae",3},{"wae",10},{"weo",14},{"eui",19},{"woo",13},{"ae",1},{"ya",2},{"eo",4},{"ye",7},{"wa",9},{"oe",11},{"yo",12},{"oo",13},{"wo",14},{"we",15},{"wi",16},{"yu",17},{"eu",18},{"ui",19},{"ee",20},{"a",0},{"e",5},{"o",8},{"u",13},{"i",20},{"w",13},{"y",20},{0,0}},
        E[] = {{"ng",21},{"n",4},{"l",8},{"r",8},{"m",16},{"k",1},{"g",1},{"p",17},{"b",17},{"t",19},{"s",19},{"d",7},{0,0}};
    char s[MAXIN + 1]; const char *p = s; int i; for (i = 0; in[i] && i < MAXIN; i++) s[i] = low(in[i]); s[i] = 0;
    while (*p && n < 84) {
        int b = 11, v = 18, e = 0, k = part(B, p, &b), g; p += k; g = part(V, p, &v); if (!k && !g) { p++; continue; } p += g;      /* no vowel typed: eu */
        if (g && (k = part(E, p, &e))) { if (p[k] && strchr("aeiouwy", p[k])) { if (k == 2) k = 1, e = 4; else k = 0, e = 0; } else if (p[k] == *p && k == 1 && strchr("kgpbts", *p)) k = 0, e = 0; p += k; }
        out[n++] = 0xAC00 + (b * 21 + v) * 28 + e;
    }
    out[n] = 0;
}
/* open: the text in out ends with a consonant that has no vowel yet (its virama is not written) */
static void rules(int lang, const char *s, wchar_t *out, int n, int open) {
    const wchar_t vir = lang == SI ? 0xDCA : lang == TA ? 0xBCD : 0x94D; const Vow *vows = lang == SI ? SI_V : lang == TA ? TA_V : HI_V; const Con *cons = lang == SI ? SI_C : lang == TA ? TA_C : HI_C; wchar_t last = open && n ? out[n - 1] : 0; int start = n == 0;
    if (lang == KO) { rules_korean(s, out, n); return; }
    if (!indic(lang)) { rules_plain(lang, s, out, n); return; }
    while (*s && n < 84) {
        const Vow *v; const Con *c; int k = 0; char t[8]; int pass;
        for (pass = 0; pass < 2 && !k; pass++) {                    /* second try: capital letters read as small ones */
            const char *q = s; if (pass) { int i; for (i = 0; i < 7 && s[i]; i++) t[i] = low(s[i]); t[i] = 0; q = t; }
            for (v = vows; v->in; v++) if ((k = starts(q, v->in))) {
                if (last) { if (v->sign) out[n++] = v->sign; }
                else if (n && !start && lang == SI && v->in[0] == 'i' && !v->in[1]) { out[n++] = 0xDBA; out[n++] = 0xDD2; }   /* mamai -> මමයි */
                else out[n++] = v->whole;
                last = 0; break;
            }
            if (k) break;
            if (lang == SI && (k = starts(q, "ng")) && !(q[2] == 'n' || q[2] == 'g')) {
                if (last) out[n++] = vir;
                out[n++] = 0xD82; last = 0;
                if (q[2] && strchr("aeiouAEIOUry", q[2])) last = out[n++] = 0xD9C;
                break;
            }
            for (c = cons; c->in; c++) if ((k = starts(q, c->in))) {
                const wchar_t *o = c->out; wchar_t f = *o;
                if (lang == TA && f == 0xBA9 && start) f = 0xBA8;                                  /* n at the start of a Tamil word */
                if (last) { out[n++] = vir; if (lang == SI && (f == 0xDBB || f == 0xDBA) && last != f && last != 0xDBB && last != 0xDBA) out[n++] = 0x200D; }
                out[n++] = f; for (o++; *o; o++) out[n++] = *o;
                last = out[n - 1]; break;
            }
            if (k) break;
        }
        if (!k) { s++; continue; }
        s += k; start = 0;
    }
    if (last && lang != HI) out[n++] = vir;                               /* Hindi leaves it out at the end of a word */
    out[n] = 0;
}

/* ---- words ---- */
static int add(Cand *c, int n, int max, const wchar_t *w, int score) {
    int i, j;
    for (i = 0; i < n; i++) if (!lstrcmpW(c[i].w, w) && !memcmp(c[i].w, w, 2 * lstrlenW(w))) {
        if (score <= c[i].score) return n;
        for (; i < n - 1; i++) c[i] = c[i + 1];
        n--; break;
    }
    for (i = 0; i < n && c[i].score >= score; i++);
    if (i >= max) return n;
    if (n < max) n++;
    for (j = n - 1; j > i; j--) c[j] = c[j - 1];
    lstrcpynW(c[i].w, w, 96); c[i].score = score; return n;
}
static int text_of(int lang, const unsigned char *t, int n, wchar_t *w) {
    int i, k = 0; const wchar_t *a = lang == UR ? UR_ALPHA : lang == AR ? AR_ALPHA : RU_ALPHA;
    if (lang == KO) for (i = 0; i < n; i++) { if (t[i] < 20) w[k++] = 0xAC00 + (t[i] - 1) * 588; else if (k) w[k - 1] += t[i] < 41 ? (t[i] - 20) * 28 : t[i] - 40; }
    else for (i = 0; i < n; i++) if (t[i] != 0x80 && t[i] != 0x82) w[k++] = !indic(lang) ? a[t[i] - 1] : t[i] == 0x81 ? 0x200D : (lang == SI ? 0xD80 : lang == TA ? 0xB80 : 0x900) + t[i];
    w[k] = 0; return k;
}
#define DEAD 200
#define LIMIT 24
static int words(int lang, const char *in, Cand *c, int max, Cand *more, int *nmore) {
    static unsigned char row[MAXTOK + 1][MAXIN + 1]; static unsigned char alive[MAXTOK + 1];
    unsigned char tok[MAXTOK]; int len = lstrlenA(in), n = 0, depth = 0, dead = 999, vir = virama(lang), i;
    const unsigned char *p = DATA[lang], *end = p + DSIZE[lang]; Cand stem[4]; int ns = 0, stemat[4]; wchar_t w[96];
    *nmore = 0; if (!p) return 0;
    memset(row, DEAD, sizeof row); row[0][0] = 0; alive[0] = 1;
    for (; p < end; p += 3 + p[1]) {
        int share = p[0], total = share + p[1], f = p[2];
        memcpy(tok + share, p + 3, p[1]);
        if (share >= dead) continue;
        dead = 999;
        for (depth = share; depth < total; depth++) {
            int t = tok[depth], any = 0, from, extra; unsigned char *r = row[depth + 1]; const Form *fm;
            memset(r, DEAD, len + 1);
            for (extra = 0; extra < 2; extra++) {
                /* a doubled letter may be typed once (amma / ama), or shortened (tth, cch) */
                if (extra && !(depth >= 2 && is_cons(lang, t) && tok[depth - 1] == vir && tok[depth - 2] == t)) break;
                unsigned char *q = row[depth - 2 * extra];
                for (from = 0; from <= len; from++) if (q[from] < DEAD) for (fm = FORM[lang][t]; fm->n >= 0; fm++) {
                    int j, cost = q[from] + fm->c + extra * 6, at = from;
                    if (extra && fm->n > 1 && in[at] == fm->s[0] && in[at + 1] == fm->s[0]) { at++; cost -= 6; }
                    for (j = 0; j < fm->n; j++) { int d = at + j < len ? same(in[at + j], fm->s[j]) : -1; if (d < 0) break; cost += d; }
                    if (j < fm->n || cost > LIMIT) continue;
                    at += fm->n; if (cost < r[at]) r[at] = cost, any = 1;
                }
            }
            if (!any) { dead = depth + 1; break; }
        }
        if (dead != 999) continue;
        i = row[total][len];
        if (i <= LIMIT) { text_of(lang, tok, total, w); n = add(c, n, max, w, f - 4 * i); continue; }
        {   int d, best = DEAD, left = 0;
            for (d = total - 1; d > 0 && d >= total - 8; d--) if (row[d][len] < best) best = row[d][len], left = total - d;     /* longer words that begin like this */
            if (best <= 8 && len > 1) { text_of(lang, tok, total, w); *nmore = add(more, *nmore, 3, w, f - 4 * best - 5 * left); }
        }
        for (i = len - 1; i >= 4 && i >= len - 8; i--) if (row[total][i] <= 6) {      /* a known word with an ending that is not in the list */
            int open = tok[total - 1] == vir, vowel = strchr("aeiouAEIOU", in[i]) != 0, k;
            if (lang == HI) { if (vowel && tok[total - 1] != 0x80) continue; }
            else if (lang == KO ? vowel || low(in[i]) == 'y' || low(in[i]) == 'w' : indic(lang) && vowel != open) continue;
            k = text_of(lang, tok, total, w); if (open) k--; if (lang == HI) open = tok[total - 1] == 0x80 && vowel;
            rules(lang, in + i, w, k, open);
            ns = add(stem, ns, 1, w, f - 4 * row[total][i] - 25 - 8 * (len - i));
        }
    }
    (void)stemat; if (ns) n = add(c, n, max, stem[0].w, stem[0].score);
    return n;
}
#include "japanese.h"
/* fills c with up to max suggestions, best first */
static int suggest(int lang, const char *typed, Cand *c, int max) {
    Cand more[4]; int nm, n, i, j, caps = 0; wchar_t w[96]; char in[MAXIN + 1];
    if (lang == JA) return ja_suggest(typed, c, max);
    lstrcpynA(in, typed, MAXIN); if (lang == RU || lang == KO) for (i = 0; in[i]; i++) { if (in[i] < 'a') caps++; in[i] = low(in[i]); }
    n = words(lang, in, c, max, more, &nm);
    w[0] = 0; rules(lang, in, w, 0, 0);
    if (w[0]) { int s = -4; if (n == max && c[n - 1].score >= s) s = c[n - 1].score, n--; n = add(c, n, max, w, s); }     /* the plain reading is always offered */
    for (i = 0; i < nm && n < max; i++) { for (j = 0; j < n; j++) if (!memcmp(c[j].w, more[i].w, 2 * lstrlenW(more[i].w) + 2)) break; if (j == n) { lstrcpyW(c[n].w, more[i].w); c[n++].score = -999; } }
    if (lang == RU && caps && typed[0] < 'a') for (i = 0; i < n; i++) CharUpperBuffW(c[i].w, caps > 1 && caps == lstrlenA(typed) ? lstrlenW(c[i].w) : 1);     /* Moskva, MOSKVA */
    return n;
}
