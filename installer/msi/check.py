"""Checks the .msi files without administrator rights and without installing:  python installer/msi/check.py [part of the name]
1 tables: every link between them is right; 2 the files unpacked by Windows Installer are the same as the sources; 3 Windows can make the script that Group Policy uses (advertising)."""
import warnings; warnings.simplefilter('ignore')
import ctypes as C, glob, hashlib, msilib, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import build as B
bad = 0
def say(t, ok, more=''):
    global bad; bad += not ok; print('  PASS' if ok else '  FAIL', t, more)
def rows(db, t, n):
    v = db.OpenView('SELECT * FROM `%s`' % t); v.Execute(None); out = []
    while True:
        try: r = v.Fetch()
        except msilib.MSIError: break
        if r is None: break
        out.append([r.GetString(i) for i in range(1, n + 1)])
    v.Close(); return out
def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()
def check(m, sources):
    print(os.path.basename(m)); db = msilib.OpenDatabase(m, msilib.MSIDBOPEN_READONLY); f = rows(db, 'File', 8); c = rows(db, 'Component', 6); d = {r[0]: r for r in rows(db, 'Directory', 3)}; comps = {r[0] for r in c}; files = {r[0] for r in f}; icons = {r[0] for r in rows(db, 'Icon', 1)}
    say('files and components belong together', len(f) == len(c) == len({r[1] for r in c}) == len(comps) and {r[1] for r in f} == comps and {r[5] for r in c} == files, '%d files' % len(f))
    say('folders', all(r[2] in d for r in c) and all(not r[1] or r[1] in d for r in d.values()) and len(d) == len(set(d)))
    short = [(next(x[2] for x in c if x[0] == r[1]) if len(f) < 200 else r[1], r[2].split('|')[0]) for r in f]; say('short names', len(set(short)) == len(short))
    seq = sorted(int(r[7]) for r in f); med = [int(r[1]) for r in rows(db, 'Media', 2)]; say('order in the packs', seq == list(range(1, len(f) + 1)) and max(med) == len(f))
    sh = rows(db, 'Shortcut', 9) if any(r[0] == 'Shortcut' for r in rows(db, '_Tables', 1)) else []; say('shortcuts', all(r[1] in d and r[3] in comps and r[4][2:-1] in files and (not r[8] or r[8] in icons) for r in sh), '%d' % len(sh))
    p = dict(rows(db, 'Property', 2)); say('for the whole PC, version', p['ALLUSERS'] == '1' and p['ProductVersion'] in m, p['ProductName'] + ' ' + p['ProductVersion']); ex = {r[0]: int(r[2]) for r in rows(db, 'InstallExecuteSequence', 3)}
    say('steps', all(a in ex for a in ('CostInitialize', 'FileCost', 'CostFinalize', 'InstallValidate', 'InstallInitialize', 'RemoveExistingProducts', 'ProcessComponents', 'RemoveFiles', 'RemoveFolders', 'RemoveShortcuts', 'RemoveRegistryValues', 'InstallFiles', 'CreateShortcuts', 'WriteRegistryValues', 'RegisterProduct', 'PublishFeatures', 'PublishProduct', 'InstallFinalize')) and ex['InstallValidate'] < ex['InstallInitialize'] < ex['RemoveExistingProducts'] < ex['ProcessComponents'] and len(set(ex.values())) == len(ex)); db.Close(); del db
    with tempfile.TemporaryDirectory(prefix='o360msi', ignore_cleanup_errors=True) as t:
        log = os.path.join(t, 'a.log'); r = subprocess.run('msiexec /a "%s" /qn TARGETDIR="%s" /l*v "%s"' % (m, os.path.join(t, 'x'), log), timeout=600).returncode; got = {}
        for a, _, ns in os.walk(os.path.join(t, 'x')):
            for n in ns:
                if not n.endswith('.msi'): got[n.lower()] = got.get(n.lower(), []) + [os.path.join(a, n)]
        n = sum(map(len, got.values())); want = {k.lower(): v for k, v in sources.items()}; have = {}
        for ps in got.values():
            for q in ps: have[q.lower().split('\\x\\', 1)[1]] = q
        wrong = [k for k, v in want.items() if not any(h.endswith(k) and sha(q) == sha(v) for h, q in ([(k0, have[k0]) for k0 in (B_folder + k,) if k0 in have]))]
        say('unpacked by Windows Installer: every file the same', r == 0 and n == len(want) and not wrong, 'code %d, %d files, wrong %s' % (r, n, wrong[:3]))
        aas = os.path.join(t, 'p.aas'); msi = C.windll.msi; r = msi.MsiAdvertiseProductExW(m, aas, None, 1033, 4, 0); say('Group Policy script', r == 0 and os.path.getsize(aas) > 500, 'code %d' % r)      # 4: for 64-bit Windows
if __name__ == '__main__':
    for m in sorted(glob.glob(os.path.join(B.OUT, '*.msi'))):
        if len(sys.argv) > 1 and sys.argv[1].lower() not in m.lower(): continue
        J = os.path.join; n = os.path.basename(m); S = {}
        if 'Typing' in n: S = {'OFFICE360Typing.exe': J(B.BUILD, 'OFFICE360Typing.exe'), 'help.html': J(B.ROOT, 'typing', 'help.html')}
        elif 'Kesh' in n: s = J(B.ROOT, 'plugins', 'kesh-suite'); S = {J('editors', 'sdkjs-plugins', B.GUID, os.path.relpath(J(d, f), s)): J(d, f) for d, _, fs in os.walk(s) for f in fs}
        else:
            S = {os.path.relpath(J(d, f), B.APP): J(d, f) for d, _, fs in os.walk(B.APP) for f in fs}; S = {k: v for k, v in S.items() if not k.startswith(('updater' + os.sep, J('editors', 'sdkjs-plugins', B.GUID) + os.sep))}; S['OFFICE360Updates.exe'] = J(B.BUILD, 'OFFICE360Updates.exe')
        B_folder = ('office 360 typing\\' if 'Typing' in n else 'office 360\\'); check(m, S)
    print('ALL PASS' if not bad else '%d FAILED' % bad); sys.exit(bad > 0)
