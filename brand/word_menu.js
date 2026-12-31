/* OFFICE 360: the right-click menu of the document editor, laid out like Microsoft Word's:
   search box, Cut, Copy, "Paste Options:" with four buttons, Font..., Paragraph..., Synonyms, Read Aloud, Translate, Link, New Comment.
   The program's own menu items stay the same objects (so spelling, equations, lists, fields and locked parts still work); they are only put
   in another order before the menu is drawn for the first time. What Word does not show there is under "More".
   add_word_menu in build.py puts this file at the end of the document editor's page.
   Read Aloud uses the voices of Windows and Synonyms uses brand/synonyms/ (made by brand/synonyms.py): no internet.
   "More synonyms" and Translate open the add-ons that come with the program; they need internet. */
(function () {
    var THESAURUS = 'asc.{BE5CBF95-C0AD-4842-B157-AC40FEDD9840}', TRANSLATOR = 'asc.{7327FC95-16DA-41D9-9AF2-0E7F449F6800}';
    var ctrl, view, api, U, tries = 0;

    // ---------- icons (own drawings; "currentColor" follows light and dark mode) ----------
    function svg(size, body) { return '<svg width="' + size + '" height="' + size + '" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linejoin="round" stroke-linecap="round">' + body + '</svg>'; }
    var board = '<path stroke="#E08A1E" stroke-width="1.5" d="M6 4H3.5v13.5H8M12 4h2.5v3"/><path fill="none" d="M6.2 5.2V3.4h1.3a1.6 1.6 0 0 1 3 0h1.3v1.8z"/>';
    var ICON = {
        font: '<path stroke-width="1.4" d="M4 16.5 9.6 3h.8L16 16.5M6 12h8"/>',
        synonyms: '<path d="M4 3.5h9.5a2 2 0 0 1 2 2v11H6a2 2 0 0 1-2-2zM4 14.5a2 2 0 0 1 2-2h9.5M7 6.5h5.5M7 9h3.5"/>',
        read: '<path d="M2 15.5 6 5h.6l4 10.5M3.4 12h5.8"/><path stroke="#2F7FD8" d="M12 5.5a4 4 0 0 1 0 5M14.2 3.8a7 7 0 0 1 0 8.4"/>',
        translate: '<path d="M2.5 4.5h8M6.5 2.8v1.7M9 4.5c-.6 2.8-3 5.3-6 6.5M4.2 6.8c.9 1.8 2.6 3.3 4.6 4"/><path stroke="#1E9E6A" d="m9.5 17 3.4-8.5h.4l3.4 8.5M10.7 14.2h4.8"/>',
        more: '<path stroke-width="2.4" d="M4.5 10h.01M10 10h.01M15.5 10h.01"/>',
        keep: board + '<path stroke="#2F7FD8" d="M17.5 8.2 12 14l-2.6 3.8 4-2.3 5.2-6a1 1 0 0 0-1.1-1.3z"/>',
        merge: board + '<path stroke="#2F7FD8" stroke-width="1.5" d="M8.5 13.2h9M14.3 10l3.2 3.2-3.2 3.2"/>',
        picture: board + '<rect stroke="#2F7FD8" x="8.5" y="9" width="10" height="8.5"/><path stroke="#2F7FD8" d="m9 16 3-3 2 2 1.6-1.6 2.6 2.4"/>',
        text: board + '<path d="m9.5 17.5 3.7-8.5h.6l3.7 8.5M10.8 14.5h5.4"/>'
    };
    function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
    function template(icon) {
        return function (d) { return '<a id="' + d.id + '" class="menu-item" tabindex="-1" type="menuitem"><span class="menu-item-icon k-ic">' + svg(20, ICON[icon]) + '</span>' + esc(d.caption) + '</a>'; };
    }
    function item(caption, icon, click, more) {
        var o = { caption: caption }, i;
        for (i in more) o[i] = more[i];
        if (icon) o.template = template(icon);
        i = new U.MenuItem(o);
        if (click) i.on('click', click);
        return i;
    }
    function line() { return new U.MenuItem({ caption: '--' }); }
    function done() { ctrl.editComplete ? ctrl.editComplete() : view.fireEvent('editcomplete', view); }
    function say(title, msg) { U.warning({ title: title, msg: msg, callback: done }); }

    // ---------- paste ----------
    // asc_SpecialPaste(type, true) reads the clipboard and pastes it in the chosen way, as one step for Undo.
    function paste(kind) {
        var P = Asc.c_oSpecialPasteProps, type = { keep: P.sourceformatting, picture: P.picture, text: P.keepTextOnly }[kind];
        U.Menu.Manager.hideAll();
        navigator.clipboard.read().then(function (list) {
            var types = list.length ? list[0].types : [], html = types.indexOf('text/html') >= 0, image = types.indexOf('image/png') >= 0, text = types.indexOf('text/plain') >= 0;
            if (!types.length) return done();
            if (kind === 'picture' && !image) return asPicture(list[0], html);
            if (kind === 'text' && !text) return done();                         // only a picture: there is no text to paste
            if (kind === 'merge' && html) return merge(list[0]);
            if (html || (kind === 'text')) api.asc_SpecialPaste(type, true); else api.Paste();      // plain text or a picture: there is only one way
            done();
        }).catch(function () { api.Paste(); done(); });
    }
    // Like Word: bold, italic, underline, links, lists, tables and pictures stay; font, size and colours come from the place where it is pasted.
    // (The editor has a "mergeFormatting" type, but in documents it leaves the copied font as it was.)
    function merge(clip) {
        clip.getType('text/html').then(function (b) { return b.text(); }).then(function (s) {
            var doc = new DOMParser().parseFromString(s, 'text/html'), body = doc.body, n, list = [], keep = /^(font-weight|font-style|text-decoration(-line)?|vertical-align|text-align|list-style-type|border.*|width|height)$/, walk = doc.createTreeWalker(body, NodeFilter.SHOW_COMMENT);
            while (walk.nextNode()) list.push(walk.currentNode);
            body.querySelectorAll('script,style,link,meta,iframe,object').forEach(function (e) { list.push(e); });
            list.forEach(function (e) { e.remove(); });
            body.querySelectorAll('h1,h2,h3,h4,h5,h6').forEach(function (h) { n = doc.createElement('p'); while (h.firstChild) n.appendChild(h.firstChild); h.replaceWith(n); });
            body.querySelectorAll('*').forEach(function (e) {
                var css = [], i, st = e.style; for (i = 0; i < st.length; i++) if (keep.test(st[i])) css.push(st[i] + ':' + st.getPropertyValue(st[i]));
                Array.prototype.slice.call(e.attributes).forEach(function (a) { if (!/^(href|src|colspan|rowspan|width|height|border|start|type)$/i.test(a.name)) e.removeAttribute(a.name); });
                if (css.length) e.setAttribute('style', css.join(';'));
            });
            // one paragraph goes into the line it is pasted in
            var blocks = body.querySelectorAll('p,div,li,table,ul,ol,pre,blockquote');
            if (blocks.length === 1 && /^(P|DIV)$/.test(blocks[0].tagName)) { n = blocks[0]; while (n.firstChild) n.parentNode.insertBefore(n.firstChild, n); n.remove(); }
            var bar = DE.getController('Toolbar').toolbar, size = parseFloat(bar.cmbFontSize.getRawValue()), font = (bar.cmbFontName.getRawValue() || '').replace(/["'<>;]/g, ''), color = '';
            try { var c = JSON.parse(api.getJsApi().GetDocument().GetCurrentRun().ToJSON()).rPr.color; if (c && !c.auto && c.r >= 0) color = ';color:rgb(' + [c.r, c.g, c.b].join() + ')'; } catch (e) {}
            api.pluginMethod_PasteHtml('<span style="' + (font ? "font-family:'" + font + "'" : '') + (size ? ';font-size:' + size + 'pt' : '') + color + '">' + body.innerHTML.replace(/^\s+|\s+$/g, '') + '</span>');
            done();
        }).catch(function () { api.Paste(); done(); });
    }
    // Copied text as a picture: the text is drawn by the browser (SVG with HTML inside) and put in as an image.
    function asPicture(clip, html) {
        clip.getType(html ? 'text/html' : 'text/plain').then(function (b) { return b.text(); }).then(function (s) {
            var box = document.createElement('div'), doc = new DOMParser().parseFromString(html ? s : '', 'text/html');
            if (!html) { doc.body.textContent = s; doc.body.style.whiteSpace = 'pre-wrap'; }
            doc.querySelectorAll('script,style,link,meta,iframe,object,img').forEach(function (n) { n.remove(); });
            box.style.cssText = 'position:absolute;left:-20000px;top:0;width:max-content;max-width:620px;padding:4px;background:#fff;color:#000;font:15px Calibri,Arial,sans-serif;' + (html ? '' : 'white-space:pre-wrap');
            Array.prototype.slice.call(doc.body.childNodes).forEach(function (n) { box.appendChild(document.importNode(n, true)); });
            if (!box.textContent.trim()) return done();
            document.body.appendChild(box);
            var w = Math.ceil(box.getBoundingClientRect().width) + 1, h = Math.ceil(box.getBoundingClientRect().height) + 1, k = 2;
            box.style.position = 'static'; box.style.width = (w - 8) + 'px';
            var xml = new XMLSerializer().serializeToString(box), img = new Image(); box.remove();
            img.onload = function () {
                var c = document.createElement('canvas'); c.width = w * k; c.height = h * k;
                var g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.scale(k, k); g.drawImage(img, 0, 0);
                api.pluginMethod_PasteHtml('<img src="' + c.toDataURL('image/png') + '" width="' + w + '" height="' + h + '" style="width:' + w + 'px;height:' + h + 'px"/>');
                done();
            };
            img.onerror = function () { say('Paste as picture', 'This text could not be turned into a picture.'); };
            img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="' + w + '" height="' + h + '"><foreignObject width="100%" height="100%">' + xml + '</foreignObject></svg>');
        }).catch(done);
    }
    function pasteRow() {
        var kinds = [['keep', 'Keep Source Formatting'], ['merge', 'Merge Formatting'], ['picture', 'Picture'], ['text', 'Keep Text Only']];
        var row = new U.MenuItem({
            caption: ' ', cls: 'k-paste', template: function () {
                return '<div class="k-head"><span class="menu-item-icon k-ic">' + svg(20, board + '<rect x="8.5" y="8" width="7.5" height="9.5"/>') + '</span><b>Paste Options:</b></div><div class="k-row">' + kinds.map(function (k) {
                    return '<button type="button" tabindex="-1" data-k="' + k[0] + '" title="' + k[1] + '" aria-label="' + k[1] + '">' + svg(24, ICON[k[0]]) + '</button>';
                }).join('') + '</div>';
            }
        });
        row.on('render:after', function () {
            row.cmpEl.on('mousedown click', function (e) {
                var b = $(e.target).closest('button'); e.preventDefault(); e.stopImmediatePropagation();
                if (e.type === 'click' && b.length && !row.isDisabled()) paste(b.attr('data-k'));
                return false;
            });
        });
        return row;
    }

    // ---------- Font window ----------
    function paragraphProps() {
        var r = null; (api.getSelectedElements() || []).forEach(function (e) { if (e.get_ObjectType() === Asc.c_oAscTypeSelectElement.Paragraph) r = e.get_ObjectValue(); });
        return r;
    }
    function fontWindow() {
        var bar = DE.getController('Toolbar').toolbar, p = paragraphProps(), get = function (n) { return p && p[n] ? p[n]() : null; };
        var fonts = [], seen = {}, sizes = [8, 9, 10, 11, 12, 14, 16, 18, 20, 22, 24, 26, 28, 36, 48, 72];
        bar.cmbFontName.store.each(function (r) { var n = r.get('name'); if (n && !seen[n]) { seen[n] = 1; fonts.push(n); } });
        fonts.sort(function (a, b) { return a.localeCompare(b); });
        var now = { name: bar.cmbFontName.getRawValue() || '', size: String(bar.cmbFontSize.getRawValue() || ''), bold: !!bar.btnBold.pressed, italic: !!bar.btnItalic.pressed, underline: !!bar.btnUnderline.pressed,
            strike: !!get('get_Strikeout'), dstrike: !!get('get_DStrikeout'), sup: !!bar.btnSuperscript.pressed, sub: !!bar.btnSubscript.pressed, small: !!get('get_SmallCaps'), caps: !!get('get_AllCaps'), spacing: get('get_TextSpacing') === null || get('get_TextSpacing') === undefined ? '' : String(Math.round(get('get_TextSpacing') * 72 / 25.4 * 10) / 10), color: '' };
        var colors = ['auto', '#C00000', '#FF0000', '#FFC000', '#FFFF00', '#92D050', '#00B050', '#00B0F0', '#0070C0', '#002060', '#7030A0', '#7F7F7F', '#FFFFFF'];
        function opts(list) { return list.map(function (v) { return '<option>' + esc(v) + '</option>'; }).join(''); }
        function check(k, t) { return '<label><input type="checkbox" data-f="' + k + '"' + (now[k] ? ' checked' : '') + '> ' + t + '</label>'; }
        var win = new U.Window({
            title: 'Font', width: 470, height: 'auto', cls: 'modal-dlg k-font', buttons: ['ok', 'cancel'],
            tpl: '<div class="box"><div class="k-cols"><div style="flex:2.2">Font:<input type="text" data-f="name" spellcheck="false" value="' + esc(now.name) + '"><select size="6" data-l="name">' + opts(fonts) + '</select></div>' +
                '<div style="flex:1.3">Font style:<select size="7" data-l="style" class="k-tall">' + opts(['Regular', 'Italic', 'Bold', 'Bold Italic']) + '</select></div>' +
                '<div style="flex:.8">Size:<input type="text" data-f="size" value="' + esc(now.size) + '"><select size="6" data-l="size">' + opts(sizes) + '</select></div></div>' +
                '<div class="k-part">Font color: <span class="k-colors">' + colors.map(function (c) { return '<button type="button" data-c="' + c + '" title="' + (c === 'auto' ? 'Automatic' : c) + '" style="background:' + (c === 'auto' ? '#000' : c) + '">' + (c === 'auto' ? 'A' : '') + '</button>'; }).join('') + '</span></div>' +
                '<div class="k-part k-checks"><b>Effects</b>' + check('underline', 'Underline') + check('strike', 'Strikethrough') + check('dstrike', 'Double strikethrough') + check('sup', 'Superscript') + check('sub', 'Subscript') + check('small', 'Small caps') + check('caps', 'All caps') + '</div>' +
                '<div class="k-part">Spacing between letters: <input type="text" data-f="spacing" value="' + esc(now.spacing) + '" style="width:60px;display:inline-block"> pt</div>' +
                '<div class="k-preview"><span>AaBbYyZz 123</span></div></div>'
        });
        var sel, want = {}, k; for (k in now) want[k] = now[k];
        function q(s) { return win.$window.find(s); }
        function show() {
            var s = q('.k-preview span')[0].style, d = [];
            s.fontFamily = '"' + want.name.replace(/"/g, '') + '"'; s.fontSize = Math.min(40, Math.max(6, parseFloat(want.size) || 12)) * 4 / 3 + 'px';
            s.fontWeight = want.bold ? 'bold' : 'normal'; s.fontStyle = want.italic ? 'italic' : 'normal';
            if (want.underline) d.push('underline'); if (want.strike || want.dstrike) d.push('line-through'); s.textDecoration = d.join(' ') + (want.dstrike ? ' double' : '');
            s.verticalAlign = want.sup ? 'super' : want.sub ? 'sub' : ''; s.fontVariant = want.small ? 'small-caps' : ''; s.textTransform = want.caps ? 'uppercase' : ''; s.letterSpacing = (parseFloat(want.spacing) || 0) * 4 / 3 + 'px';
            s.color = want.color && want.color !== 'auto' ? want.color : '#000';
            q('[data-c]').each(function () { this.classList.toggle('on', this.getAttribute('data-c') === want.color); });
        }
        function apply() {
            var n = parseFloat(String(want.size).replace(',', '.')), gap = parseFloat(String(want.spacing).replace(',', '.'));
            if (want.size !== now.size && !(n >= 1 && n <= 1638)) return 'The font size must be a number between 1 and 1638.';
            if (want.spacing !== now.spacing && !(gap >= -100 && gap <= 100)) return 'The spacing must be a number between -100 and 100.';
            if (want.name !== now.name && !seen[want.name]) return 'The font "' + esc(want.name) + '" is not on this computer.';
            var set = {}, k; for (k in want) if (want[k] !== now[k]) set[k] = want[k];
            if (set.size) set.size = Math.round(n * 2);                    // in half points
            if ('spacing' in set) set.spacing = Math.round(gap * 20);     // in twentieths of a point
            if (set.color && set.color !== 'auto') set.color = [1, 3, 5].map(function (i) { return parseInt(want.color.substr(i, 2), 16); });
            if ('sup' in set || 'sub' in set) set.align = want.sup ? 'superscript' : want.sub ? 'subscript' : 'baseline';
            if (api.asc_GetSelectedText(false)) {        // selected text: one command, so one step for Undo
                var keep = Asc.scope; Asc.scope = { set: set };
                try {
                    api.callCommand(function () {
                        var r = Api.GetDocument().GetRangeBySelect(), s = Asc.scope.set; if (!r) return;
                        if (s.name) r.SetFontFamily(s.name);
                        if (s.size) r.SetFontSize(s.size);
                        if ('bold' in s) r.SetBold(s.bold);
                        if ('italic' in s) r.SetItalic(s.italic);
                        if ('underline' in s) r.SetUnderline(s.underline);
                        if ('strike' in s) r.SetStrikeout(s.strike);
                        if ('dstrike' in s) r.SetDoubleStrikeout(s.dstrike);
                        if (s.align) r.SetVertAlign(s.align);
                        if ('small' in s) r.SetSmallCaps(s.small);
                        if ('caps' in s) r.SetCaps(s.caps);
                        if ('spacing' in s) r.SetSpacing(s.spacing);
                        if (s.color) { if (s.color === 'auto') r.SetColor(0, 0, 0, true); else r.SetColor(s.color[0], s.color[1], s.color[2], false); }
                    });
                } finally { Asc.scope = keep; }
                return '';
            }
            // nothing selected: for the text that is typed next (or the word with the cursor, as the ribbon buttons do)
            if (set.name) api.put_TextPrFontName(set.name);
            if (set.size) api.put_TextPrFontSize(set.size / 2);
            if ('bold' in set) api.put_TextPrBold(set.bold);
            if ('italic' in set) api.put_TextPrItalic(set.italic);
            if ('underline' in set) api.put_TextPrUnderline(set.underline);
            if ('strike' in set) api.put_TextPrStrikeout(set.strike);
            if ('dstrike' in set) api.put_TextPrDStrikeout(set.dstrike);
            if (set.align) api.put_TextPrBaseline(want.sup ? Asc.vertalign_SuperScript : want.sub ? Asc.vertalign_SubScript : Asc.vertalign_Baseline);
            if ('small' in set) api.put_TextPrSmallCaps(set.small);
            if ('caps' in set) api.put_TextPrCaps(set.caps);
            if ('spacing' in set) api.put_TextPrSpacing(gap * 25.4 / 72);
            if (set.color) { var c; if (set.color === 'auto') { c = new Asc.asc_CColor(); c.put_auto(true); } else c = Common.Utils.ThemeColor.getRgbColor(want.color.slice(1)); api.put_TextColor(c); }
            return '';
        }
        win.on('render:after', function () {
            q('[data-l=name]').val(now.name); q('[data-l=size]').val(now.size); q('[data-l=style]').val((now.bold ? 'Bold' : '') + (now.bold && now.italic ? ' ' : '') + (now.italic ? 'Italic' : '') || 'Regular');
            q('[data-l=name],[data-l=size]').on('change', function () { var f = this.getAttribute('data-l'); want[f] = this.value; q('[data-f=' + f + ']').val(this.value); show(); });
            q('[data-l=style]').on('change', function () { want.bold = /Bold/.test(this.value); want.italic = /Italic/.test(this.value); show(); });
            q('input[type=text]').on('input', function () {
                var f = this.getAttribute('data-f'), v = this.value.trim(); want[f] = v;
                if (f === 'name') { var hit = fonts.filter(function (n) { return n.toLowerCase().indexOf(v.toLowerCase()) === 0; })[0]; if (hit && v) { q('[data-l=name]').val(hit); if (hit.toLowerCase() === v.toLowerCase()) want.name = hit; } }
                if (f === 'size') q('[data-l=size]').val(v);
                show();
            });
            q('input[type=checkbox]').on('change', function () {
                var f = this.getAttribute('data-f'), other = { strike: 'dstrike', dstrike: 'strike', sup: 'sub', sub: 'sup', small: 'caps', caps: 'small' }[f]; want[f] = this.checked;
                if (this.checked && other) { want[other] = false; q('[data-f=' + other + ']').prop('checked', false); }
                show();
            });
            q('[data-c]').on('click', function () { want.color = this.getAttribute('data-c'); show(); });
            q('.dlg-btn').on('click', function () { finish(this.getAttribute('result')); });
            q('.box').on('keydown', function (e) { if (e.keyCode === 13) { finish('ok'); e.preventDefault(); } e.stopPropagation(); if (e.keyCode === 27) finish('cancel'); });
            show(); setTimeout(function () { q('[data-f=name]').focus().select(); sel = q('[data-l=name] option:selected')[0]; if (sel) sel.scrollIntoView({ block: 'nearest' }); }, 150);
        });
        function finish(result) {
            var bad = result === 'ok' ? apply() : '';
            if (bad) return U.warning({ title: 'Font', msg: bad });
            win.close(); done();
        }
        win.show();
    }

    // ---------- Read Aloud ----------
    var reading = null;
    function stopReading() { if (reading) { reading.remove(); reading = null; } speechSynthesis.cancel(); }
    // the selected text, or everything from the paragraph with the cursor to the end
    function textToRead() {
        var s = api.asc_GetSelectedText(false, { Numbering: false }) || '';
        if (s.trim()) return s;
        try {
            var d = api.getJsApi().GetDocument(), here = d.GetCurrentParagraph(), all = d.GetAllParagraphs(), id = here.GetInternalId(), from = -1;
            all.forEach(function (p, i) { if (p.GetInternalId() === id) from = i; });
            if (from < 0) return here.GetText();
            return all.slice(from).map(function (p) { return p.GetText(); }).join('\n');
        } catch (e) { return api.pluginMethod_GetCurrentSentence('entirely') || ''; }
    }
    function voiceFor(text) {
        var all = speechSynthesis.getVoices(), script = [[/[\u0D80-\u0DFF]/g, 'si', 'Sinhala'], [/[\u0B80-\u0BFF]/g, 'ta', 'Tamil'], [/[\u0900-\u097F]/g, 'hi', 'Hindi'], [/[\u0600-\u06FF]/g, 'ar', 'Arabic'], [/[\u4E00-\u9FFF]/g, 'zh', 'Chinese'], [/[\u0400-\u04FF]/g, 'ru', 'Russian']];
        for (var i = 0; i < script.length; i++) if ((text.match(script[i][0]) || []).length > text.length / 4) return { name: script[i][2], voice: all.filter(function (v) { return v.lang.toLowerCase().indexOf(script[i][1]) === 0; })[0] };
        return { name: 'English', voice: all.filter(function (v) { return v.default; })[0] || all[0] };
    }
    function readAloud() {
        if (reading) return stopReading();
        var text = textToRead().replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, ' '), v = voiceFor(text);
        if (!text.trim()) return say('Read Aloud', 'There is no text to read here.');
        if (!v.voice) return say('Read Aloud', 'Windows has no ' + v.name + ' voice on this computer, so this text cannot be read aloud.<br><br>You can look for one in Windows: <b>Settings &gt; Time &amp; language &gt; Speech &gt; Add voices</b>.');
        var parts = [];
        text.split(/\n+|\r+/).forEach(function (l) { (l.match(/[^.!?\u2026]+[.!?\u2026]*\s*/g) || []).forEach(function (s) { while (s.length > 220) { var c = s.lastIndexOf(' ', 220); if (c < 40) c = 220; parts.push(s.slice(0, c)); s = s.slice(c); } if (s.trim()) parts.push(s); }); });
        var el = document.createElement('div'), n = 0; el.className = 'k-read';
        el.innerHTML = '<span>' + svg(20, ICON.read) + '</span><b>Reading aloud</b><button type="button" data-a="pause">Pause</button><button type="button" data-a="stop">Stop</button>';
        document.body.appendChild(el); reading = el;
        el.addEventListener('mousedown', function (e) { e.preventDefault(); e.stopPropagation(); });
        el.addEventListener('click', function (e) {
            var a = e.target.getAttribute('data-a');
            if (a === 'stop') stopReading();
            if (a === 'pause') { if (speechSynthesis.paused) { speechSynthesis.resume(); e.target.textContent = 'Pause'; } else { speechSynthesis.pause(); e.target.textContent = 'Continue'; } }
        });
        speechSynthesis.cancel(); speechSynthesis.resume();
        (function next() {
            if (reading !== el) return;
            if (n >= parts.length) return stopReading();
            var u = new SpeechSynthesisUtterance(parts[n++]); u.voice = v.voice; u.lang = v.voice.lang; u.onend = next;
            u.onerror = function (e) { if (reading === el && e.error !== 'canceled' && e.error !== 'interrupted') { stopReading(); say('Read Aloud', 'Windows could not read this text aloud.'); } };
            el.k = u; speechSynthesis.speak(u);         // el.k: keeps the object alive until it has ended
        })();
        done();
    }

    function addOn(guid) { return function () { api.asc_pluginRun(guid, 0, ''); }; }

    // ---------- search box ----------
    function searchItem(menu) {
        var it = new U.MenuItem({ caption: ' ', cls: 'k-search', template: function () { return '<input type="text" placeholder="Search the menus" spellcheck="false" aria-label="Search the menus"><div class="k-found"></div>'; } });
        it.on('render:after', function () {
            var input = it.cmpEl.find('input'), found = it.cmpEl.find('.k-found'), hits = [], at = 0;
            function mark() { found.children().each(function (i) { this.classList.toggle('on', i === at); }); }
            function run(i) { var h = hits[i]; if (!h) return; U.Menu.Manager.hideAll(); setTimeout(h.go, 60); }
            function look() {
                var q = input.val().trim().toLowerCase(); menu.menuRoot.toggleClass('k-searching', !!q); found.empty(); hits = []; at = 0;
                if (q) {
                    hits = commands(menu).filter(function (c) { return q.split(/\s+/).every(function (w) { return c.name.toLowerCase().indexOf(w) >= 0; }); });
                    hits.sort(function (a, b) { return (a.name.toLowerCase().indexOf(q) === 0 ? 0 : 1) - (b.name.toLowerCase().indexOf(q) === 0 ? 0 : 1); });
                    hits = hits.slice(0, 12);
                    hits.forEach(function (h, i) { $('<div></div>').text(h.name).append(h.where ? $('<i></i>').text(h.where) : '').on('click', function () { run(i); }).appendTo(found); });
                    if (!hits.length) found.append('<p>Nothing found</p>');
                    mark();
                }
                menu.alignPosition();
            }
            it.cmpEl.on('mousedown', function (e) { e.stopPropagation(); }).on('click', function (e) { e.stopPropagation(); });
            input.on('input', look).on('keydown keyup keypress', function (e) {
                if (e.type === 'keydown') {
                    if (e.keyCode === 27) { if (input.val()) { input.val(''); look(); } else U.Menu.Manager.hideAll(); e.preventDefault(); }
                    if (e.keyCode === 13) { run(at); e.preventDefault(); }
                    if (e.keyCode === 40 || e.keyCode === 38) {
                        e.preventDefault();
                        if (hits.length) { at = (at + (e.keyCode === 40 ? 1 : hits.length - 1)) % hits.length; mark(); }
                        else menu.menuRoot.find('> li:not(.divider):not(.disabled):visible > a').first().focus();
                    }
                }
                e.stopPropagation();
            });
            it.reset = function () { input.val(''); look(); };
            it.focus = function () { input.focus(); };
        });
        return it;
    }
    // everything the search box can find: this menu, its submenus, and the buttons of the ribbon
    function commands(menu) {
        var out = [], names = {};
        function add(name, where, go) {
            name = String(name || '').replace(/<[^>]*>|&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/\s*\((Ctrl|Alt|Shift|F\d)[^)]*\)\s*$/i, '').replace(/\s+/g, ' ').trim(); var k = name.toLowerCase().replace(/\.+$/, '');
            if (name.length > 1 && name !== '--' && !names[k]) { names[k] = 1; out.push({ name: name, where: where, go: go }); }
        }
        [['Keep Source Formatting', 'keep'], ['Merge Formatting', 'merge'], ['Paste as Picture', 'picture'], ['Keep Text Only', 'text']].forEach(function (p) { if (!menu.k.paste.isDisabled()) add(p[0], 'Paste', function () { paste(p[1]); }); });
        (function walk(m, where) {
            m.items.forEach(function (i) {
                if (!(i instanceof U.MenuItem) || i.visible === false || i.isDisabled() || !i.cmpEl || i.cmpEl.hasClass('k-search') || i.cmpEl.hasClass('k-paste') || i.cmpEl.hasClass('k-off') || i.cmpEl[0].style.display === 'none') return;
                if (i.menu) { if (i.menu.items && i.menu.items.length < 25) walk(i.menu, where || i.caption); } else add(i.caption, where, function () { i.trigger('click', i, {}); });
            });
        })(menu, '');
        try {
            var bar = DE.getController('Toolbar').toolbar;
            $('#toolbar .box-panels > .panel').each(function () {
                var tab = this.getAttribute('data-tab'), head = $('#toolbar .tabs li a[data-tab="' + tab + '"]'), title = head.text().trim();
                if (!tab || !head.length || !head.closest('li').is(':visible')) return;
                $(this).find('.btn-group > button, button.btn').each(function () {
                    var b = $(this), box = b.closest('.btn-slot, .btn-group'), name = b.find('.caption').html() || b.attr('aria-label') || box.attr('data-original-title') || b.attr('data-original-title') || '';
                    if (!name || b.hasClass('disabled') || b.closest('.disabled').length || b.hasClass('dropdown-toggle') && b.prev('button').is('[aria-label]')) return;      // the arrow of a two-part button
                    add(name, title, function () { bar.setTab(tab); setTimeout(function () { b[0].click(); }, 150); });
                });
            });
        } catch (e) {}
        return out;
    }

    // ---------- synonyms (the list is in synonyms/<first letter>.js, read when it is needed) ----------
    var LISTS = {}, WAIT = {}, NOT = /^(has|his|was|does|hers|ours|yours|theirs|its|this|thus|being|during|evening|morning|nothing|something|anything|everything)$/;
    window.kSynonyms = function (letter, words) { LISTS[letter] = new Map(Object.entries(words)); };
    function list(letter, done) {
        if (LISTS[letter]) return done();
        if (WAIT[letter]) { WAIT[letter].push(done); return; }
        WAIT[letter] = [done];
        var s = document.createElement('script'); s.src = 'synonyms/' + letter + '.js';
        s.onload = s.onerror = function () { if (!LISTS[letter]) LISTS[letter] = new Map(); var all = WAIT[letter]; delete WAIT[letter]; s.remove(); all.forEach(function (f) { f(); }); };
        document.head.appendChild(s);
    }
    function withEnd(w, end) {       // the endings of the spelling dictionary: 1 = -s, 2 = -ed, 4 = -ing
        var y = /[^aeiou]y$/i.test(w);
        if (end === 1) return y ? w.slice(0, -1) + 'ies' : /[sxzh]$/i.test(w) ? w + 'es' : w + 's';
        if (end === 2) return /e$/i.test(w) ? w + 'd' : y ? w.slice(0, -1) + 'ied' : w + 'ed';
        return /e$/i.test(w) ? w.slice(0, -1) + 'ing' : w + 'ing';
    }
    function synonyms(word) {        // [{ kind, words, anti }], best first
        var w = word.toLowerCase(), book = LISTS[w[0]], groups = {}, order = [];
        function read(entry, end) {
            entry.replace(/^\d+\|/, '').split(';').forEach(function (s) {
                var kind = s[0]; if (end && (kind === 'a' || kind === 'r' || end !== 1 && kind !== 'v')) return;
                var g = groups[kind]; if (!g) { g = groups[kind] = { kind: kind, senses: [], anti: [] }; order.push(g); }
                var got = [];
                s.slice(2).split(',').forEach(function (t) {
                    var p = t.split('+'), x = p[0], anti = x[0] === '-'; if (anti) x = x.slice(1);
                    if (!x) return;
                    if (end) { if (!(+p[1] & end)) return; x = withEnd(x, end); }
                    if (x.toLowerCase() === w) return;
                    if (anti) g.anti.push(x); else got.push(x);
                });
                g.senses.push(got);
            });
        }
        if (!book) return [];
        if (book.has(w)) read(book.get(w), 0);
        if (!NOT.test(w)) {
            var m = /^(.+?)(s|ed|ing)$/.exec(w), end = m && { s: 1, ed: 2, ing: 4 }[m[2]];
            if (m) {
                var b = m[1], tries = end === 1 ? [b, b.replace(/e$/, ''), b.replace(/ie$/, 'y')] : [b + 'e', b, b.replace(/i$/, 'y')], hit;
                tries.some(function (t) { var e = book.get(t), f = e && /^(\d+)\|/.exec(e); return hit = t.length > 2 && f && (+f[1] & end) && withEnd(t, end) === w ? e : null; });
                if (!hit && end !== 1 && /([b-df-hj-np-tv-z])\1$/.test(b) && b.length > 3) hit = book.get(b.slice(0, -1));      // stopped, planning
                if (hit) read(hit, end);
            }
        }
        var seen = {}, room = order.length > 1 ? 6 : 10;
        function once(x) { var l = x.toLowerCase(); if (seen[l]) return false; return seen[l] = true; }
        return order.slice(0, 3).map(function (g) {      // first the best words of every meaning, then the next ones
            var words = []; for (var n = 0; n < 8; n += 2) g.senses.forEach(function (s, i) { (i || n > 2 ? s.slice(n, n + 2) : n ? [] : s.slice(0, 4)).forEach(function (x) { if (words.length < room && once(x)) words.push(x); }); });
            return { kind: { n: 'noun', v: 'verb', a: 'adjective', r: 'adverb' }[g.kind], words: words, anti: g.anti.filter(once).slice(0, 1) };
        }).filter(function (g) { return g.words.length || g.anti.length; });
    }
    function likeWord(x, word) {      // Happy > Glad, HAPPY > GLAD
        if (word.length > 1 && word === word.toUpperCase()) return x.toUpperCase();
        return /^[A-Z]/.test(word) ? x[0].toUpperCase() + x.slice(1) : x;
    }
    function replaceWord(x, word) {
        var picked = api.pluginMethod_GetSelectedText({}) || '';
        if (picked.trim()) api.pluginMethod_ReplaceTextSmart([picked.replace(picked.trim(), function () { return x; })]);      // double click also takes the space after the word
        else if ((api.asc_GetCurrentWord() || '').trim() === word) api.pluginMethod_ReplaceCurrentWord(x);
        setTimeout(function () { view.fireEvent('editcomplete', view); }, 0);
    }
    function fillSynonyms(k, word) {
        var menu = k.syn.menu; k.word = word;
        function show(groups, note) {
            if (k.word !== word) return;
            menu.removeAll();
            groups.forEach(function (g, n) {
                if (n) menu.addItem(line());
                g.words.concat(g.anti).forEach(function (x, i) {
                    var text = likeWord(x, word), anti = i >= g.words.length;
                    menu.addItem(item(text + (anti ? ' (antonym)' : ''), null, function () { replaceWord(text, word); }, { hint: anti ? 'The opposite' : g.kind }));
                });
            });
            if (note) { var i = item(note, null, null); menu.addItem(i); i.setDisabled(true); }
            menu.addItem(line()); menu.addItem(item('More synonyms... (needs internet)', null, addOn(THESAURUS)));
            if (menu.isVisible()) menu.alignPosition();
        }
        var c = word[0].toLowerCase();
        if (!/^[a-z][a-z'\u2019-]*$/i.test(word)) return show([], 'No synonyms: only English words');
        if (!LISTS[c]) show([], 'Looking...');
        list(c, function () { var g = synonyms(word.replace(/\u2019/g, "'")); show(g, g.length ? '' : 'No synonyms found'); });
    }

    // ---------- the new order ----------
    function build(menu, names) {
        var old = menu.items.slice(), used = [], k = menu.k = {};
        function take(name) { var i = view[name]; if (!i || old.indexOf(i) < 0) return null; used.push(i); return i; }
        function takeSep(near) { var n = old.indexOf(near), s = old[n + 1]; if (s && s.caption === '--') used.push(s); }      // the line under an item goes with it
        k.search = searchItem(menu); k.paste = pasteRow(); k.oldPaste = view[names.paste];
        var spell = [], n = old.indexOf(view[names.cut]); for (var i = 0; i < n; i++) { spell.push(old[i]); used.push(old[i]); }
        var cut = take(names.cut), copy = take(names.copy), plain = take(names.paste), print = take(names.print), para = take(names.para), comment = take(names.comment), add = take(names.addLink), link = null, yes = take(names.accept), no = take(names.reject), breakBefore = take('menuParagraphBreakBefore'), keepLines = take('menuParagraphKeepLines');
        if (plain) plain.on('render:after', function () { plain.cmpEl.addClass('k-off'); });
        old.forEach(function (o) { if (used.indexOf(o) < 0 && o.menu && o.menu.items && names.links.some(function (s) { return o.menu.items.indexOf(view[s]) >= 0; })) link = o; }); if (link) used.push(link);
        var style = old.filter(function (o) { return used.indexOf(o) < 0 && o.menu && o.menu.items && o.menu.items.indexOf(view[names.style]) >= 0; })[0]; if (style) used.push(style);
        var rest = old.filter(function (o) { return used.indexOf(o) < 0; });
        if (para) para.setCaption('Paragraph...'); if (comment) comment.setCaption('New Comment');
        k.para = para; k.add = add; k.comment = comment;
        k.font = names.font ? item('Font...', 'font', function () { fontWindow(); }) : null;
        k.syn = names.font ? item('Synonyms', 'synonyms', null, { menu: new U.Menu({ menuAlign: 'tl-tr', items: [item('More synonyms... (needs internet)', null, addOn(THESAURUS))] }) }) : null;
        k.read = names.font ? item('Read Aloud', 'read', readAloud) : null;
        k.tran = names.font ? item('Translate', 'translate', addOn(TRANSLATOR), { hint: 'Opens Google Translate: needs internet, and the selected text is sent to Google' }) : null;
        if (add) {
            var links = DE.getController('Links'), sub = [add];
            add.setCaption('Insert Link...');
            if (names.font) sub.push(item('Bookmark...', null, function () { links.onBookmarksClick(); }), item('Cross-reference...', null, function () { links.onCrossRefClick(); }));
            k.link = new U.MenuItem({ caption: 'Link', iconCls: 'menu__icon btn-inserthyperlink', menu: new U.Menu({ menuAlign: 'tl-tr', items: sub }) });
            k.link.on('render:after', function () { k.link.cmpEl.children('a').on('click', function (e) { if (add.isDisabled()) return; e.preventDefault(); e.stopImmediatePropagation(); U.Menu.Manager.hideAll(); add.trigger('click', add, e); return false; }); });
        }
        var more = [breakBefore, keepLines, style, yes, no, print].filter(Boolean);
        k.more = more.length ? item('More', 'more', null, { menu: new U.Menu({ cls: 'shifted-right', menuAlign: 'tl-tr', items: more }) }) : null;
        // equations are put after the item that stands before their place in the original order
        k.before = old[names.equation - 1];
        menu.items = [k.search].concat(spell, [cut, copy, k.paste, plain, line(), k.font, para, line()], rest, [line(), k.syn, k.read, k.tran, line(), k.link, link, comment, line(), k.more]).filter(Boolean);

        var init = menu.options.initMenu, insert = menu.insertItem;
        menu.insertItem = function (index, it) {            // spelling suggestions go to the top, under the search box
            var o = it && it.options;
            return insert.call(menu, o && o.spellword ? index + 1 : index, it);
        };
        menu.options.initMenu = function (value) {
            init.call(this, value);
            k.paste.setDisabled(k.oldPaste.isDisabled());
            var off = !!(value.paraProps && value.paraProps.locked || value.headerProps && value.headerProps.locked);
            if (k.font) k.font.setDisabled(off);
            if (k.syn) { var w = (api.pluginMethod_GetSelectedText({}) || api.asc_GetCurrentWord() || '').trim(); var no = off || !w || /\s/.test(w); k.syn.setDisabled(no); if (!no) fillSynonyms(k, w); }
            if (k.read) k.read.setCaption(reading ? 'Stop Reading' : 'Read Aloud');
            if (k.link) { k.link.setVisible(add.visible !== false && add.cmpEl[0].style.display !== 'none'); k.link.setDisabled(add.isDisabled()); }
            k.search.reset && k.search.reset();
            // no line at the top or the bottom, and never two together
            var last = null, some = false;
            menu.items.forEach(function (i) {
                var e = i.cmpEl; if (!e || !e[0]) return;
                if (i.caption === '--') { e.removeClass('k-off'); if (e[0].style.display === 'none') return; if (!some) e.addClass('k-off'); else { last = e; some = false; } }
                else if (e[0].style.display !== 'none' && !e.hasClass('k-off')) { if (i !== k.search) some = true; last = null; }
            });
            if (last) last.addClass('k-off');
        };
        menu.on('render:after', function () {
            menu.menuRoot.on('keydown', function (e) {      // typing a letter starts a search
                if (e.key && e.key.length === 1 && /\S/.test(e.key) && !e.ctrlKey && !e.altKey && !e.metaKey && e.target.tagName !== 'INPUT') k.search.focus();
            });
        });
    }

    var css = '.k-ic{background:none!important}.k-ic svg{display:block;margin:auto}li>a .k-ic,.k-head .k-ic{width:20px;height:20px}' +
        '.k-off{display:none!important}.k-searching>li:not(.k-search){display:none!important}' +
        '.k-search{padding:4px 8px 6px;min-width:220px}.k-search input{width:100%;height:24px;padding:2px 6px;border:1px solid var(--border-regular-control);border-radius:2px;background:var(--background-normal);color:var(--text-normal);outline:0;box-sizing:border-box}.k-search input:focus{border-color:var(--border-control-focus)}' +
        '.k-found div{padding:5px 8px;cursor:pointer;display:flex;justify-content:space-between;gap:16px;border-radius:2px}.k-found:not(:empty){margin-top:6px}.k-found div.on,.k-found div:hover{background:var(--highlight-button-hover)}.k-found i{font-style:normal;opacity:.6}.k-found p{margin:4px 8px;opacity:.7}' +
        '.k-paste{padding:3px 0 5px}.k-paste .k-head{display:flex;align-items:center;gap:8px;padding:2px 20px 2px 8px}.k-paste .k-head .k-ic{margin:0;position:static;flex:none}.k-row{display:flex;gap:4px;padding:0 4px}.k-row button{width:32px;height:32px;padding:3px;border:1px solid transparent;border-radius:3px;background:none;color:var(--text-normal)}.k-row button:hover{background:var(--highlight-button-hover);border-color:var(--border-regular-control)}.k-paste.disabled{opacity:.4}.k-paste.disabled button{pointer-events:none}' +
        '.k-font .box{padding:14px 16px 4px}.k-font .k-cols{display:flex;gap:10px}.k-font input[type=text],.k-font select{display:block;width:100%;box-sizing:border-box;border:1px solid var(--border-regular-control);background:var(--background-normal);color:var(--text-normal);padding:2px 5px;border-radius:2px;outline:0}.k-font input[type=text]{height:24px;margin:3px 0}.k-font select{height:112px}.k-font select.k-tall{height:142px;margin-top:3px}.k-font .k-part{margin-top:12px}.k-colors button{width:20px;height:20px;margin:0 3px 0 0;border:1px solid #888;border-radius:2px;color:#fff;font-size:11px;padding:0;vertical-align:middle}.k-colors button.on{outline:2px solid var(--border-control-focus);outline-offset:1px}' +
        '.k-checks{display:grid;grid-template-columns:1fr 1fr 1fr;gap:6px}.k-checks b{grid-column:1/4}.k-checks label{font-weight:normal;margin:0;display:flex;align-items:center;gap:5px}.k-checks input{margin:0}.k-preview{margin-top:14px;height:74px;display:flex;align-items:center;justify-content:center;background:#fff;color:#000;border:1px solid var(--border-regular-control);overflow:hidden;white-space:nowrap}' +
        '.k-read{position:fixed;right:60px;bottom:44px;z-index:9000;display:flex;align-items:center;gap:10px;padding:9px 14px;border-radius:6px;background:var(--background-normal);color:var(--text-normal);border:1px solid var(--border-regular-control);box-shadow:0 4px 16px rgba(0,0,0,.3)}.k-read span{display:flex}.k-read button{border:1px solid var(--border-regular-control);background:none;color:inherit;border-radius:3px;padding:3px 10px}.k-read button:hover{background:var(--highlight-button-hover)}';

    function start() {
        try { ctrl = DE.getController('DocumentHolder'); view = ctrl.documentHolder; api = ctrl.api; } catch (e) {}
        if (!api || !view || !view.textMenu || !view.tableMenu || !view.pictureMenu) { if (++tries < 1500) setTimeout(start, 200); return; }      // a file that is only viewed never makes these menus
        U = Common.UI;
        var st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
        if (view.textMenu.rendered || view.tableMenu.rendered || view.pictureMenu.rendered) return;      // already drawn in the old order: leave it
        speechSynthesis.getVoices();        // Windows gives the list a moment later
        build(view.textMenu, { cut: 'menuParaCut', copy: 'menuParaCopy', paste: 'menuParaPaste', print: 'menuParaPrint', para: 'menuParagraphAdvanced', comment: 'menuAddCommentPara', addLink: 'menuAddHyperlinkPara', accept: 'menuParaAccept', reject: 'menuParaReject', links: ['menuEditHyperlinkPara'], style: 'menuStyleSave', font: true, equation: 18 });
        build(view.tableMenu, { cut: 'menuTableCut', copy: 'menuTableCopy', paste: 'menuTablePaste', print: 'menuTablePrint', para: 'menuParagraphAdvancedInTable', comment: 'menuAddCommentTable', addLink: 'menuAddHyperlinkTable', accept: 'menuTableAccept', reject: 'menuTableReject', links: ['menuEditHyperlinkTable'], style: 'menuStyleSaveInTable', font: true, equation: 10 });
        build(view.pictureMenu, { cut: 'menuImgCut', copy: 'menuImgCopy', paste: 'menuImgPaste', print: 'menuImgPrint', para: '', comment: '', addLink: '', accept: 'menuImgAccept', reject: 'menuImgReject', links: [], style: '', font: false, equation: 0 });
        ['addEquationMenu', 'clearEquationMenu'].forEach(function (f) {
            var was = view[f]; if (!was) return;
            view[f] = function (menu, index) { return was.call(this, menu, menu && menu.k && menu.k.before ? menu.items.indexOf(menu.k.before) + 1 : index); };
        });
        window.addEventListener('beforeunload', stopReading);
    }
    start();
})();
