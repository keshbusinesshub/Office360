/* OFFICE 360: warn before a file with macros is saved. Every save of the Word, Excel and PowerPoint editors goes through
   AscDesktopEditor.LocalFileSave(param, password, info, type, options). Tested 2026-12-25, three groups:
   - .xlsm .docm .dotm .potm .ppsm: the program opens "Save As"; the new file has no macros, the original stays as it was.
   - .pptm .xltm: the program writes into the same file; the macro code stays but buttons lose their link to it.
     So the first save of such a file is turned into "Save As" ("saveas=true;"), until the user works in a copy.
   - .xls .xlt .xlsb .doc .dot .ppt .pot .pps: these can have macros or not, so the file on the disk is checked and only a file with macros gives the message.
     Macros are always lost. Word and PowerPoint files open "Save As"; .xls .xlt .xlsb would be written over the original, so they are turned into "Save As" too.
   Password: files saved as .xls, .xlt or a text type (.csv .txt .rtf .html .md .fb2 .epub) never get one, so a locked file would lose it (the editor passes the password to every save).
     A locked file of these types gives a message and "Save As" first; another locked file saved as .xls gives a message afterwards,
     because its type is chosen in "Save As". (.xlsb .xltm .pptm .ppsx keep the password: fix_save_passwords in build.py.)
     PDF/A files and pictures cannot have a password either; they give a message after saving, every time, because every export is a new file.
   A locked .xlsb .ppt .pot .pps is encrypted, so its macros cannot be seen: "may be lost".
   "Save As" has its own Cancel button and follows every time, so the message only needs OK (this also works while closing the window). */
