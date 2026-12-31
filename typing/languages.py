"""The languages of OFFICE 360 Typing after Sinhala and Tamil: Hindi, Urdu, Arabic, Korean, Russian. (Japanese works in another way: japanese.h and make_ja.py.)
make_words.py turns this into data/langs.h (for engine.h) and data/<code>.bin (the words).

LETTERS: how each letter may be typed: "sh:0 s:5" = sh is right, s is accepted with a cost of 5 tenths; "-" = nothing typed.
VOWEL:   the short vowel that is heard after a consonant but not written (Hindi, Urdu, Arabic).
RULES:   for words that are not in the list: typed, letter at the start | in the middle | at the end of the word.
To add a language: add it here, to the list in engine.h (enum, CODE) and to LANG in typing.c."""

def table(text):
    p = text.split(); out, key = {}, None
    for x in p:
        if ':' in x: out[key].append(x)
        else: key = x; out[key] = []
    return {k: ' '.join(v) for k, v in out.items()}

# ---- Hindi: stored like Sinhala and Tamil, letter minus 0x900 ----
HI_VOWEL = 'a:0 -:5 u:16'
HI = table('''
अ a:0 आ aa:0 a:3 A:3 इ i:0 e:8 ई ee:0 ii:0 I:1 i:3 उ u:0 ऊ oo:0 uu:0 U:1 u:3 ऋ ri:0 ru:2 ए e:0 ae:2 ye:4 ऐ ai:0 ae:2 e:4 ओ o:0 औ au:0 ou:2 o:4 ऑ o:0 aw:2 ऍ e:0 a:3
ा aa:0 a:2 A:2 ि i:0 e:8 ी ee:0 ii:0 I:1 i:2 ु u:0 oo:8 ू oo:0 uu:0 U:1 u:3 ृ ri:0 ru:2 r:3 े e:0 ei:1 ay:3 ae:4 ै ai:0 ei:3 ay:3 ae:2 e:4 ो o:0 oo:6 u:8 ौ au:0 ou:2 o:4 ॉ o:0 aw:3 a:5 ॅ e:0 a:3
् -:0 ं n:0 m:1 ng:3 -:5 ँ n:0 -:3 m:4 ः h:0 -:3 ़ -:0
क k:0 c:3 q:3 ख kh:0 k:5 ग g:0 घ gh:0 g:4 ङ ng:0 n:2 च ch:0 c:2 छ chh:0 ch:2 hh:2 ज j:0 z:1 g:6 झ jh:0 j:5 ञ n:0 ny:1 y:2
ट t:0 T:0 ठ Th:0 th:1 t:5 ड d:0 D:0 r:4 ढ Dh:0 dh:1 rh:2 d:5 ण N:0 n:1 त t:0 थ th:0 t:5 द d:0 th:9 ध dh:0 d:4 न n:0
प p:0 फ ph:0 f:0 p:6 ब b:0 भ bh:0 b:4 म m:0 य y:0 -:12 र r:0 ल l:0 ळ l:1 व v:0 w:0 b:12 श sh:0 s:5 ष Sh:0 sh:1 s:5 स s:0 c:8 ह h:0 -:12''')
HI_V = [('aa', 'आा'), ('ai', 'ऐै'), ('au', 'औौ'), ('A', 'आा'), ('a', 'अ'), ('ee', 'ईी'), ('ii', 'ईी'), ('I', 'ईी'), ('i', 'इि'), ('oo', 'ऊू'), ('uu', 'ऊू'), ('U', 'ऊू'), ('u', 'उु'), ('ei', 'एे'), ('e', 'एे'), ('ou', 'औौ'), ('o', 'ओो')]
HI_C = [x.split('=') for x in '''ksh=क्ष chh=छ ch=च kh=ख gh=घ gy=ज्ञ jh=झ Th=ठ th=थ Dh=ढ dh=ध ph=फ bh=भ sh=श Sh=ष k=क c=क q=क़ g=ग j=ज z=ज़ T=ट t=त D=ड d=द N=ण n=न p=प f=फ़ b=ब m=म y=य r=र R=ड़ l=ल v=व w=व s=स h=ह x=क्स'''.split()]

