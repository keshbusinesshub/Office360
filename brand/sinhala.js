/* OFFICE 360: help for Sinhala and Tamil.
   1. Words in Sinhala, Tamil and the other letters of the region were checked with the English
      dictionary and all got a red line. There is no dictionary for them here, so they are not marked.
      The same for Japanese, Chinese and Urdu. Korean, Russian and Arabic letters have dictionaries: they are
      marked only when the text has such a language, not when it is English text.
   2. The font for these letters was loaded at the first letter typed, and letters typed in that moment were lost
      (one key of a Sinhala keyboard can send three). It is loaded just after the document has
      opened (0.1 s; during opening it kept the loading picture on the screen 0.4 to 0.9 s longer). */
(function () {
    var other = /[\u0900-\u0dff\u3005-\u30ff\u3400-\u9fff\uf900-\ufaff\uff66-\uff9f\ud840-\ud8bf\u0679\u067e\u0686\u0688\u0691\u0698\u06a9\u06af\u06ba\u06be\u06c1-\u06c3\u06cc\u06d2\u06d3]/, answer,  // the last ones: letters of Urdu that Arabic does not use
        some = [                                                     // letters, and the languages (low 10 bits of the Windows number) that have a dictionary for them
            [/[\u1100-\u11ff\u3130-\u318f\uac00-\ud7a3]/, [0x12]],                                            // Korean
            [/[\u0400-\u052f]/, [0x19, 0x22, 0x02, 0x1a, 0x3f, 0x50, 0x43]],                                  // Russian, Ukrainian, Bulgarian, Serbian, Kazakh, Mongolian, Uzbek
            [/[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufefc]/, [0x01]]];                              // Arabic
    function noDictionary(word, lang) {
        if (other.test(word)) return true;
        return typeof lang === 'number' && some.some(function (s) { return s[0].test(word) && s[1].indexOf(lang & 1023) < 0; });
    }
    function checked(data) {
        try {
            var text = typeof data === 'string', d = text ? JSON.parse(data) : data, i;
            if (d && d.usrCorrect && d.usrWords) {
                for (i = 0; i < d.usrWords.length; i++) if (noDictionary(d.usrWords[i], d.usrLang && d.usrLang[i])) d.usrCorrect[i] = true;
                data = text ? JSON.stringify(d) : d;
            }
        } catch (e) { }
        try { return answer.call(this, data); }
        catch (e) {      // the last step draws the checked paragraph again: when Undo has taken it away meanwhile (a table made by a script) there is nothing to draw,
            if (!(d && d.usrCorrect)) throw e;      // and the error closed the document for editing
        }
    }
    Object.defineProperty(window, 'asc_nativeOnSpellCheck', {
        configurable: true, enumerable: true,
        get: function () { return answer ? checked : undefined; },
        set: function (f) { answer = f; }
    });

    var tries = 0, timer = setInterval(function () {
        var api = window.Asc && window.Asc.editor, m;
        if (++tries > 600) clearInterval(timer);
        if (!api || !api.asc_registerCallback) return;
        clearInterval(timer);
        api.asc_registerCallback('asc_onDocumentContentReady', function () { setTimeout(load, 300); });
        function load() {
            try {
                m = /AscFonts\.(\w+)\.(\w+)\(\w+,\s*this,/.exec(String(api.pluginMethod_ReplaceTextSmart));
                if (!m) return;
                var busy = window.AscFonts[m[1]].Bsc;                    // letters somebody types right now are waiting for a font: let them go first
                if (busy && busy.hSb) { setTimeout(load, 300); return; }
                window.AscFonts[m[1]][m[2]]('\u0DC1\u0DCA\u200D\u0DBB\u0DD3\u0BA4\u0BAE\u0BBF\u0BB4\u0BCD', api, function () { window.o360SinhalaReady = true; });
            } catch (e) { }
        }
    }, 100);
})();

/* OFFICE 360: no lost letters while a font is loading.
   The first letter of a writing system that the document does not have yet (Urdu, Korean...) makes the engine load a font.
   Until it is there the engine refuses every key, so the letters typed in that moment were lost. They wait here now
   and go to the engine in the same order when the font is ready. Ctrl keys and input methods of Windows are left alone. */
(function () {
    var fonts, waiting = [], timer = 0, since = 0, own = false, taken = false;
    function loading() {                                             // the engine keeps what it does after loading as a pair {object, function}
        var api, m, k, v, a;
        if (!fonts) {
            api = window.Asc && window.Asc.editor;
            m = api && api.pluginMethod_ReplaceTextSmart && /AscFonts\.(\w+)\.\w+\(\w+,\s*this,/.exec(String(api.pluginMethod_ReplaceTextSmart));
            if (!m || !(fonts = window.AscFonts && window.AscFonts[m[1]])) return false;
        }
        for (k in fonts) {
            v = fonts[k];
            if (!v || typeof v !== 'object' || Array.isArray(v) || !Object.prototype.hasOwnProperty.call(fonts, k)) continue;
            a = Object.keys(v);
            if (a.length === 2 && (typeof v[a[0]] === 'function' || typeof v[a[1]] === 'function')) return true;
        }
        return false;
    }
    function give() {
        var w, e;
        while (waiting.length) {
            if (loading() && Date.now() - since < 10000) return;     // the next letter can need one more font
            w = waiting.shift(); since = Date.now();
            own = true;
            // what the browser does: a letter goes into the hidden text box, unless the engine has used the key already
            try {
                if (w.type === 'text') {
                    if (taken) continue;
                    w.target['value' in w.target ? 'value' : 'textContent'] += w.data;
                    w.target.dispatchEvent(new Event('input', { bubbles: true }));
                } else {
                    e = new KeyboardEvent(w.type, w);
                    ['keyCode', 'which', 'charCode'].forEach(function (n) { Object.defineProperty(e, n, { value: w[n] }); });
                    taken = !w.target.dispatchEvent(e) && w.type === 'keydown';
                }
            } finally { own = false; }
        }
        clearInterval(timer); timer = 0;
    }
    function hold(e) {
        if (own || e.isComposing || e.keyCode === 229 || !e.target || e.target.id !== 'area_id') return;
        if ((e.ctrlKey || e.metaKey) && !e.altKey) return;
        if (!waiting.length && !loading()) return;
        if (!waiting.length) since = Date.now();
        if (!timer) timer = setInterval(give, 10);
        if (e.type === 'beforeinput' && (!e.cancelable || e.inputType !== 'insertText' || !e.data)) return;
        e.stopImmediatePropagation();
        if (e.type === 'keypress') return;                           // the letter itself comes next, in "beforeinput" (the key knows only half of an emoji)
        if (e.type === 'beforeinput') { e.preventDefault(); waiting.push({ type: 'text', target: e.target, data: e.data }); return; }
        if (!(e.key && [...e.key].length === 1 || e.keyCode === 231)) e.preventDefault();      // Enter, Backspace...: nothing else may happen now
        waiting.push({ type: e.type, target: e.target, key: e.key, code: e.code, location: e.location, repeat: e.repeat, shiftKey: e.shiftKey,
            ctrlKey: e.ctrlKey, altKey: e.altKey, metaKey: e.metaKey, keyCode: e.keyCode, which: e.which, charCode: e.charCode, bubbles: true, cancelable: true });
    }
    ['keydown', 'keypress', 'beforeinput', 'keyup'].forEach(function (t) { window.addEventListener(t, hold, true); });
})();
