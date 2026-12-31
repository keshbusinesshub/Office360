/* OFFICE 360: =kesh() and Enter puts the products and services of KESH BUSINESS HUB into the file (added 2026-12-31),
   like =rand() in Microsoft Word. The text is in DATA below, so it works without internet.
   Word: the article takes the place of the line. PowerPoint: five slides after this one. Excel: a table on this sheet
   when the sheet is empty, otherwise on a new sheet, so nothing of the user is overwritten. One Undo takes it away.
   Put into the pages of documents, sheets and slides by add_kesh_article in brand/build.py. */
(function () {
    var PLAY = 'https://play.google.com/store/apps/details?id=com.keshbusinesshub.';
    var DATA = {
        name: 'KESH BUSINESS HUB', tag: 'AI, working quietly inside your business.',
        intro: 'KESH BUSINESS HUB builds software that takes over repetitive work. We design custom AI solutions for businesses worldwide, and we make and run our own products, from office software and browser extensions to a point of sale. OFFICE 360, the program you are using now, is one of them.',
        // each colour: [dark, for letters; soft, behind titles; light, behind text]
        colors: [['1B529F', 'CFE0F8', 'F3F7FE'], ['0A6762', 'C5E8E5', 'F0FAF9'], ['276B2B', 'CDE9CF', 'F2FAF3'], ['85500A', 'FFE6B8', 'FFFAEF'],
                 ['A83A0A', 'FCD5C2', 'FEF5F0'], ['9C2242', 'F8D0DA', 'FDF3F6'], ['6B378B', 'E5D3F1', 'F9F4FC'], ['3A46A0', 'D3D8F6', 'F4F5FD']],
        services: { title: 'Our services', note: 'Every solution is built around your business, your tools and the way you already work.', rows: [
            ['AI chatbots and WhatsApp agents', 'Answer customers day and night on WhatsApp, your website or social media. They handle questions, prices and bookings, and pass serious buyers to your team.'],
            ['AI voice and call agents', 'Answer calls on a real phone number in a natural voice, book meetings and send callers to the right place. Callers are always told that they are speaking to an AI.'],
            ['Business automation', 'Connects your apps, so customer records, sheets, payments and email update without copying and pasting.'],
            ['AI document and data tools', 'Read and summarize PDFs and other files, turn them into clean records, and let you search your own documents.'],
            ['SaaS application development', 'Takes your idea to a working web application, with accounts, billing and dashboards.'],
            ['AI consulting', 'Shows where AI can help your business most, and gives you a clear plan with realistic costs.'],
            ['AI training for teams', 'Practical workshops for staff and managers, at your office or online.'],
            ['SEO and AEO content automation', 'Researches, writes and publishes articles for your blog, made for Google search and for AI answers.']] },
        products: 'Our products',
        groups: [
            { title: 'For business', color: 4, head: 'Product', rows: [
                ['Agent Kesh', 'A WhatsApp sales agent that knows your catalogue, answers in Sinhala, Singlish, Tamil or English, and writes down the order.', 'agentkesh.com', 'https://agentkesh.com'],
                ['Kesh POS', 'A point of sale for shops, caf\u00e9s and restaurants, with barcode scanning, customer credit, cashier shifts and sales reports.', 'keshpos.com', 'https://keshpos.com'],
                ['Kesh Lead Tracker', 'A phone app that shows who to follow up today and opens WhatsApp with the message ready to send.', 'Google Play', PLAY + 'leadtracker']] },
            { title: 'For work and study', color: 0, head: 'Product', rows: [
                ['OFFICE 360', 'A free office suite for Windows: documents, sheets, slides and PDF. It works without internet and never uploads your documents.', 'office.keshbusinesshub.com', 'https://office.keshbusinesshub.com'],
                ['Joblio', 'Matches your resume to a job, writes cover letters and shows which countries may suit your background.', 'thejoblio.com', 'https://thejoblio.com'],
                ['Kesh Education', 'Online courses in cyber security, AI and digital skills, with certificates, in English and Sinhala.', 'keshedu.com', 'https://keshedu.com']] },
            { title: 'Free apps for Android', color: 2, head: 'App', note: 'These three apps work without internet, show no ads and need no account.', rows: [
                ['Kesh Office', 'Open, edit and create documents, sheets and slides.', 'Google Play', PLAY + 'office'],
                ['Kesh PDF Reader', 'Read, search, share and print PDF files.', 'Google Play', PLAY + 'pdfreader'],
                ['Kesh Doc Scanner', 'Turn paper into clean PDFs with your phone camera.', 'Google Play', PLAY + 'docscanner']] },
            { title: 'Browser extensions', color: 6, head: 'Extension', note: 'Both are free to install from the Chrome, Microsoft Edge and Firefox stores.', rows: [
                ['WA Extractor', 'Save your own WhatsApp Web contacts, group members and chats to Excel, CSV or vCard. Your chats and contacts stay on your computer.', 'waextractor.keshbusinesshub.com', 'https://waextractor.keshbusinesshub.com'],
                ['Fast Download Manager', 'See, pause, resume and organise your downloads in one tidy panel.', 'fdm.keshbusinesshub.com', 'https://fdm.keshbusinesshub.com']] }],
        steps: { title: 'How we work', colors: [1, 6, 5], rows: [
            ['Discover', 'A short call to understand your business and find the one task where AI will help most.'],
            ['Build', 'We build your solution, usually in one to two weeks, and show it to you working.'],
            ['Run and improve', 'It goes live. If you want, we keep it monitored, updated and improving.']] },
        contact: { title: 'Talk to us', note: 'Book a free 15-minute consultation. Tell us which task takes the most time in your business, and we will show you the best place to start.', colors: [4, 0, 2], rows: [
            ['Website', 'keshbusinesshub.com', 'https://keshbusinesshub.com'], ['Email', 'hello@keshbusinesshub.com', 'mailto:hello@keshbusinesshub.com'], ['Phone', '+1 484 460 8675', '']] }
    };

    /* The three functions below run inside the engine (callCommand): they see only Api and Asc.scope. They answer true when they did it. */
    function word() {
        var K = Asc.scope.kesh, doc = Api.GetDocument(), at = doc.GetCurrentParagraph(), i, all = [];
        if (!at || !/^\s*=kesh\s*\(\s*\)\s*$/i.test(at.GetText())) return false;
        var pos = -1; for (i = 0; i < doc.GetElementsCount(); i++) if (doc.GetElement(i).GetInternalId && doc.GetElement(i).GetInternalId() === at.GetInternalId()) pos = i;
        if (pos < 0) return false;                                       // inside a table, a header or a footnote: too narrow for the article
        function rgb(h) { return [0, 2, 4].map(function (x) { return parseInt(h.substr(x, 2), 16); }); }
        function add(e) { all.push(e); return e; }                       // put into the document at the end, all together
        function text(p, t, size, color, bold, link) {
            var c = rgb(color), r, h;
            if (link) { h = Api.CreateHyperlink(link, t, ''); p.AddElement(h); r = h.GetElement(0); } else r = p.AddText(t);
            r.SetFontFamily('Calibri'); r.SetFontSize(size * 2); r.SetColor(c[0], c[1], c[2], false); r.SetBold(!!bold); r.SetItalic(false); r.SetUnderline(!!link);
            return p;
        }
        function form(p, before, after, center) { p.SetSpacingBefore(before * 20, false); p.SetSpacingAfter(after * 20, false); p.SetSpacingLine(252, 'auto'); p.SetJc(center ? 'center' : 'left'); p.SetIndLeft(0); p.SetIndRight(0); p.SetIndFirstLine(0); return p; }
        function para(t, size, color, bold, before, after, style) { var p = Api.CreateParagraph(); if (style) p.SetStyle(doc.GetStyle(style)); form(p, before, after); if (style) p.SetKeepNext(true); return add(text(p, t, size, color, bold)); }
        function table(rows, cols, widths) {
            var t = Api.CreateTable(rows, cols), r, c, side = ['Top', 'Bottom', 'Left', 'Right', 'InsideH', 'InsideV'];
            t.SetWidth('percent', 100); t.SetTableLayout('fixed');
            side.forEach(function (s) { t['SetTableBorder' + s]('single', 12, 0, 255, 255, 255); });
            for (r = 0; r < rows; r++) for (c = 0; c < cols; c++) { t.GetCell(r, c).SetWidth('percent', widths[c]); t.GetCell(r, c).SetVerticalAlign('center'); }
            return add(t);
        }
        function cell(t, r, c, fill, parts, center, pad, next) {        // next: stays on one page with the row below
            var x = t.GetCell(r, c), f = rgb(fill), body = x.GetContent(); x.SetShd('clear', f[0], f[1], f[2], false);
            parts.forEach(function (a, n) { var p = n ? Api.CreateParagraph() : body.GetElement(0); if (n) body.Push(p); form(p, n ? 0 : pad, n === parts.length - 1 ? pad : 1, center); if (next) p.SetKeepNext(true); text(p, a[0], a[1], a[2], a[3], a[4]); });
        }
        function gap(s) { var p = Api.CreateParagraph(); p.SetSpacingBefore(0); p.SetSpacingAfter(0); p.SetSpacingLine(s * 20, 'exact'); add(p); }
        var INK = '1E2433', NAVY = '141E3C', C = K.colors, t;
        t = table(1, 1, [100]); cell(t, 0, 0, 'E3EDFB', [[K.name, 30, NAVY, true], [K.tag, 14, C[4][0], true]], true, 12); gap(2);
        t = table(1, 8, [12.5, 12.5, 12.5, 12.5, 12.5, 12.5, 12.5, 12.5]);
        for (i = 0; i < 8; i++) { var s = t.GetCell(0, i), f = rgb(C[i][1]), q = s.GetContent().GetElement(0); s.SetShd('clear', f[0], f[1], f[2], false); q.SetSpacingBefore(0); q.SetSpacingAfter(0); q.SetSpacingLine(120, 'exact'); }
        gap(8); para(K.intro, 11, '000000', false, 0, 6);
        para(K.services.title, 17, NAVY, true, 12, 4, 'Heading 1'); para(K.services.note, 11, '000000', false, 0, 6);
        t = table(K.services.rows.length, 2, [29.4, 70.6]);
        K.services.rows.forEach(function (x, n) { cell(t, n, 0, C[n][1], [[x[0], 11, C[n][0], true]], false, 2.5); cell(t, n, 1, C[n][2], [[x[1], 10.5, INK]], false, 2.5); }); gap(4);
        para(K.products, 17, NAVY, true, 12, 4, 'Heading 1');
        K.groups.forEach(function (g) {
            var c = C[g.color]; para(g.title, 13, c[0], true, 8, 4, 'Heading 2'); if (g.note) para(g.note, 11, '000000', false, 0, 6).SetKeepNext(true);
            t = table(g.rows.length + 1, 3, [18, 43, 39]);
            [g.head, 'What it is', 'Where to find it'].forEach(function (h, n) { cell(t, 0, n, c[1], [[h, 10.5, c[0], true]], false, 2.5, true); });
            g.rows.forEach(function (x, n) { var k = n < g.rows.length - 1; cell(t, n + 1, 0, c[2], [[x[0], 10.5, c[0], true]], false, 2.5, k); cell(t, n + 1, 1, c[2], [[x[1], 10.5, INK]], false, 2.5, k); cell(t, n + 1, 2, c[2], [[x[2], 10, c[0], false, x[3]]], false, 2.5, k); }); gap(4);
        });
        para(K.steps.title, 17, NAVY, true, 12, 4, 'Heading 1'); t = table(1, 3, [33.3, 33.4, 33.3]);
        K.steps.rows.forEach(function (x, n) { var c = C[K.steps.colors[n]]; cell(t, 0, n, c[1], [[String(n + 1), 24, c[0], true], [x[0], 13, c[0], true], [x[1], 10.5, INK]], true, 6); }); gap(4);
        para(K.contact.title, 17, NAVY, true, 12, 4, 'Heading 1'); para(K.contact.note, 11, '000000', false, 0, 6).SetKeepNext(true); t = table(1, 3, [33.3, 33.4, 33.3]);
        K.contact.rows.forEach(function (x, n) { var c = C[K.contact.colors[n]]; cell(t, 0, n, c[1], [[x[0], 10, c[0]], [x[1], 11, c[0], true, x[2]]], true, 7); });
        all.forEach(function (e, n) { doc.AddElement(pos + n, e); });
        at.SetText('');                                                  // the line itself stays, empty, below the article: typing goes on there
        return true;
    }

    function slide() {
        var K = Asc.scope.kesh, P = Api.GetPresentation(), from = P.GetCurrentSlide(), found = null, i;
        if (!from) return false;
        from.GetAllShapes().forEach(function (s) { var d = s.GetContent && s.GetContent(), p; if (d) for (i = 0; i < d.GetElementsCount(); i++) { p = d.GetElement(i); if (p.GetText && /^\s*=kesh\s*\(\s*\)\s*$/i.test(p.GetText())) found = p; } });
        if (!found) return false;
        var W = P.GetWidth(), H = P.GetHeight(), C = K.colors, INK = '1E2433', NAVY = '141E3C', next = from.GetSlideIndex(), wide = W / H > 1.5, m = W * .05;
        var u = Math.min(W / (wide ? 12192000 : 9144000), H / 6858000);      // letters grow and shrink with the slide
        function rgb(h) { return Api.CreateRGBColor(parseInt(h.substr(0, 2), 16), parseInt(h.substr(2, 2), 16), parseInt(h.substr(4, 2), 16)); }
        function page(back) { var s = Api.CreateSlide(); P.AddSlide(s, ++next); s.RemoveAllObjects(); s.SetBackground(Api.CreateSolidFill(rgb(back || 'FFFFFF'))); return s; }
        function box(s, x, y, w, h, fill, parts, how) {
            how = how || {}; var b = Api.CreateShape('rect', Math.round(w), Math.round(h), fill ? Api.CreateSolidFill(rgb(fill)) : Api.CreateNoFill(), Api.CreateStroke(0, Api.CreateNoFill())), d = b.GetContent();
            b.SetPosition(Math.round(x), Math.round(y)); b.SetVerticalTextAlign(how.v || 'top');
            parts.forEach(function (a, n) {
                var p = n ? Api.CreateParagraph() : d.GetElement(0), r = Api.CreateRun(); if (n) d.Push(p);
                r.AddText(a[0]); p.AddElement(r); p.SetJc(how.center ? 'center' : 'left'); p.SetSpacingBefore(0); p.SetSpacingAfter(n === parts.length - 1 ? 0 : 60);
                r.SetFontFamily('Calibri'); r.SetFontSize(Math.round(a[1] * 2 * u)); r.SetFill(Api.CreateSolidFill(rgb(a[2]))); r.SetBold(!!a[3]);
                if (a[4]) r.AddHyperlink(a[4], '');
            });
            s.AddObject(b); return b;
        }
        function title(s, t, note) { box(s, m, H * .05, W - 2 * m, H * .1, '', [[t, 30, NAVY, true]], { v: 'center' }); if (note) box(s, m, H * .145, W - 2 * m, H * .065, '', [[note, 14, INK]], { v: 'center' }); }
        function cards(s, list, cols, y, h) { var g = W * .012, w = (W - 2 * m - g * (cols - 1)) / cols, rows = Math.ceil(list.length / cols), e = (h - g * (rows - 1)) / rows; list.forEach(function (c, n) { box(s, m + (n % cols) * (w + g), y + Math.floor(n / cols) * (e + g), w, e, c.fill, c.parts, c.how); }); }
        var s = page('E3EDFB'), z = wide ? 16 : 12;                          // letters in the boxes
        for (i = 0; i < 8; i++) box(s, W / 8 * i, H * .94, W / 8, H * .06, C[i][1], [['', 8, INK]]);
        box(s, m, H * .24, W - 2 * m, H * .18, '', [[K.name, 54, NAVY, true]], { center: true, v: 'bottom' }); box(s, m, H * .43, W - 2 * m, H * .09, '', [[K.tag, 24, C[4][0], true]], { center: true, v: 'center' });
        box(s, W * .14, H * .56, W * .72, H * .26, '', [[K.intro, 18, INK]], { center: true });
        s = page(); title(s, K.services.title, K.services.note);
        cards(s, K.services.rows.map(function (x, n) { return { fill: C[n][1], parts: [[x[0], wide ? 17 : 13, C[n][0], true], [x[1], wide ? 14.5 : 11, INK]] }; }), 4, H * .23, H * .71);
        function product(g) { return g.rows.map(function (x) { var c = C[g.color]; return { fill: c[1], parts: [[x[0], wide ? 21 : 16, c[0], true], [x[1], z, INK], [x[2], wide ? 15 : 11, c[0], true, x[3]]] }; }); }
        function shelf(s, g, y, h, cols) { box(s, m, y, W - 2 * m, H * .06, '', [[g.title, 18, C[g.color][0], true]], { v: 'center' }); if (g.note) box(s, m, y + H * .055, W - 2 * m, H * .05, '', [[g.note, 13, INK]], { v: 'center' }); var o = H * (g.note ? .11 : .065); cards(s, product(g), cols, y + o, h - o); }
        s = page(); title(s, K.products); shelf(s, K.groups[0], H * .16, H * .38, 3); shelf(s, K.groups[1], H * .56, H * .38, 3);
        s = page(); title(s, K.products); shelf(s, K.groups[2], H * .16, H * .36, 3); shelf(s, K.groups[3], H * .55, H * .39, 2);
        s = page(); title(s, K.steps.title);
        cards(s, K.steps.rows.map(function (x, n) { var c = C[K.steps.colors[n]]; return { fill: c[1], how: { center: true, v: 'center' }, parts: [[String(n + 1), 36, c[0], true], [x[0], 20, c[0], true], [x[1], z + 1, INK]] }; }), 3, H * .17, H * .36);
        box(s, m, H * .57, W - 2 * m, H * .09, '', [[K.contact.title, 30, NAVY, true]], { v: 'center' }); box(s, m, H * .66, W - 2 * m, H * .1, '', [[K.contact.note, 15, INK]], { v: 'center' });
        cards(s, K.contact.rows.map(function (x, n) { var c = C[K.contact.colors[n]]; return { fill: c[1], how: { center: true, v: 'center' }, parts: [[x[0], 13, c[0]], [x[1], wide ? 18 : 15, c[0], true, x[2]]] }; }), 3, H * .78, H * .15);
        found.SetText('');
        // a slide that held only =kesh() is not needed any more
        var empty = from.GetAllDrawings().every(function (d) { if (d.GetClassType() !== 'shape') return false; var c = d.GetContent(); for (i = 0; i < c.GetElementsCount(); i++) if (!c.GetElement(i).GetText || c.GetElement(i).GetText().trim()) return false; return true; });
        if (empty) from.Delete();
        return true;
    }

    function cell() {
        var K = Asc.scope.kesh, S = Api.GetActiveSheet(), C = K.colors, INK = '1E2433', NAVY = '141E3C', u = S.GetUsedRange(), n, r = 1;
        if (u && (u.GetCellsCount ? u.GetCellsCount() : u.GetCount()) > 1 || u && String(u.GetValue() || '') !== '' || S.GetAllDrawings().length) {
            var has = {}; Api.GetSheets().forEach(function (x) { has[x.GetName().toLowerCase()] = 1; });
            for (n = 1; has[(K.name + (n > 1 ? ' ' + n : '')).toLowerCase()];) n++;
            Api.AddSheet(K.name + (n > 1 ? ' ' + n : '')); S = Api.GetActiveSheet();
        }
        function rgb(h) { return Api.CreateColorFromRGB(parseInt(h.substr(0, 2), 16), parseInt(h.substr(2, 2), 16), parseInt(h.substr(4, 2), 16)); }
        function put(a, t, size, color, bold, fill, link, center) {
            var c = S.GetRange(a), one = S.GetRange(a.split(':')[0]);
            if (a.indexOf(':') > 0) c.Merge(false);
            if (link) S.SetHyperlink(a.split(':')[0], link, '', '', t); else one.SetValue(/^[+=]/.test(t) ? "'" + t : t);
            c.SetFontName('Calibri'); c.SetFontSize(size); c.SetFontColor(rgb(color)); c.SetBold(!!bold); if (link) c.SetUnderline('single'); c.SetWrap(true); c.SetAlignVertical('center'); c.SetAlignHorizontal(center ? 'center' : 'left'); if (fill) c.SetFillColor(rgb(fill));
        }
        function high(h) { S.SetRowHeight(r - 1, h); r++; }
        function lines(t, chars) { return Math.ceil(t.length / chars) * 15 + 7; }
        function head(t, size, color) { high(10); put('A' + r + ':C' + r, t, size, color, true); high(size + 11); }
        S.SetColumnWidth(0, 29); S.SetColumnWidth(1, 64); S.SetColumnWidth(2, 32);      // fits the width of a printed page
        S.SetDisplayGridlines(false); S.SetPageOrientation('xlLandscape');
        put('A1:C1', K.name, 28, NAVY, true, 'E3EDFB', '', true); high(46); put('A2:C2', K.tag, 14, C[4][0], true, 'E3EDFB', '', true); high(28);
        put('A3:C3', K.intro, 11, INK); high(52);
        head(K.services.title, 16, NAVY); put('A' + r + ':C' + r, K.services.note, 11, INK); high(20);
        K.services.rows.forEach(function (x, k) { put('A' + r, x[0], 11, C[k][0], true, C[k][1]); put('B' + r + ':C' + r, x[1], 11, INK, false, C[k][2]); high(lines(x[1], 92)); });
        head(K.products, 16, NAVY);
        K.groups.forEach(function (g) {
            var c = C[g.color]; head(g.title, 13, c[0]); if (g.note) { put('A' + r + ':C' + r, g.note, 11, INK); high(20); }
            [g.head, 'What it is', 'Where to find it'].forEach(function (h, k) { put('ABC'[k] + r, h, 11, c[0], true, c[1]); }); high(20);
            g.rows.forEach(function (x) { put('A' + r, x[0], 11, c[0], true, c[2]); put('B' + r, x[1], 11, INK, false, c[2]); put('C' + r, x[2], 11, c[0], false, c[2], x[3]); high(lines(x[1], 62)); });
        });
        head(K.steps.title, 16, NAVY);
        K.steps.rows.forEach(function (x, k) { var c = C[K.steps.colors[k]]; put('A' + r, (k + 1) + '. ' + x[0], 11, c[0], true, c[1]); put('B' + r + ':C' + r, x[1], 11, INK, false, c[2]); high(22); });
        head(K.contact.title, 16, NAVY); put('A' + r + ':C' + r, K.contact.note, 11, INK); high(36);
        K.contact.rows.forEach(function (x, k) { var c = C[K.contact.colors[k]]; put('A' + r, x[0], 11, c[0], true, c[1]); put('B' + r + ':C' + r, x[1], 11, c[0], true, c[2], x[2]); high(22); });
        S.GetRange('A1').Select();
        return true;
    }

    var kind = { documenteditor: 'word', presentationeditor: 'slide', spreadsheeteditor: 'cell' }[(/\/(\w+editor)\/main\//.exec(location.pathname) || [])[1]], maybe = false;
    if (!kind) return;
    function run(f, then) {
        var keep = window.Asc.scope; window.Asc.scope = { kesh: DATA };
        try { window.Asc.editor.callCommand(f, f !== asked, then); } catch (e) { } finally { window.Asc.scope = keep; }
    }
    /* is the cursor in a line with only =kesh()? Asked first, because run() may answer late: the first time the font is loaded */
    function asked() {
        var re = /^\s*=kesh\s*\(\s*\)\s*$/i, doc = Api.GetDocument && !Api.GetPresentation ? Api.GetDocument() : null, i, k;
        if (doc) { var p = doc.GetCurrentParagraph(); if (p && re.test(p.GetText())) for (i = 0; i < doc.GetElementsCount(); i++) if (doc.GetElement(i).GetInternalId && doc.GetElement(i).GetInternalId() === p.GetInternalId()) return true; return false; }
        var s = Api.GetPresentation().GetCurrentSlide(), a = s ? s.GetAllShapes() : [];
        for (i = 0; i < a.length; i++) { var d = a[i].GetContent && a[i].GetContent(); if (d) for (k = 0; k < d.GetElementsCount(); k++) if (d.GetElement(k).GetText && re.test(d.GetElement(k).GetText())) return true; }
        return false;
    }
    function typed() { var t = document.getElementById('ce-scroll-content'); return t ? t.innerText : ''; }
    window.addEventListener('keydown', function (e) {
        if (!e.isTrusted || !e.target) return;
        if (e.key === ')' || e.key === '0' || e.key === 'v' && e.ctrlKey || e.keyCode === 229) { maybe = true; return; }      // only then it is worth looking
        if (e.key !== 'Enter' || e.isComposing || e.ctrlKey || e.altKey || e.shiftKey) return;
        var look = maybe || kind === 'cell'; maybe = false;
        if (!look || !window.Asc || !window.Asc.editor || !/^(area_id|ce-scroll-content)$/.test(e.target.id)) return;
        if (kind === 'cell') {
            if (!/^\s*=kesh\s*\(\s*\)?\s*$/i.test(typed()) || window.Asc.editor.asc_isProtectedSheet() || window.Asc.editor.asc_isProtectedWorkbook()) return;
            e.preventDefault(); e.stopImmediatePropagation();
            window.Asc.editor.asc_closeCellEditor(true);                  // true: the letters =kesh() do not go into the cell
            setTimeout(function () { run(cell); }, 0);
        } else {
            var api = window.Asc.editor, yes = false, first, count;
            run(asked, function (x) { yes = x === true; });
            if (!yes) return;
            e.preventDefault(); e.stopImmediatePropagation();
            if (kind === 'word') { run(word); return; }
            first = api.getCurrentPage(); count = api.getCountPages();
            run(slide, function () { setTimeout(function () { api.goToPage(first + (api.getCountPages() - count === 5 ? 1 : 0)); }, 150); });      // show the first of the new slides, not the last
        }
    }, true);
})();