# ---- Urdu ----
UR_VOWEL = 'a:0 i:0 u:0 -:1 e:2 o:4'; UR_END = '-:0 a:9 i:9 e:9'      # END: the same after the last letter of a word
UR = table('''
ا a:0 aa:0 A:0 i:2 u:2 e:3 o:4 -:10 آ aa:0 A:1 a:2 ب b:0 پ p:0 ت t:0 ٹ T:0 t:1 ث s:3 ج j:0 چ ch:0 c:3 ح H:0 h:1 خ kh:0 x:1 k:6 د d:0 ڈ D:0 d:1 ذ z:2 ر r:0 ڑ R:0 r:2 d:5 ز z:0 ژ zh:0 z:4
س s:0 ش sh:0 s:5 ص S:0 s:2 ض z:2 d:6 ط t:2 T:3 ظ z:3 ع a:1 -:2 aa:2 i:3 e:3 u:3 o:5 غ gh:0 g:4 ف f:0 ph:2 ق q:0 k:3 ک k:0 c:4 گ g:0 ل l:0 م m:0 ن n:0 ں n:0 N:0 -:4
و o:0 w:0 v:0 oo:0 uu:0 u:1 au:1 ou:2 ہ h:0 a:3 -:5 e:6 ھ h:0 -:5 ء -:1 y:4 ئ i:0 -:1 y:1 e:2 ؤ o:0 u:1 w:2 v:3 ی i:0 ee:0 ii:0 y:0 e:1 ai:1 ei:2 ے e:0 ai:0 ay:1 ae:2 y:4''')
UR_NOVOWEL = 'اآںےء'
UR_RULES = '''aa آ|ا|ا A آ|ا|ا ai ای|ی|ے au او|و|و ee ای|ی|ی ii ای|ی|ی oo او|و|و uu او|و|و ou او|و|و a ا||ا i ا||ی u ا||و o او|و|و e ای|ی|ے
bh بھ ph پھ Th ٹھ th تھ jh جھ chh چھ ch چ Dh ڈھ dh دھ kh کھ gh غ sh ش zh ژ b ب p پ t ت T ٹ j ج c ک h ہ H ح d د D ڈ r ر R ڑ z ز s س S ص f ف q ق k ک g گ l ل m م N ں n ن v و w و y ی x خ'''

# ---- Arabic ----
AR_VOWEL = 'a:0 i:0 u:0 e:0 -:1 o:1'; AR_END = '-:0 a:4 i:4 u:4 e:5'
AR = table('''
ا a:0 aa:0 A:0 i:3 u:3 e:3 o:4 -:6 أ a:0 u:1 o:2 e:3 i:4 -:5 إ i:0 e:0 -:4 a:6 آ aa:0 a:1 A:1 ء -:1 a:3 ئ -:1 i:2 e:2 y:3 a:3 ؤ -:1 o:1 u:1 w:3
ب b:0 p:2 ت t:0 ث th:0 s:4 t:5 ج j:0 g:1 ح H:0 h:0 خ kh:0 x:1 k:6 د d:0 ذ dh:0 th:2 z:3 d:5 ر r:0 ز z:0 س s:0 ش sh:0 ch:3 s:6 ص S:0 s:1 ض D:0 d:1 dh:3 ط T:0 t:1 ظ Z:0 z:2 dh:2 th:4
ع a:1 aa:1 -:2 e:4 i:4 u:4 o:4 غ gh:0 g:3 ف f:0 v:2 ph:2 ق q:0 k:2 g:5 ك k:0 c:4 ل l:0 -:8 م m:0 ن n:0 ه h:0 -:6 ة a:0 ah:0 at:1 e:2 eh:2 h:4 -:5
و w:0 u:0 oo:0 uu:0 ou:0 o:1 aw:1 v:3 ي y:0 i:0 ee:0 ii:0 e:1 ai:1 ay:1 ei:1 ى a:0 aa:0 e:5 ً n:0 an:2 -:3''')
AR_NOVOWEL = 'اأإآىةًء'
AR_RULES = '''aa آ|ا|ا A آ|ا|ا ee إي|ي|ي ii إي|ي|ي oo أو|و|و uu أو|و|و ou أو|و|و ai أي|ي|ي ay أي|ي|ي a أ||ا i إ|ي|ي u أ|و|و o أ|و|و e إ||ي
th ث dh ذ sh ش kh خ gh غ ch تش ph ف b ب t ت T ط j ج g ج h ه H ح d د D ض r ر z ز Z ظ s س S ص f ف q ق k ك c ك l ل m م n ن w و y ي p ب v ف x كس'''

