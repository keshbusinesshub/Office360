/* OFFICE 360: Excel functions the spreadsheet engine does not have, and two corrections.
   Added after the engine (editors/sdkjs/cell/sdk-all.js) by add_formulas in brand/build.py; the short names on the
   right are the engine's own (version 10.0.0), checked by the build and by tests/formulas.
   LET, LAMBDA, MAP, REDUCE, SCAN, BYROW, BYCOL, MAKEARRAY, ISOMITTED, GROUPBY, PIVOTBY, PERCENTOF, TRIMRANGE,
   VALUETOTEXT, ENCODEURL, FILTERXML, INFO, BAHTTEXT, DBCS, JIS, PHONETIC, EUROCONVERT; LOOKUP with ranges that do
   not start in the same row, FORECAST.ETS.CONFINT where the engine gave 0 (an estimate, close to Excel's).
   Names inside LET and LAMBDA are kept as in Excel files: _xlpm.x, _xlop.y (may be left out), _xleta.SUM. */
(function () {
    'use strict';
    var X = window.AscCommonExcel, T = X.bk, E = X.gD, Num = X.xba, EngineStr = X.qea, Bool = X.vYa, Err = X.Ry, Area = X.jUb, Area3 = X.Edb,
        Empty = X.dpb, Name = X.pUd, Arr = X.Fdb, Fn = X.uYa, Unknown = X.iuj, Parser = X.GF, Args = window.Asc.Pna, groups = X.aha, FUNCS = X.Gdb;
    var tNum = T.$a, tStr = T.kg, tBool = T.cg, tErr = T.error, tEmpty = T.empty, tCell = T.qd, tCell3 = T.oe, tArea = T.Bc, tArea3 = T.qc,
        tArr = T.yb, tName = T.name, tName3 = T.TG, tFunc = T.So, tOper = T.operator, tOn = T.DKb, tOff = T.CKb;
    var LAM = 'o360lambda', OMIT = { type: 'o360omit' }, MAXDEPTH = 900, depth = 0;
    function Str(t) { var v = new EngineStr(''); v.value = String(t); v.ra = plainText; return v; }     // the engine's own reads "" as one quote
    function plainText() { return this.value; }
    function err(n) { return new Err(E[{ name: 'Xla', value: 'Mb', num: 'Gd', ref: 'wr', na: 'zg', div: 'nq', calc: 'RQa' }[n]]); }
    function isErr(v) { return !!v && v.type === tErr; }

    /* ---------- values ---------- */
    function isArea(v) { return v.type === tArea || v.type === tArea3; }
    function multi(v) { return !!v && (isArea(v) || v.type === tArr); }
    function one(v) {                                                  // one plain value
        if (!v || v === OMIT) return new Empty();
        if (v.type === LAM) return err('calc');
        if (v.type === tCell || v.type === tCell3) v = v.ra();
        else if (isArea(v)) v = v.po(0, 0) || new Empty();
        else if (v.type === tArr) v = v.Lc(0, 0) || new Empty();
        return !v ? new Empty() : v.type === tCell || v.type === tCell3 ? one(v) : v;
    }
    function lastUsed(v, d) {                                           // whole columns: stop after the last filled cell
        var r = -1, c = -1;
        v.Ui().DG(function (cell) { r = Math.max(r, cell.Tb - d.Ta.r1); c = Math.max(c, cell.ic - d.Ta.ka); });
        return { Fa: Math.min(d.Fa, r + 1) || 1, La: Math.min(d.La, c + 1) || 1 };
    }
    function size(v) { return isArea(v) ? (v.pj() || { Fa: v.Ta.r2 - v.Ta.r1 + 1, La: v.Ta.sa - v.Ta.ka + 1, Ta: v.Ta }) : v.type === tArr ? v.pj() : { Fa: 1, La: 1 }; }
    function matrix(v) {                                                // rows of plain values
        var out = [], d, i, j, row, x;
        if (!multi(v)) return [[one(v)]];
        d = size(v);
        if (isArea(v) && d.Fa * d.La > 100000) { x = lastUsed(v, d); d = { Fa: x.Fa, La: x.La }; }
        for (i = 0; i < d.Fa; i++) { out.push(row = []); for (j = 0; j < d.La; j++) { x = isArea(v) ? v.po(i, j) : v.Lc(i, j); row.push(x ? one(x) : new Empty()); } }
        return out;
    }
    function array(rows) {
        if (rows.length === 1 && rows[0].length === 1) return rows[0][0];
        return rawArray(rows);
    }
    function rawArray(rows) { var a = new Arr(); rows.forEach(function (r) { a.Xr(); r.forEach(function (x) { a.addElement(x); }); }); return a; }
    function column(list) { return rawArray(list.map(function (x) { return [x]; })); }
    function fresh(v) { return v && v.type === tArr ? rawArray(matrix(v)) : v; }     // the engine changes arrays it gets
    function num(v) { v = one(v).wb(); return isErr(v) ? v : v.value; }
    function text(v) { v = one(v).Dm(); return isErr(v) ? v : v.ra(); }
    function bool(v) { v = one(v); if (isErr(v)) return v; if (v.type === tEmpty) return false; v = v.lx(); return isErr(v) ? v : v.value; }
    function given(a, i) { return a[i] && a[i] !== OMIT && a[i].type !== tEmpty; }
    function each(v, fn) { return multi(v) ? array(matrix(v).map(function (r) { return r.map(fn); })) : fn(one(v)); }
    function rangeOf(v, r1, c1, r2, c2) {                               // part of an area, still a reference
        var b = size(v).Ta, r = new window.Asc.Range(b.ka + c1, b.r1 + r1, b.ka + c2, b.r1 + r2), n, ws = v.type === tArea ? v.ws : v.pM;
        X.Mo(false, function () { n = r.ge(); });
        if (n.indexOf(':') < 0) n += ':' + n;
        return v.type === tArea ? new Area(n, ws) : new Area3(n, ws, ws);
    }

    /* ---------- the formula as a tree (tokens by place, so moved references stay right) ---------- */
    function build(gf) {
        var st = [], i, t, n, a, node;
        for (i = 0; i < gf.length; i++) {
            t = gf[i];
            if (typeof t === 'number' || !t || t.name === '(' || t.type === tOn || t.type === tOff) continue;
            if (t.type === tFunc || t.type === tOper) {
                n = typeof gf[i - 1] === 'number' ? Math.abs(gf[i - 1]) : t.c3;
                if (st.length < n) return null;
                a = n ? st.splice(st.length - n, n) : [];
                node = { i: i, a: a, f: t.type === tFunc ? t.name : null, special: !!t.o360 || t instanceof Unknown };
                node.pure = !node.special && !/^RAND/.test(t.name || '') && a.every(function (x) { return x.pure; });
            } else node = { i: i, pure: !(t.type === tName && /^_xl(pm|op|eta)\./.test(t.value)) };
            st.push(node);
        }
        return st.length === 1 ? st[0] : null;
    }
    function has(gf, all) { for (var i = 0; i < gf.length; i++) { var t = gf[i]; if (t && t.type === tFunc && (t.o360 || (all && t instanceof Unknown))) return true; } return false; }
    function defined_(pf, n) { return pf.ws && pf.ws.Aa ? pf.ws.Aa.dX(n, pf.ws.cc()) : null; }
    function info(pf) {
        if (pf.o360gf !== pf.gf || pf.o360n !== pf.gf.length) {
            pf.o360gf = pf.gf; pf.o360n = pf.gf.length; pf.o360 = null;
            if (has(pf.gf) || (pf.xjb && pf.gf.some(function (t) { return t instanceof Unknown && (/^_xlpm\./i.test(t.name) || defined_(pf, t.name)); }))) {
                pf.o360 = build(pf.gf);
                if (pf.o360 && !(FUNCS[pf.xjb])) pf.xjb = null;
            }
        }
        return pf.o360;
    }

    /* ---------- names: typed x becomes _xlpm.x, SUM without brackets becomes _xleta.SUM ---------- */
    var TAKES = { MAP: 1, REDUCE: 1, SCAN: 1, BYROW: 1, BYCOL: 1, MAKEARRAY: 1, GROUPBY: 1, PIVOTBY: 1 };
    function bare(n) { return n.replace(/^_xl(pm|op)\./i, ''); }
    function rename(pf, node, scope, helper) {
        var t = pf.gf[node.i], n, i, s = scope, k, last;
        if (!node.a) {
            if (t.type !== tName || /^_xleta\./i.test(t.value)) return;
            n = bare(t.value); k = n.toLowerCase();
            if (k in scope) t.value = '_xlpm.' + scope[k];
            else if (helper && FUNCS[n.toUpperCase()] && !defined_(pf, n)) t.value = '_xleta.' + n.toUpperCase();
            return;
        }
        if (t instanceof Unknown) { k = bare(t.name).toLowerCase(); if (k in scope) { t.name = '_xlpm.' + scope[k]; t.pk = t.Wnd = null; } }
        if (node.f === 'LET' || node.f === 'LAMBDA') {
            last = node.a.length - 1; s = Object.create(scope);
            for (i = 0; i < last; i++) {
                t = pf.gf[node.a[i].i];
                if (!node.a[i].a && t.type === tName) {
                    n = bare(t.value);
                    t.value = (/^_xlop\./i.test(t.value) && node.f === 'LAMBDA' ? '_xlop.' : '_xlpm.') + n;
                    if (node.f === 'LET') { rename(pf, node.a[++i], s, true); s = Object.create(s); }
                    s[n.toLowerCase()] = n;
                } else rename(pf, node.a[i], s, false);
            }
            rename(pf, node.a[last], s, false);
            return;
        }
        for (i = 0; i < node.a.length; i++) rename(pf, node.a[i], scope, !!TAKES[node.f] || node.f === 'O360CALL' || t instanceof Unknown || (helper && (node.f === 'HSTACK' || node.f === 'VSTACK')));
    }
    /* LAMBDA(..)(3) is not in the engine's grammar: read it as O360CALL(LAMBDA(..),3), written back as it was */
    function rewrite(s, sep) {
        var guard = 0, mask, i, p, q, d, m, inner;
        function strings(t) { var o = [], c = '', j; for (j = 0; j < t.length; j++) { if (c) { o.push(1); if (t[j] === c) c = ''; } else if (t[j] === '"' || t[j] === "'") { c = t[j]; o.push(1); } else o.push(0); } return o; }
        if (/LAMBDA\s*\(/i.test(s)) { mask = strings(s); s = s.replace(/([(,;]\s*)\[([^\[\]"',;:!]+)\](?=\s*[,;])/g, function (all, a, n, at) { return mask[at] ? all : a + '_xlop.' + n; }); }
        while (guard++ < 50) {
            mask = strings(s); i = -1;
            do i = s.indexOf(')(', i + 1); while (i >= 0 && mask[i]);
            if (i < 0) break;
            for (p = i - 1, d = 1; p >= 0; p--) if (!mask[p]) { if (s[p] === ')') d++; else if (s[p] === '(' && !--d) break; }
            for (q = i + 2, d = 1; q < s.length; q++) if (!mask[q]) { if (s[q] === '(') d++; else if (s[q] === ')' && !--d) break; }
            if (p < 0 || q >= s.length) break;
            m = /[\w.\u0080-\uffff]*$/.exec(s.slice(0, p))[0]; p -= m.length; inner = s.slice(i + 2, q);
            s = s.slice(0, p) + 'O360CALL(' + s.slice(p, i + 1) + (inner.trim() ? sep + inner : '') + ')' + s.slice(q + 1);
        }
        return s;
    }
    var parse0 = Parser.prototype.parse;
    Parser.prototype.parse = function (local, digit, res, ignore) {
        var t = this.Wj, s, ok, node;
        if (this.ica || typeof t !== 'string' || !/[)\]]/.test(t)) return parse0.apply(this, arguments);
        if (!ignore && (t.indexOf(')(') > 0 || /LAMBDA/i.test(t))) { s = rewrite(t, local ? window.AscCommon.Gaa.D$ : ','); if (s !== t) this.Wj = s; }
        ok = parse0.apply(this, arguments);
        if (!ok) { if (s && s !== t) this.Wj = t; return ok; }
        if (has(this.gf, true)) {
            node = build(this.gf);
            if (node) {
                rename(this, node, {}, false);
                this.o360gf = null;
                if (this.gf.some(function (x) { return x instanceof Unknown; }) ? this.gf.every(function (x) { return !(x instanceof Unknown) || /^_xlpm\./.test(x.name); }) : false) this.xjb = null;
                if (!ignore && has(this.gf) && !(res && ((res.Uob && res.Uob.length) || (res.kjd && res.kjd.length)))) this.Wj = this.pJ(true);
            }
        }
        return ok;
    };
    function shown(n) { return /^_xlop\./.test(n) ? '[' + n.slice(6) + ']' : n.replace(/^_xl(pm|eta)\./, ''); }
    var nameLocal = Name.prototype.toLocaleString;
    Name.prototype.toLocaleString = function () { return /^_xl(pm|op|eta)\./.test(this.value) ? shown(this.value) : nameLocal.apply(this, arguments); };
    Unknown.prototype.Brc = function (a, from, n, names, x) { var me = this; return Fn.prototype.Brc.call({ toString: function () { return shown(me.toString()); } }, a, from, n, names, x); };

    /* ---------- calculation ---------- */
    function run(ctx, toks) { var f = new Parser('', null, ctx.pf.ws); f.gf = toks; f.ica = true; return f.Uh(ctx.who, ctx.box, undefined, undefined, undefined, undefined, true) || err('value'); }
    function token(ctx, i) { var t = ctx.gf[i]; return ctx.off && t && t.type !== undefined ? ctx.pf.J5i(t, ctx.off) : t; }
    function flat(ctx, node, out) {
        var t = ctx.gf[node.i];
        if (!node.a) out.push(token(ctx, node.i));
        else { node.a.forEach(function (x) { flat(ctx, x, out); }); if (t.type === tFunc) out.push(node.a.length); out.push(t); }
        return out;
    }
    function find(env, k) { for (; env; env = env.up) if (k in env.v) return env.v[k]; }
    function lambda(params, body, env, ctx) { return { type: LAM, params: params, body: body, env: env, ctx: ctx }; }
    function builtin(n) { var c = FUNCS[n]; return c ? { type: LAM, fn: c.prototype, name: n } : null; }
    function call(ctx, f, args) {
        var e, i, p, r;
        if (isErr(f)) return f;
        if (!f || f.type !== LAM) return err('value');
        if (f.fn) return apply(ctx, f.fn, f.name === 'PERCENTOF' ? args.slice(0, 2) : args.slice(0, 1));
        if (args.length > f.params.length) return err('value');
        e = { up: f.env, v: {} };
        for (i = 0; i < f.params.length; i++) {
            p = f.params[i]; r = args[i];
            if (i >= args.length) { if (!p.opt) return err('value'); r = OMIT; }
            e.v[p.n] = r;
        }
        if (++depth > MAXDEPTH) { depth--; return err('num'); }
        try { return ev(f.ctx, f.body, e); } finally { depth--; }
    }
    function apply(ctx, fn, args) {
        if (fn.o360) return fn.o360(ctx, args) || err('value');
        return run(ctx, args.map(function (v) { return v === OMIT ? new Empty() : v.type === LAM ? err('calc') : fresh(v); }).concat([args.length, fn]));
    }
    function ev(ctx, node, env) {
        var t = ctx.gf[node.i], a = node.a, v, i, k, e, n, d;
        if (node.pure) {
            if (!a) v = t.type === tEmpty && t instanceof Empty ? OMIT : token(ctx, node.i);
            else if (node.ctx === ctx) v = node.value;
            if (!v || v.type === tName || v.type === tName3 || (v !== OMIT && !a)) {
                if (!a && v && v.type !== tName && v.type !== tName3 && v.type !== T.table && v.type !== T.uca) return v;
                if (!a && v && v.type === tName && (d = defined_(ctx.pf, v.value)) && d.Rw && d.Rw.gf && has(d.Rw.gf)) return evalFormula(d.Rw, ctx);
                v = run(ctx, flat(ctx, node, []));
                if (a) { node.ctx = ctx; node.value = v; }
            }
            return a ? fresh(v) : v;
        }
        if (!a) {
            if (/^_xleta\./.test(t.value)) return builtin(t.value.slice(7)) || err('name');
            v = find(env, bare(t.value).toLowerCase());
            return v === undefined ? err('name') : v;
        }
        if (t instanceof Unknown) {
            k = bare(t.name).toLowerCase(); v = find(env, k);
            if (v === undefined) { d = defined_(ctx.pf, t.name); v = d && d.Rw && d.Rw.gf ? evalFormula(d.Rw, ctx) : err('name'); }
            return call(ctx, v, a.map(function (x) { return ev(ctx, x, env); }));
        }
        switch (node.f) {
            case 'LET':
                if (!(a.length % 2)) return err('value');
                for (i = 0; i < a.length - 1; i += 2) {
                    n = ctx.gf[a[i].i];
                    if (a[i].a || n.type !== tName) return err('value');
                    e = { up: env, v: {} }; e.v[bare(n.value).toLowerCase()] = ev(ctx, a[i + 1], env); env = e;
                }
                return ev(ctx, a[a.length - 1], env);
            case 'LAMBDA':
                e = [];
                for (i = 0; i < a.length - 1; i++) { n = ctx.gf[a[i].i]; if (a[i].a || n.type !== tName) return err('value'); e.push({ n: bare(n.value).toLowerCase(), opt: /^_xlop\./i.test(n.value) }); }
                return lambda(e, a[a.length - 1], env, ctx);
            case 'O360CALL': return call(ctx, ev(ctx, a[0], env), a.slice(1).map(function (x) { return ev(ctx, x, env); }));
            case 'ISOMITTED': return new Bool(ev(ctx, a[0], env) === OMIT);
            case 'IF':                                                  // only the chosen part, so that recursion can end
                v = ev(ctx, a[0], env);
                if (isErr(v)) return v;
                if (!multi(v)) { k = bool(v); return isErr(k) ? k : k ? (a[1] ? ev(ctx, a[1], env) : new Bool(true)) : a[2] ? ev(ctx, a[2], env) : new Bool(false); }
                return apply(ctx, t, [v].concat(a.slice(1).map(function (x) { return ev(ctx, x, env); })));
            case 'IFS':
                for (i = 0; i + 1 < a.length; i += 2) {
                    v = ev(ctx, a[i], env); if (isErr(v)) return v; if (multi(v)) break;
                    k = bool(v); if (isErr(k)) return k; if (k) return ev(ctx, a[i + 1], env);
                }
                if (i + 1 >= a.length) return err('na');
                break;
            case 'CHOOSE':
                v = ev(ctx, a[0], env);
                if (!multi(v)) { k = num(v); if (isErr(k)) return k; k = Math.floor(k); return k < 1 || k >= a.length ? err('value') : ev(ctx, a[k], env); }
        }
        return apply(ctx, t, a.map(function (x) { return ev(ctx, x, env); }));
    }
    function functions(ctx, node, env) {                                 // SUM, LAMBDA(..) or HSTACK(SUM,MAX)
        if (node.f === 'HSTACK' || node.f === 'VSTACK') return node.a.map(function (x) { return ev(ctx, x, env); });
        return [ev(ctx, node, env)];
    }
    function evalFormula(pf, from) { var n = info(pf) || build(pf.gf); return n ? ev({ pf: pf, gf: pf.gf, box: from.box, who: from.who, off: from.off }, n, null) : err('value'); }
    function finish(v) {
        if (!v || v === OMIT) return new Num(0);
        return v.type === LAM ? err('calc') : fresh(v);
    }
    var calc0 = Parser.prototype.Uh, array0 = Parser.prototype.DQg;
    Parser.prototype.Uh = function (who, box, off) {
        var node = info(this), gf, v, a = [].slice.call(arguments);
        if (!node) return calc0.apply(this, arguments);
        if (!box && this.parent && this.parent.AT) box = this.parent.AT(window.AscCommon.b1.v7b);
        a[1] = box; gf = this.gf;
        try { v = finish(ev({ pf: this, gf: gf, box: box || new window.Asc.Range(0, 0, 0, 0), who: who, off: off }, node, null)); } catch (e) { if (!(e instanceof RangeError)) throw e; v = err('num'); }
        a[2] = undefined; this.gf = [v];
        try { return calc0.apply(this, a); } finally { this.gf = gf; }
    };
    Parser.prototype.DQg = function (any) {                              // does the result need several cells?
        var v;
        if (this.bd || !info(this)) return array0.apply(this, arguments);
        if (any) return true;
        v = this.parent; this.parent = null;
        try { return multi(this.Uh(null, v && v.AT ? v.AT(window.AscCommon.b1.v7b) : undefined, undefined, undefined, undefined, undefined, true)); } finally { this.parent = v; }
    };

    /* ---------- registration ---------- */
    function def(group, name, min, max, fn, o) {
        var C = function () { }, p, list = groups[group] = groups[group] || [];
        p = C.prototype = Object.create(Fn.prototype);
        p.constructor = C; p.name = name; p.ld = min; p.Jd = max; p.pk = !(o && o.old); p.Tc = [Args.any]; p.sf = { '*': true }; p.Wi = X.$i.yb;
        if (o && o.any) p.Zm = { 0: 1, 1: 1, 2: 1, 3: 1 };
        p.o360 = fn; p.Ec = function (a, box, who, ws) { return finish(fn({ pf: { ws: ws }, gf: [], box: box, who: who }, a)); };
        if (name === 'O360CALL') {
            p.Arc = function (a, i, n) { return new Str(a[i] + Fn.prototype.Arc.call({ toString: function () { return ''; } }, a, i + 1, n - 1)); };
            p.Brc = function (a, i, n, names, x) { return new Str(a[i].toLocaleString(x) + Fn.prototype.Brc.call({ toString: function () { return ''; } }, a, i + 1, n - 1, null, x)); };
        }
        [list, groups.NotRealised || []].forEach(function (l) { for (var i = l.length - 1; i >= 0; i--) if (l[i].prototype.name === name) l.splice(i, 1); });
        if (name === 'O360CALL') { FUNCS[name] = C; return; }
        list.push(C); X.F3i(C);
    }
    function original(name) { for (var g in groups) for (var i = 0; i < groups[g].length; i++) if (groups[g][i].prototype.name === name && groups.NotRealised.indexOf(groups[g][i]) < 0) return groups[g][i].prototype; }

    /* functions that work with other functions get their arguments as a tree */
    var TREE = {};
    var ev0 = ev;
    ev = function (ctx, node, env) { return node.f && TREE[node.f] ? TREE[node.f](ctx, node.a, env) : ev0(ctx, node, env); };
    function tree(group, name, min, max, fn) { TREE[name] = fn; def(group, name, min, max, function () { return err('value'); }); }
    function cell(v) {                                                   // a result that must fit in one cell
        if (!v || v === OMIT) return new Num(0);
        if (v.type === LAM) return err('calc');
        if (multi(v)) { var d = size(v); if (d.Fa * d.La !== 1) return null; }
        return one(v);
    }
    function table(rows) { for (var i = 0; i < rows.length; i++) for (var j = 0; j < rows[i].length; j++) if (!rows[i][j]) return err('calc'); return array(rows); }

    def('Logical', 'LET', 3, 253, function () { return err('value'); });
    def('Logical', 'LAMBDA', 1, 253, function () { return err('calc'); });
    def('Logical', 'O360CALL', 1, 253, function () { return err('value'); });
    def('Logical', 'ISOMITTED', 1, 1, function (ctx, a) { return new Bool(a[0] === OMIT); });
    tree('Logical', 'MAP', 2, 253, function (ctx, a, env) {
        var f = ev(ctx, a[a.length - 1], env), src = a.slice(0, -1).map(function (x) { return ev(ctx, x, env); }), bad = src.concat(f).filter(isErr)[0], R = 0, C = 0, out = [], i, j;
        if (bad) return bad;
        src = src.map(matrix); src.forEach(function (m) { R = Math.max(R, m.length); C = Math.max(C, m[0].length); });
        for (i = 0; i < R; i++) { out.push([]); for (j = 0; j < C; j++) out[i].push(cell(call(ctx, f, src.map(function (m) { return m[i] && m[i][j] || err('na'); })))); }
        return table(out);
    });
    function fold(scan) {
        return function (ctx, a, env) {
            var acc = a.length === 3 ? ev(ctx, a[0], env) : OMIT, src = ev(ctx, a[a.length - 2], env), f = ev(ctx, a[a.length - 1], env), out = [], first = acc === OMIT, bad = [src, f].filter(isErr)[0];
            if (bad) return bad;
            matrix(src).forEach(function (r) {
                out.push(r.map(function (x) {
                    if (first) { first = false; acc = x; } else acc = call(ctx, f, [acc, x]);
                    if (scan) acc = cell(acc) || err('calc');
                    return acc;
                }));
            });
            return scan ? table(out) : acc;
        };
    }
    tree('Logical', 'REDUCE', 2, 3, fold(false));
    tree('Logical', 'SCAN', 2, 3, fold(true));
    function by(rows) {
        return function (ctx, a, env) {
            var v = ev(ctx, a[0], env), fs = functions(ctx, a[1], env), bad = [v].concat(fs).filter(isErr)[0], d, m, i, n, part, out = [];
            if (bad) return bad;
            if (v === OMIT || v.type === LAM) return err('value');
            m = multi(v) && !(isArea(v) && size(v).Fa * size(v).La <= 100000 && (v.type === tArea || v.pM === v.naa)) || !isArea(v) ? matrix(v) : null;
            d = m ? { Fa: m.length, La: m[0].length } : size(v); n = rows ? d.Fa : d.La;
            for (i = 0; i < n; i++) {
                part = m ? rawArray(rows ? [m[i]] : m.map(function (r) { return [r[i]]; })) : rows ? rangeOf(v, i, 0, i, d.La - 1) : rangeOf(v, 0, i, d.Fa - 1, i);
                out.push(fs.map(function (f) { return cell(call(ctx, f, [part])); }));
            }
            return table(rows ? out : fs.map(function (f, k) { return out.map(function (r) { return r[k]; }); }));
        };
    }
    tree('Logical', 'BYROW', 2, 2, by(true));
    tree('Logical', 'BYCOL', 2, 2, by(false));
    tree('Logical', 'MAKEARRAY', 3, 3, function (ctx, a, env) {
        var r = num(ev(ctx, a[0], env)), c = num(ev(ctx, a[1], env)), f = ev(ctx, a[2], env), out = [], i, j;
        if (isErr(r)) return r; if (isErr(c)) return c;
        r = Math.floor(r); c = Math.floor(c);
        if (r < 1 || c < 1 || r > 1048576 || c > 16384) return err('value');
        for (i = 0; i < r; i++) { out.push([]); for (j = 0; j < c; j++) out[i].push(cell(call(ctx, f, [new Num(i + 1), new Num(j + 1)]))); }
        return table(out);
    });

    /* ---------- GROUPBY, PIVOTBY ---------- */
    function rank(v) { return v.type === tNum ? 0 : v.type === tStr ? 1 : v.type === tBool ? 2 : v.type === tErr ? 3 : 4; }
    function compare(a, b) {
        var d = rank(a) - rank(b);
        if (d) return d;
        return a.type === tStr ? window.AscCommon.xfa(a.value, b.value) : a.type === tEmpty ? 0 : a.value < b.value ? -1 : a.value > b.value ? 1 : 0;
    }
    function same(a, b) { return a.type === b.type && (a.type === tStr ? a.value.toLowerCase() === b.value.toLowerCase() : a.value === b.value); }
    function groupsOf(keys, idx, level, levels) {                        // tree of groups, first seen first
        var list = [];
        idx.forEach(function (r) {
            var k = keys[r][level], g = list.filter(function (x) { return same(x.k, k); })[0];
            if (!g) list.push(g = { k: k, rows: [] });
            g.rows.push(r);
        });
        if (level + 1 < levels) list.forEach(function (g) { g.sub = groupsOf(keys, g.rows, level + 1, levels); });
        return list;
    }
    function lines(keys, idx, depthArg, order, flatOrder, value) {      // [{keys, rows, total}] in the order Excel shows them
        var levels = keys[0].length, out = [], d = Math.abs(depthArg), top = depthArg < 0, subs = Math.min(d - 1, levels - 1);
        function sort(list, level) {
            list.sort(function (a, b) {
                for (var i = 0, s, c; i < order.length; i++) {
                    s = Math.abs(order[i]);
                    if (s <= levels) { if (level < 0) c = compare(a.keys[s - 1], b.keys[s - 1]); else if (s - 1 !== level) continue; else c = compare(a.k, b.k); }
                    else c = compare(value(a.rows, s - levels - 1), value(b.rows, s - levels - 1));
                    if (c) return order[i] < 0 ? -c : c;
                }
                if (level >= 0) return compare(a.k, b.k);
                for (i = 0; i < levels; i++) if ((c = compare(a.keys[i], b.keys[i]))) return c;
                return 0;
            });
        }
        function blank(p) { p = p.slice(); while (p.length < levels) p.push(new Str('')); return p; }
        function walk(list, path, level) {
            if (!flatOrder) sort(list, level);
            list.forEach(function (g) {
                var p = path.concat(g.k), sum = { keys: blank(p), rows: g.rows, total: true };
                if (!g.sub) return out.push({ keys: p, rows: g.rows });
                if (level < subs && top) out.push(sum);
                walk(g.sub, p, level + 1);
                if (level < subs && !top) out.push(sum);
            });
        }
        if (levels) walk(groupsOf(keys, idx, 0, levels), [], 0);
        if (flatOrder && levels) sort(out, -1);
        if (d && levels) out[top ? 'unshift' : 'push']({ keys: blank([new Str(subs > 0 || d > 1 ? 'Grand Total' : 'Total')]), rows: idx, total: true, grand: true });
        if (!levels) out.push({ keys: [], rows: idx, grand: true });
        return out;
    }
    function pivot(ctx, a, env, two) {
        var o = {}, names = two ? ['row', 'col', 'val', 'fn', 'head', 'rdepth', 'rsort', 'cdepth', 'csort', 'filter', 'rel'] : ['row', 'val', 'fn', 'head', 'rdepth', 'rsort', 'filter', 'flat'], bad, fs;
        names.forEach(function (n, i) { o[n] = a[i] ? n === 'fn' ? functions(ctx, a[i], env) : ev(ctx, a[i], env) : OMIT; });
        fs = o.fn; bad = names.map(function (n) { return n === 'fn' ? fs.filter(isErr)[0] : o[n]; }).filter(isErr)[0];
        if (bad) return bad;
        if (fs === OMIT || fs.some(function (f) { return f.type !== LAM; }) || o.val === OMIT) return err('value');
        function n(k, def) { var v = o[k] === OMIT || o[k] === undefined ? def : num(o[k]); return isErr(v) || v === null ? v : Math.trunc(v); }
        function order(k) { return !o[k] || o[k] === OMIT ? [] : [].concat.apply([], matrix(o[k])).map(num).filter(function (x) { return x; }); }
        var V = matrix(o.val), N = V.length, R = o.row === OMIT ? V.map(function () { return []; }) : matrix(o.row), C = !two || o.col === OMIT ? V.map(function () { return []; }) : matrix(o.col),
            h = n('head', null), rd = n('rdepth', 1), cd = n('cdepth', 1), rs = order('rsort'), cs = order('csort'), rel = n('rel', 0), F = o.filter === OMIT ? null : [].concat.apply([], matrix(o.filter)),
            idx = [], i, headed, specs = [], nr, nc, out = [], hr = [], hc = [], hv = [], S = function (t) { return new Str(t); };
        if (R.length !== N || C.length !== N) return err('value');
        nr = R[0].length; nc = C[0].length;
        if ([h, rd, cd, rel].some(isErr) || rs.concat(cs).some(isErr) || (h !== null && (h < 0 || h > 3)) || Math.abs(rd) > Math.max(nr, 1) || Math.abs(cd) > Math.max(nc, 1)) return err('value');
        if (rs.some(function (x) { return Math.abs(x) > nr + V[0].length * fs.length; }) || cs.some(function (x) { return Math.abs(x) > nc + V[0].length * fs.length; })) return err('value');
        headed = h === null ? N > 1 && V[0][0].type === tStr && V[1][0].type === tNum : h === 1 || h === 3;
        for (i = headed ? 1 : 0; i < N; i++) {
            if (F) { if (F.length !== N && F.length !== N - 1) return err('value'); bad = bool(F[F.length === N ? i : i - 1]); if (isErr(bad)) return bad; if (!bad) continue; }
            idx.push(i);
        }
        if (!idx.length) return err('value');
        V[0].forEach(function (x, v) { fs.forEach(function (f, k) { if (fs.length === 1 || V[0].length === 1 || (V[0].length === fs.length ? k === v : true)) specs.push({ v: v, f: f }); }); });
        function agg(rows, k, whole) {
            var s = specs[k], f = s.f, col = function (l) { return column(l.map(function (r) { return V[r][s.v]; })); }, r;
            if (!rows.length) return S('');
            r = cell(call(ctx, f, f.name === 'PERCENTOF' || (!f.fn && f.params.length > 1) ? [col(rows), col(whole)] : [col(rows)]));
            return r || err('calc');
        }
        function val(rows, k) { return agg(rows, Math.min(k, specs.length - 1), idx); }
        var rows = lines(R, idx, rd, rs, n('flat', 0) === 1, val), cols = nc ? lines(C, idx, cd, cs, false, val) : [{ keys: [], rows: idx, grand: true }];
        if (h === 2 || h === 3) {
            for (i = 0; i < nr; i++) hr.push(h === 2 ? S('Row Field ' + (i + 1)) : R[0][i]);
            for (i = 0; i < nc; i++) hc.push(h === 2 ? 'Column Field ' + (i + 1) : text(C[0][i]));
            hv = specs.map(function (s) { return h === 2 ? S('Value ' + (s.v + 1)) : V[0][s.v]; });
        }
        function line(label, fill) { var l = []; for (var j = 0; j < nr; j++) l.push(label ? label[j] : S('')); cols.forEach(function (c, ci) { specs.forEach(function (s, k) { l.push(fill(c, k, ci)); }); }); out.push(l); }
        if (hc.length) line(null, function (c, k, ci) { return S(!ci && !k ? hc.join(', ') : ''); });
        for (i = 0; i < nc; i++) (function (i) { line(null, function (c) { return c.keys[i]; }); })(i);
        if (fs.length > 1) line(null, function (c, k) { return S(specs[k].f.name || 'CUSTOM'); });
        if (hv.length) line(hr, function (c, k) { return hv[k]; });
        cols.forEach(function (c) { c.set = {}; c.rows.forEach(function (r) { c.set[r] = 1; }); });
        rows.forEach(function (r) {
            line(r.keys, function (c, k) {
                var part = c.grand ? r.rows : r.rows.filter(function (x) { return c.set[x]; });
                return agg(part, k, !two ? idx : rel === 1 ? r.rows : rel === 2 ? idx : c.rows);
            });
        });
        return array(out);
    }
    tree('LookupAndReference', 'GROUPBY', 3, 8, function (ctx, a, env) { return pivot(ctx, a, env, false); });
    tree('LookupAndReference', 'PIVOTBY', 4, 11, function (ctx, a, env) { return pivot(ctx, a, env, true); });
    def('Mathematic', 'PERCENTOF', 2, 2, function (ctx, a) {
        var s = num(apply(ctx, FUNCS.SUM.prototype, [a[0]])), t = num(apply(ctx, FUNCS.SUM.prototype, [a[1]]));
        return isErr(s) ? s : isErr(t) ? t : t ? new Num(s / t) : err('div');
    }, { any: true });

    /* ---------- the others ---------- */
    def('LookupAndReference', 'TRIMRANGE', 1, 3, function (ctx, a) {
        var v = a[0], tr = given(a, 1) ? num(a[1]) : 3, tc = given(a, 2) ? num(a[2]) : 3, d, r1 = Infinity, r2 = -1, c1 = Infinity, c2 = -1, m;
        if (isErr(tr)) return tr; if (isErr(tc)) return tc;
        if (tr < 0 || tr > 3 || tc < 0 || tc > 3) return err('value');
        if (!multi(v)) return v;
        d = size(v);
        function hit(r, c) { r1 = Math.min(r1, r); r2 = Math.max(r2, r); c1 = Math.min(c1, c); c2 = Math.max(c2, c); }
        if (isArea(v)) v.Ui().DG(function (q) { var x = v.po(q.Tb - d.Ta.r1, q.ic - d.Ta.ka); if (x && x.type !== tEmpty) hit(q.Tb - d.Ta.r1, q.ic - d.Ta.ka); });
        else { m = matrix(v); m.forEach(function (r, i) { r.forEach(function (x, j) { if (x.type !== tEmpty) hit(i, j); }); }); }
        if (r2 < 0) return err('ref');
        if (!(tr & 1)) r1 = 0; if (!(tr & 2)) r2 = d.Fa - 1; if (!(tc & 1)) c1 = 0; if (!(tc & 2)) c2 = d.La - 1;
        return isArea(v) ? rangeOf(v, r1, c1, r2, c2) : array(m.slice(r1, r2 + 1).map(function (r) { return r.slice(c1, c2 + 1); }));
    }, { any: true });
    def('TextAndData', 'VALUETOTEXT', 1, 2, function (ctx, a) {
        var f = given(a, 1) ? num(a[1]) : 0;
        if (isErr(f)) return f; f = Math.trunc(f);
        if (f !== 0 && f !== 1) return err('value');
        return each(a[0], function (x) { return new Str(isErr(x) ? x.value : f && x.type === tStr ? '"' + x.ra().replace(/"/g, '""') + '"' : text(x)); });
    });
    def('TextAndData', 'ENCODEURL', 1, 1, function (ctx, a) {
        return each(a[0], function (x) {
            var t = text(x);
            if (isErr(t)) return t;
            try { return new Str(encodeURIComponent(t).replace(/[!~*'()]/g, function (c) { return '%' + c.charCodeAt(0).toString(16).toUpperCase(); })); } catch (e) { return err('value'); }
        });
    });
    def('TextAndData', 'FILTERXML', 2, 2, function (ctx, a) {
        var xml = text(a[0]), path = text(a[1]), doc, r, x, out = [];
        if (isErr(xml)) return xml; if (isErr(path)) return path;
        if (typeof DOMParser === 'undefined') return err('value');
        try {
            doc = new DOMParser().parseFromString(xml, 'application/xml');
            if (doc.getElementsByTagName('parsererror').length) return err('value');
            r = doc.evaluate(path, doc, function (p) { return doc.documentElement.lookupNamespaceURI(p); }, 5, null);
            while ((x = r.iterateNext())) out.push(plain(x.textContent));
        } catch (e) { return err('value'); }
        return out.length ? out.length > 1 ? column(out) : out[0] : err('value');
    });
    function plain(t) {
        var s = t.trim(), p;
        if (/^(true|false)$/i.test(s)) return new Bool(/^true$/i.test(s));
        if (s && !isNaN(s)) return new Num(+s);
        p = s && /\d/.test(s) && window.AscCommon.YV.parse(s);
        return p ? new Num(p.value) : new Str(t);
    }
    def('Information', 'INFO', 1, 1, function (ctx, a) {
        var t = text(a[0]), k, wb = ctx.pf.ws && ctx.pf.ws.Aa;
        if (isErr(t)) return t;
        k = t.toLowerCase();
        if (k === 'numfile') return new Num(wb ? wb.V0 && wb.V0() || (wb.xe && wb.xe.length) || 1 : 1);
        k = { osversion: 'Windows (64-bit) NT 10.00', release: '16.0', system: 'pcdos', recalc: 'Automatic', origin: '$A:$A$1', directory: '' }[k];
        return k === undefined ? err('value') : new Str(k);
    }, { old: true });
    var TH = 'ศูนย์ หนึ่ง สอง สาม สี่ ห้า หก เจ็ด แปด เก้า'.split(' '), PL = ['', 'สิบ', 'ร้อย', 'พัน', 'หมื่น', 'แสน'];
    function thai(s, more) {
        var out = '', i, d, p;
        s = s.replace(/^0+/, '');
        if (s.length > 6) return thai(s.slice(0, -6)) + 'ล้าน' + thai(s.slice(-6), true);
        for (i = 0; i < s.length; i++) {
            d = +s[i]; p = s.length - 1 - i;
            if (d) out += p === 1 && d === 1 ? 'สิบ' : p === 1 && d === 2 ? 'ยี่สิบ' : !p && d === 1 && (s.length > 1 || more) ? 'เอ็ด' : TH[d] + PL[p];
        }
        return out;
    }
    def('TextAndData', 'BAHTTEXT', 1, 1, function (ctx, a) {
        return each(a[0], function (x) {
            var v = num(x), s, b, c;
            if (isErr(v)) return v;
            s = (Math.round((Math.abs(v) + 1e-9) * 100) / 100).toFixed(2).split('.'); b = thai(s[0]); c = thai(s[1]);
            return new Str((v < 0 && (b || c) ? 'ลบ' : '') + (b ? b + 'บาท' : c ? '' : 'ศูนย์บาท') + (c ? c + 'สตางค์' : 'ถ้วน'));
        });
    }, { old: true });
    function wide(ctx, a) { return each(a[0], function (x) { return isErr(x) ? x : new Str(x.Dm().value); }); }     // no change outside Japanese Windows, as in Excel
    def('TextAndData', 'DBCS', 1, 1, wide, { old: true });
    def('TextAndData', 'JIS', 1, 1, wide, { old: true });
    def('TextAndData', 'PHONETIC', 1, 1, function () { return err('na'); }, { old: true });                          // Excel here: no Japanese readings
    var EURO = { EUR: [1, 2], ATS: [13.7603, 2], BEF: [40.3399, 0], DEM: [1.95583, 2], ESP: [166.386, 0], FIM: [5.94573, 2], FRF: [6.55957, 2], GRD: [340.75, 0], IEP: [0.787564, 2], ITL: [1936.27, 0], LUF: [40.3399, 0], NLG: [2.20371, 2], PTE: [200.482, 0], SIT: [239.64, 2] };
    def('Financial', 'EUROCONVERT', 3, 5, function (ctx, a) {
        var v = num(a[0]), s = text(a[1]), t = text(a[2]), full = given(a, 3) ? bool(a[3]) : false, tri = given(a, 4) ? num(a[4]) : null, e, r;
        r = [v, s, t, full, tri].filter(isErr)[0];
        if (r) return r;
        s = EURO[String(s).toUpperCase()]; t = EURO[String(t).toUpperCase()];
        if (!s || !t || (tri !== null && tri < 3)) return err('value');
        if (s === t) return new Num(v);
        e = v / s[0]; if (tri !== null) e = +e.toFixed(Math.trunc(tri));
        r = e * t[0];
        return new Num(full ? r : +r.toFixed(t[1]));
    }, { old: true });

    /* ---------- corrections ---------- */
    (function () {                                                       // LOOKUP counted rows from the wrong place, and looked on the wrong sheet
        var L = original('LOOKUP'), M = original('MATCH'), old = L.Ec;
        L.Ec = function (a, box) {
            var v = a[0], r, d, e, k;
            if (a.length === 3 && isArea(a[1]) && isArea(a[2]) && !multi(v)) {
                d = size(a[1]); e = size(a[2]);
                if ((d.Fa === 1 || d.La === 1) && (e.Fa === 1 || e.La === 1) && d.Fa * d.La > 1) {
                    v = one(v); if (isErr(v)) return v;
                    r = M.Ec([v, a[1], new Num(1)], box); k = isErr(r) ? r : num(r);
                    if (isErr(k)) return k;
                    if (k > e.Fa * e.La) return err('na');
                    return one(a[2].po(e.La === 1 ? k - 1 : 0, e.La === 1 ? 0 : k - 1));
                }
            }
            return old.apply(this, arguments);
        };
        /* number to text: 15 digits as in Excel, not 17 */
        ['Dm', 'toLocaleString'].forEach(function (k) {
            var o = Num.prototype[k];
            Num.prototype[k] = function () { var v = this.value; return !arguments.length && typeof v === 'number' && isFinite(v) && v % 1 ? o.call(new Num(+v.toPrecision(15))) : o.apply(this, arguments); };
        });
        /* TEXTJOIN lost an empty first value, ARRAYTOTEXT wrote " for an empty text */
        original('TEXTJOIN').Ec = function (a) {
            var d = [].concat.apply([], matrix(a[0])).map(text), skip = a[1] === undefined || one(a[1]).type === tEmpty ? false : bool(a[1]), out = [], bad = d.filter(isErr)[0], i, s, n;
            if (bad) return bad; if (isErr(skip)) return skip;
            for (i = 2; i < a.length && !bad; i++) matrix(a[i]).forEach(function (r) { r.forEach(function (x) { var t = isErr(x) ? x : text(x); if (isErr(t)) bad = bad || t; else if (t !== '' || !skip) out.push(t); }); });
            if (bad) return bad;
            for (s = '', n = 0; n < out.length; n++) s += (n ? d[(n - 1) % d.length] : '') + out[n];
            return s.length > 32767 ? err('calc') : new Str(s);
        };
        original('ARRAYTOTEXT').Ec = function (a) {
            var f = given(a, 1) ? num(a[1]) : 0, m;
            if (isErr(f)) return f; f = Math.trunc(f);
            if (f !== 0 && f !== 1) return err('value');
            if (!multi(a[0]) && isErr(one(a[0]))) return one(a[0]);
            m = matrix(a[0]).map(function (r) { return r.map(function (x) { return isErr(x) ? x.value : f && x.type === tStr ? '"' + x.ra().replace(/"/g, '""') + '"' : text(x); }).join(f ? ',' : ', '); });
            return new Str(f ? '{' + m.join(';') + '}' : m.join(', '));
        };
        (groups.Engineering || []).forEach(function (c) {
            var p = c.prototype, o = p.Ec;
            if (!/^IM/.test(p.name)) return;
            p.Ec = function () {
                var r = o.apply(this, arguments);
                return each(r, function (x) { return x.type === tStr ? new Str(x.value.replace(/\d+\.\d+(e[+-]?\d+)?/gi, function (n) { return String(+(+n).toPrecision(15)).replace('e', 'E'); })) : x; });
            };
        });
        /* FORECAST.ETS.CONFINT gave 0 although the forecast has an error */
        var CI = original('FORECAST.ETS.CONFINT'), ST = original('FORECAST.ETS.STAT'), ci = CI.Ec;
        CI.Ec = function (a, box) {
            var r = ci.apply(this, arguments), c, q, z, h, t, sum = 1, j, k = [].slice.call(arguments);
            if (r.type !== tNum || r.value) return r;
            q = [1, 2, 3, 7, 8].map(function (n) { k[0] = [a[1], a[2], new Num(n)].concat(a.slice(4).filter(Boolean)); return num(ST.Ec.apply(ST, k)); });
            if (q.some(isErr) || !q[3]) return r;
            c = given(a, 3) ? num(a[3]) : 0.95; h = num(a[0]); t = matrix(a[2]).map(function (x) { return num(x[0]); }); if (matrix(a[2]).length === 1) t = matrix(a[2])[0].map(num);
            if (isErr(h) || t.some(isErr) || !(c > 0 && c < 1)) return r;
            h = Math.max(1, Math.round((h - Math.max.apply(null, t)) / (q[4] || 1)));
            for (j = 1; j < h; j++) sum += Math.pow(q[0] * (1 + q[1] * j), 2);
            z = num(original('NORM.S.INV').Ec([new Num((1 + c) / 2)], box));
            return isErr(z) ? r : new Num(z * q[3] * Math.sqrt(sum));
        };
    })();
})();
