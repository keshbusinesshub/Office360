/* reads lines "si|ta|hi|ur|ar|ko|ru|ja <typed> [expected|also right]" (UTF-8) and prints the suggestions */
#include <stdio.h>
#include "engine.h"
static unsigned char *rd(const char *f, int *n) { FILE *h = fopen(f, "rb"); unsigned char *b = malloc(24 << 20); *n = fread(b, 1, 24 << 20, h); fclose(h); return b; }
int main(int ac, char **av) {
    char line[900]; LARGE_INTEGER a, b, q; double worst = 0; int ok = 0, all = 0, five = 0;
    int g; for (g = 1; g < NLANG; g++) { char f[60]; sprintf(f, "typing/data/%s.bin", CODE[g]); DATA[g] = rd(f, &DSIZE[g]); } engine_init(); QueryPerformanceFrequency(&q);
    while (fgets(line, 900, stdin)) {
        char l[9], in[99], want[400] = ""; Cand c[8]; int n, i, hit = -1; double ms;
        if (sscanf(line, "%8s %98s %399s", l, in, want) < 2 || l[0] == '#') continue;
        { char *q2 = strchr(in, '+'); jaBefore = 0; if (q2) { *q2 = 0; suggest(JA, in, c, 8); jaBefore = ja_te(c[0].w); memmove(in, q2 + 1, strlen(q2 + 1) + 1); } }      /* tabete+mimasu: two words, a space between */
        QueryPerformanceCounter(&a); for (g = NLANG - 1; g > 1 && strcmp(CODE[g], l); g--); n = suggest(g, in, c, g == JA ? 8 : 5); QueryPerformanceCounter(&b);
        ms = (b.QuadPart - a.QuadPart) * 1000.0 / q.QuadPart; if (ms > worst) worst = ms;
        printf("%-16s", in);
        for (i = 0; i < n; i++) { char u[300]; WideCharToMultiByte(CP_UTF8, 0, c[i].w, -1, u, 300, 0, 0); if (hit < 0) { char *p = strstr(want, u); int k = strlen(u); while (p && !((p == want || p[-1] == '|') && (!p[k] || p[k] == '|'))) p = strstr(p + 1, u); if (p) hit = i; } printf(" %s(%d)", u, c[i].score); }
        if (want[0]) { all++; ok += hit == 0; five += hit >= 0; if (hit) printf("   <-- want %s", want); }
        puts("");
    }
    printf("first: %d/%d  in five: %d/%d  slowest %.1f ms\n", ok, all, five, all, worst); return 0;
}