# ---- Russian (small letters; capitals are put back afterwards) ----
RU = table('''
а a:0 б b:0 в v:0 w:1 г g:0 v:9 д d:0 е e:0 ye:1 je:2 yo:2 o:9 ё yo:0 jo:1 io:3 o:3 e:3 ж zh:0 j:1 з z:0 s:9 и i:0 ee:2 y:9 й y:0 j:1 i:1 -:7 к k:0 c:4 л l:0 м m:0 н n:0 о o:0 a:12 п p:0 р r:0 с s:0 c:8 т t:0
у u:0 oo:3 ф f:0 ph:3 х kh:0 h:0 x:1 ц ts:0 c:1 tz:2 ч ch:0 sh:4 ш sh:0 щ shch:0 sch:1 shh:1 sh:3 ъ -:0 ы y:0 i:4 ui:5 ь -:1 j:6 э e:0 eh:2 ю yu:0 ju:1 iu:1 u:4 я ya:0 ja:1 ia:1 a:8''')
RU_RULES = '''shch щ sch щ sh ш ch ч zh ж kh х ts ц yu ю ju ю ya я ja я yo ё jo ё ye е je е ay ай ey ей iy ий oy ой uy уй yy ый y й|ы|ы e э|е|е
a а b б v в w в g г d д z з i и k к l л m м n н o о p п r р s с t т u у f ф h х c ц x кс q к j й'''

# ---- Korean: a syllable is taken apart into beginning, vowel and end; engine.h puts it together again ----
KO_L = [x.replace('_', ' ') for x in '''g:0_k:2 kk:0_gg:1_k:5 n:0 d:0_t:3 tt:0_dd:1_t:5_d:6 r:0_l:1 m:0 b:0_p:3 pp:0_bb:1_p:5 s:0_sh:1 ss:0_s:3 -:0 j:0_z:2_ch:5 jj:0_j:4 ch:0 k:0 t:0 p:0_f:1 h:0_-:9'''.split()]
KO_V = [x.replace('_', ' ') for x in '''a:0_ah:3 ae:0_e:2 ya:0 yae:0 eo:0_uh:2_u:3_o:4 e:0_ae:4 yeo:0_yo:3_yuh:3_you:4_yu:5 ye:0_e:3 o:0_oh:3 wa:0 wae:0_we:3 oe:0_we:1 yo:0 u:0_oo:1_woo:3 wo:0_weo:1 we:0 wi:0_ui:4 yu:0_you:2 eu:0_u:3 ui:0_eui:1_e:5 i:0_ee:1_yi:3'''.split()]
KO_T = [x.replace('_', ' ') for x in '''k:0_g:0_ng:5 k:0_kk:1 k:0_ks:1 n:0 nj:0_n:1 n:0_nh:0 t:0_d:0_n:6 l:0_r:1 lg:0_k:2_l:3 lm:0_m:2 lb:0_l:2_p:3 ls:0_l:2 lt:0_l:2 lp:0_p:2 lh:0_l:1 m:0 p:0_b:0_m:3 bs:0_ps:0_p:1 t:0_s:0_d:3_n:6 ss:0_t:0_s:1_d:3_n:6 ng:0 j:0_t:1 ch:0_t:1 k:0 t:0 p:0 h:0_t:2_-:2'''.split()]
assert (len(KO_L), len(KO_V), len(KO_T)) == (19, 21, 27)

# words that are missing in the lists or too rare in them
EXTRA = {'hi': 'भारत 3000 हिंदी 900 धन्यवाद 1500 नमस्ते 1500 श्रीलंका 300', 'ur': 'پاکستان 900 اردو 600 شکریہ 1500 سلام 900 خدا 900',
         'ar': 'العربية 60000 الإنجليزية 20000 السلام 90000', 'ko': '안녕하세요 5000 감사합니다 6000 한국어 900', 'ru': ''}

def rules(text):
    p = text.split(); out = []
    for typed, letters in zip(p[::2], p[1::2]):
        s = letters.split('|'); out.append((typed, *(s if len(s) == 3 else s * 3)))
    return sorted(out, key=lambda r: -len(r[0]))