(function () {
    var open = false, tries = 0, original = null, hide = document.createElement('style');
    var kinds = { x: ['xlsx', 'Microsoft Excel'], d: ['docx', 'Microsoft Word'], p: ['pptx', 'Microsoft PowerPoint'] };
    // Does a binary file have macros? .xls .xlt .doc .dot: the file's directory (128-byte entries) has one named "_VBA_PROJECT";
    // .xlsb is a zip whose list of files names "vbaProject.bin" as plain text;
    // .ppt .pot .pps: the document has a VBAInfoContainer with a VBAInfoAtom that says "has macros" ([MS-PPT] 2.4.10, 2.4.11).
    function hasOldMacros(bytes) {
        function find(list, test) {
            for (var i = bytes.indexOf(list[0]); i !== -1; i = bytes.indexOf(list[0], i + 1)) {
                for (var j = 1; j < list.length && bytes[i + j] === list[j]; j++) {}
                if (j === list.length && test(i)) return true;
            }
            return false;
        }
        var name = [], part = 'vbaProject.bin'.split('').map(function (c) { return c.charCodeAt(0); });
        if (bytes[0] === 0x50 && bytes[1] === 0x4B) return find(part, function () { return true; });      // zip
        function entry(text) {      // a name in the file's directory
            name = []; text.split('').forEach(function (c) { name.push(c.charCodeAt(0), 0); });
            return find(name, function (i) { return i % 128 === 0; });
        }
        // a locked .ppt says so in its "Current User" part ([MS-PPT] 2.3.2: headerToken)
        if (entry('EncryptedPackage') || find([0xF6, 0x0F], function (i) { return [0x14, 0, 0, 0, 0xDF, 0xC4, 0xD1, 0xF3].every(function (v, n) { return bytes[i + 6 + n] === v; }); })) { hidden = true; return false; }
        return entry('_VBA_PROJECT') ||
               find([0x1F, 0, 0xFF, 3, 0x14, 0, 0, 0, 2, 0, 0, 4, 0x0C, 0, 0, 0], function (i) { return bytes[i + 20] === 1; });
    }
    // Read the old file once, soon after it is opened. oldMacros: false = none, true = has macros (or the file could not be read)
    var oldMacros = false, hidden = false;      // hidden: a locked file, nobody can tell
    function checkOld(d, left) {
        var path = '';
        try { path = String(d.LocalFileGetSourcePath() || ''); } catch (e) {}
        if (!path) { if (left) setTimeout(function () { checkOld(d, left - 1); }, 200); return; }
        if (original === null) original = path;
        if (!/\.(xls|xlt|xlsb|doc|dot|ppt|pot|pps)$/i.test(path)) return;
        oldMacros = true;       // the path goes into an address, so signs like # and % and Sinhala letters must be encoded
        d.loadLocalFile(path.split('/').map(encodeURIComponent).join('/'), function (bytes) { oldMacros = !bytes || !bytes.length || hasOldMacros(bytes); });
    }
    // What to do when a save has ended. "changed" below also cancels a close that is under way, so finish it when the file is
    // saved (not after Cancel or an error)
    var after = null, hooked = false, told = '';      // told: the file and password the user already knows about
    function noPassword(ext) { return /^(xls|xlt|csv|txt|rtf|html?|md|fb2|epub)$/.test(ext); }
    function lockable(ext) { return /^(xls|xlt|csv)$/.test(ext) ? 'xlsx' : 'docx'; }      // the type to choose instead
    // A finished PDF or picture answers with its file type instead of 0 (fix_export_type in build.py); cancel is 1, an error is 2.
    // Ordinary .pdf files (0x201) and PDF forms keep the password, so they give no message.
    // The PDF editor answers this way for text types too, because it keeps working in the PDF.
    function exported(type) {
        if (type === 0x209) return 'PDF/A';
        var text = { 0x44: '.rtf', 0x45: '.txt', 0x46: '.html', 0x48: '.epub', 0x49: '.fb2', 0x5C: '.md' }[type];
        if (text) return text;
        return type & 0x400 ? { 0x401: 'JPG', 0x405: 'PNG' }[type] || 'image' : '';
    }
    function hookEnd(d) {
        var end = window.DesktopOfflineAppDocumentEndSave;
        if (hooked || !end) return;
        hooked = true;
        window.DesktopOfflineAppDocumentEndSave = function (error) {
            var r = end.apply(this, arguments), job = after, path = '';
            after = null;
            if (job && job.password && exported(error)) {
                var kind = exported(error), pdfa = kind === 'PDF/A', text = kind.charAt(0) === '.';
                Common.UI.warning({
                    title: 'This file has no password',
                    msg: (text ? '<b>' + kind + '</b> files cannot have a password, so anyone can open the file you just saved.' :
                          pdfa ? 'PDF/A files cannot have a password, so anyone can open the file you just saved.' :
                                 'Pictures cannot have a password, so anyone can open the <b>' + kind + '</b> pictures you just saved.') + '<br><br>' +
                         'To keep the password, use <b>Save As</b> again and choose <b>' + (text ? '.docx' : 'Portable Document (*.pdf)') + '</b>' + (pdfa ? ', not PDF/A' : '') +
                         '. Then delete the ' + (pdfa || text ? 'file' : 'pictures') + ' without a password.',
                    buttons: ['ok']
                });
            }
            if (error != 0 || !job) return r;
            oldMacros = hidden = false;      // this window now works in a file that OFFICE 360 wrote: no old macros left in it
            try { path = String(d.LocalFileGetSourcePath() || ''); } catch (e) {}
            var close = function () { if (job.closing) setTimeout(function () { d.execCommand('editor:event', JSON.stringify({ action: 'file:close' })); }, 300); };
            var ext = path.split('.').pop().toLowerCase();
            if (!job.password || !noPassword(ext)) { close(); return r; }
            var known = told === path + '|' + job.password || job.warned;
            told = path + '|' + job.password;
            if (known) { close(); return r; }
            var esc = document.createElement('i'); esc.textContent = path.split(/[\\/]/).pop();
            Common.UI.warning({
                title: 'This file has no password',
                msg: 'OFFICE 360 cannot put a password on <b>.' + ext + '</b> files, so anyone can open <b>' + esc.innerHTML + '</b>.<br><br>' +
                     'To keep the password, use <b>Save As</b> again and choose <b>.' + lockable(ext) + '</b>. Then delete the file without a password.',
                buttons: ['ok'], callback: close
            });
            return r;
        };
    }
    // The program calls AscDesktopEditor_Save only when the user closes the window and answers "Yes" to saving.
    var byClose = false;
    function hookClose(left) {
        var ask = window.AscDesktopEditor_Save;
        if (!ask) { if (left) setTimeout(function () { hookClose(left - 1); }, 100); return; }
        window.AscDesktopEditor_Save = function () { byClose = true; try { return ask.apply(this, arguments); } finally { byClose = false; } };
    }
    function install() {
        var d = window.AscDesktopEditor;
        if (!d || !d.LocalFileSave) { if (++tries < 600) setTimeout(install, 100); return; }
        checkOld(d, 600); hookClose(600);
        var save = d.LocalFileSave, changed = function (v) { if (d.onDocumentModifiedChanged) d.onDocumentModifiedChanged(v); };
        d.LocalFileSave = function (param, password, info, type, options) {
            var closing = byClose;
            var self = this, args = [].slice.call(arguments), warned = false, go = function () {
                hookEnd(d);
                after = isPrint ? null : { closing: closing && warned, password: password || '', warned: warned && isLost };
                return save.apply(self, args);
            };
            var path = '';
            try { path = String(d.LocalFileGetSourcePath() || ''); } catch (e) {}
            if (original === null) original = path;
            var file = path.split(/[\\/]/).pop(), ext = file.split('.').pop().toLowerCase();
            var isMacro = /^(xlsm|xltm|docm|dotm|pptm|potm|ppsm)$/.test(ext), isKept = ext === 'pptm' || ext === 'xltm';
            var isOld = oldMacros && path === original && /^(xls|xlt|xlsb|doc|dot|ppt|pot|pps)$/.test(ext);
            var isPrint = /"isPrint":true/.test(options || '') || (type & 0x600);      // printing, PDF or picture: nobody expects macros there
            var isHidden = hidden && path === original && /^(xlsb|ppt|pot|pps)$/.test(ext);
            var isLost = !!password && noPassword(ext) && told !== path + '|' + password;
            if (!(isMacro || isOld || isHidden || isLost) || isPrint || !(window.Common && Common.UI && Common.UI.warning)) return go();
            if (isKept && path !== original && !/saveas=true/.test(param || '')) return go();      // already a copy
            if (open) return;
            open = warned = true;
            hide.textContent = '.asc-loadmask-body,.asc-loadmask{opacity:0!important;pointer-events:none!important}'; document.head.appendChild(hide);      // the "Saving" box would cover the text and catch the mouse clicks on OK
            changed(true);       // the program marks the file as saved when saving starts; closing the window now must still ask
            var k = kinds[ext.charAt(0)] || [], esc = document.createElement('i'); esc.textContent = file;
            if ((isKept || ext === 'xlsb' || noPassword(ext)) && !/saveas=true/.test(param || '')) args[0] = (param || '') + 'saveas=true;';
            var name = '<b>' + esc.innerHTML + '</b>', gap = '<br><br>', title = 'Macros will not be saved', msg;
            var cancel = 'click <b>Cancel</b> there and edit the file in ' + k[1] + '.';
            if (isKept) {
                title = 'Macros may stop working';
                msg = 'OFFICE 360 does not fully support macros. After saving, buttons will no longer start their macros.' + gap +
                      'To keep your original file ' + name + ' safe, save a copy with a new name in the next window. ' +
                      'Only a <b>.' + ext + '</b> copy keeps the macro code.' + gap + 'If you need the macros, ' + cancel;
            } else if (isMacro) {
                msg = 'OFFICE 360 cannot keep macros. The new file you save will not have them.' + gap +
                      'Your original file ' + name + ' stays unchanged and keeps its macros.' + gap +
                      'In the next window, save as <b>.' + k[0] + '</b> to continue without macros. If you need the macros, ' + cancel;
            } else {
                msg = isOld ? 'OFFICE 360 cannot keep macros. The new file you save will not have them.' + gap :
                      isHidden ? 'This file is locked, so OFFICE 360 cannot check it for macros. If it has macros, the new file will not have them.' + gap : '';
                if (isHidden) title = 'Macros may be lost';
                if (isLost) {
                    title = isOld ? 'Macros and password will not be saved' : 'Password will not be saved';
                    msg += 'OFFICE 360 cannot put a password on <b>.' + ext + '</b> files: anyone could open the new file. ' +
                           'To keep the password, choose <b>.' + lockable(ext) + '</b> in the next window.' + gap;
                }
                msg += 'To keep your original file ' + name + (isOld ? ' and its macros' : ' unchanged') + ', save with a new name in the next window.' +
                       (isOld || isHidden ? gap + 'If you need the macros, ' + cancel : '');
            }
            Common.UI.warning({
                title: title,
                msg: msg,
                buttons: ['ok'],
                callback: function () { open = false; hide.remove(); changed(false); go(); }
            });
        };
    }
    install();
})();
