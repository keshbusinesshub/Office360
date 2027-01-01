"""Makes the .msi files for companies (Group Policy, Intune, SCCM: silent, for the whole PC) in dist/msi:
OFFICE 360 without Kesh Ultimate Suite, OFFICE 360 Typing, and Kesh Ultimate Suite. Run after brand/build.py:  python installer/msi/build.py [office] [typing] [suite]
Needs Python 3.11 or 3.12 (msilib) and downloads/w64devkit. Only standard Windows Installer tables, no scripts inside. Packed parts are kept in downloads/msi-cache.
Versions come from installer/setup.ps1, typing/typing.c and plugins/kesh-suite/config.json. Raise them for every .msi you give away: Windows takes the same version for the same product."""
import warnings; warnings.simplefilter('ignore')
import concurrent.futures as cf, ctypes as C, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time, uuid
import msilib, msilib.schema, msilib.sequence
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); J = os.path.join; APP = J(ROOT, 'app'); OUT = J(ROOT, 'dist', 'msi'); CACHE = J(ROOT, 'downloads', 'msi-cache'); BIN = J(ROOT, 'downloads', 'w64devkit', 'w64devkit', 'bin'); BUILD = J(HERE, 'build')
NS = uuid.UUID('6f0f2c1e-6d0e-4a67-9f43-4b4553484d53'); uid = lambda *a: '{%s}' % str(uuid.uuid5(NS, '|'.join(a))).upper()      # never change NS: the next version would not find the old one
GUID = '{8E1C5A60-7D0B-4B7E-9C36-4B45534B5355}'; rd = lambda *p: open(J(ROOT, *p), encoding='utf-8-sig').read()
OFFICE = re.search(r"\$Version = '([\d.]+)'", rd('installer', 'setup.ps1'))[1]; TYPING = re.search(r'#define VERSION L"([\d.]+)"', rd('typing', 'typing.c'))[1]; SUITE = json.loads(rd('plugins', 'kesh-suite', 'config.json'))['version'] if os.path.isfile(J(ROOT, 'plugins', 'kesh-suite', 'config.json')) else None      # the public source has no plugins/: then no suite .msi
TYPES = dict(Document=('docx', 'doc', 'odt', 'rtf', 'dotx'), Spreadsheet=('xlsx', 'xls', 'ods', 'csv', 'xltx'), Presentation=('pptx', 'ppt', 'odp', 'potx', 'ppsx'), PDF=('pdf',)); ICON = dict(Document='document', Spreadsheet='sheet', Presentation='slides', PDF='pdf'); NEW = dict(Document='word', Spreadsheet='cell', Presentation='slide', PDF='form')      # the same as in setup.ps1

def compile_(out, c, rc, cwd, *more):
    env = dict(os.environ, PATH=BIN + os.pathsep + os.environ['PATH']); os.makedirs(BUILD, exist_ok=True); res = J(BUILD, os.path.basename(out) + '.res'); run = lambda *a: subprocess.check_call([J(BIN, a[0] + '.exe'), *a[1:]], cwd=cwd, env=env)
    run('windres', '-DMANAGED', '-O', 'coff', rc, res); run('gcc', '-O2', '-s', '-static', '-mwindows', '-w', '-DMANAGED', '-DUNICODE', '-D_UNICODE', '-o', out, c, res, *more, '-lgdi32', '-lole32', '-loleaut32', '-loleacc', '-luuid', '-lshlwapi', '-lshell32', '-ladvapi32', '-lcomctl32')

def version(p):
    """file version and language, or (None, None): Windows Installer needs them to know which file is newer"""
    v = C.windll.version; n = v.GetFileVersionInfoSizeW(p, None)
    if not n: return None, None
    b = C.create_string_buffer(n); v.GetFileVersionInfoW(p, 0, n, b); q = C.c_void_p(); l = C.c_uint()
    if not v.VerQueryValueW(b, '\\', C.byref(q), C.byref(l)): return None, None
    f = C.cast(q, C.POINTER(C.c_uint32)); ms, ls = f[2], f[3]; lang = '0'
    if v.VerQueryValueW(b, '\\VarFileInfo\\Translation', C.byref(q), C.byref(l)) and l.value >= 4: lang = str(C.cast(q, C.POINTER(C.c_uint16))[0])
    return '%d.%d.%d.%d' % (ms >> 16, ms & 65535, ls >> 16, ls & 65535), lang
class HashInfo(C.Structure): _fields_ = [('size', C.c_uint32), ('h', C.c_int32 * 4)]
def filehash(p):
    h = HashInfo(C.sizeof(HashInfo)); r = C.windll.msi.MsiGetFileHashW(p, 0, C.byref(h)); assert r == 0, (p, r); return tuple(h.h)

class Package:
    def __init__(s, name, ver, file, maker, about, folder):
        s.name, s.ver, s.out, s.maker, s.about = name, ver, J(OUT, file), maker, about; s.files = []; s.rows = {}; s.dirs = {}; s.comp = {}; s.short = {}; s.folder = folder
        s.add('Directory', ('TARGETDIR', None, 'SourceDir'), ('ProgramFiles64Folder', 'TARGETDIR', '.'), ('ProgramMenuFolder', 'TARGETDIR', '.'), ('DesktopFolder', 'TARGETDIR', '.'), ('INSTALLDIR', 'ProgramFiles64Folder', s.sn('p', folder, 'OFFICE') + '|' + folder)); s.dirs[''] = 'INSTALLDIR'
        s.add('Feature', ('Main', None, name, about, 1, 1, 'INSTALLDIR', 24))      # 24: always on this PC, not "later"
    def add(s, table, *rows): s.rows.setdefault(table, []).extend(rows)
    def sn(s, where, long, stem='F', ext=''):
        """an old 8.3 name that is free in this folder"""
        k = s.short.setdefault(where, set()); i = 0
        while True:
            n = (stem[:8 - len(str(i))] + str(i) if i else stem[:8]) + ext; i += 1
            if n not in k: k.add(n); return n
    def dir(s, rel):
        if rel in s.dirs: return s.dirs[rel]
        up, n = os.path.split(rel); parent = s.dir(up); d = 'd' + hashlib.md5(rel.lower().encode()).hexdigest()[:20]; s.dirs[rel] = d; s.add('Directory', (d, parent, s.sn(parent, n, 'D') + '|' + n)); return d
    def file(s, src, rel, known=None):
        """one component for each file: repair and removal are then exact"""
        h = hashlib.md5(rel.lower().encode()).hexdigest()[:24]; fid = known or 'f' + h; cid = 'c' + h; d = s.dir(os.path.dirname(rel)); n = os.path.basename(rel); ext = re.sub('[^A-Z0-9]', '', os.path.splitext(n)[1].upper())[:3]
        s.add('Component', (cid, uid('component', s.folder, rel.lower()), d, 256, None, fid)); s.add('FeatureComponents', ('Main', cid)); s.comp[rel] = cid; s.files.append([fid, cid, s.sn(d, n, 'F', '.' + ext if ext else '') + '|' + n, src, n]); return fid
    def reg(s, comp, key, name, value): s.add('Registry', ('r%d' % len(s.rows.get('Registry', ())), 2, key, name, value, comp))
    def link(s, comp, d, name, target, args=None, icon=None, about=None): s.add('Shortcut', ('s%d' % len(s.rows.get('Shortcut', ())), d, s.sn(d, name, 'L', '.LNK') + '|' + name, comp, target, args, about, None, icon, 0 if icon else None, None, None))
    def pack(s, n, group, tmp):
        h = hashlib.sha256(b'msi-lzx21')
        for f in group: h.update(f[0].encode() + b'\0' + hashlib.sha256(open(f[3], 'rb').read()).digest())
        kept = J(CACHE, h.hexdigest()[:32] + '.cab')
        if os.path.exists(kept): os.utime(kept); return kept
        ddf = J(tmp, '%d.ddf' % n)
        with open(ddf, 'w', encoding='mbcs') as o:
            o.write('.OPTION EXPLICIT\n.Set CabinetNameTemplate=%d.cab\n.Set DiskDirectoryTemplate="%s"\n.Set MaxDiskSize=0\n.Set MaxDiskFileCount=0\n.Set FolderFileCountThreshold=0\n.Set FolderSizeThreshold=0\n.Set CabinetFileCountThreshold=0\n.Set Cabinet=on\n.Set Compress=on\n.Set CompressionType=LZX\n.Set CompressionMemory=21\n.Set RptFileName=nul\n.Set InfFileName=nul\n' % (n, tmp))
            for f in group: o.write('"%s" "%s"\n' % (f[3], f[0]))
        r = subprocess.run(['makecab', '/V0', '/F', ddf], cwd=tmp, capture_output=True)
        if r.returncode: raise RuntimeError((r.stdout + r.stderr).decode('mbcs')[-800:])
        shutil.move(J(tmp, '%d.cab' % n), kept + '.part'); os.replace(kept + '.part', kept); return kept
    def save(s, icon):
        t = time.time(); os.makedirs(OUT, exist_ok=True); os.makedirs(CACHE, exist_ok=True)
        fs = sorted(s.files, key=lambda f: (os.path.splitext(f[4])[1].lower(), f[0])); groups = [[]]; size = 0
        for f in fs:
            n = os.path.getsize(f[3])
            if groups[-1] and size + n > 50 << 20: groups.append([]); size = 0
            groups[-1].append(f); size += n
        with tempfile.TemporaryDirectory(prefix='o360msi') as tmp, cf.ThreadPoolExecutor(max(2, (os.cpu_count() or 4) * 2 // 3)) as ex:
            cabs = list(ex.map(lambda a: s.pack(a[0], a[1], tmp), enumerate(groups))); info = list(ex.map(lambda f: version(f[3]), (f for g in groups for f in g))); i = 0
            for g, cab in enumerate(cabs):
                for f in groups[g]:
                    v, l = info[i]; i += 1; s.add('File', (f[0], f[1], f[2], os.path.getsize(f[3]), v, l, 512, i))      # 512: damaged if the check fails ("vital")
                    if not v and os.path.getsize(f[3]): s.add('MsiFileHash', (f[0], 0, *filehash(f[3])))
                s.add('Media', (g + 1, i, None, '#c%d' % (g + 1), None, None))
            code = uid('product', s.name, s.ver); up = uid('upgrade', s.name)
            s.add('Property', ('UpgradeCode', up), ('ALLUSERS', '1'), ('ARPPRODUCTICON', 'app.ico'), ('ARPNOMODIFY', '1'), ('ARPHELPLINK', 'https://office.keshbusinesshub.com/'), ('ARPURLINFOABOUT', 'https://office.keshbusinesshub.com/'), ('ARPCOMMENTS', s.about), ('SecureCustomProperties', 'OLDER;NEWER'), ('MSIFASTINSTALL', '1'), ('INSTALLLEVEL', '1'))
            s.add('Upgrade', (up, None, s.ver, None, 1, None, 'OLDER'), (up, s.ver, None, None, 2, None, 'NEWER'))
            s.add('LaunchCondition', ('NOT NEWER OR Installed', 'A newer version of [ProductName] is already on this PC.')); s.add('Icon', ('app.ico', msilib.Binary(icon)))
            tmpout = s.out + '.part'
            if os.path.exists(tmpout): os.remove(tmpout)
            db = msilib.init_database(tmpout, msilib.schema, s.name, code, s.ver, s.maker); q = msilib.sequence
            skip = {'CCPSearch', 'RMCCPSearch', 'AppSearch', 'ValidateProductID', 'AllocateRegistrySpace'} | {a for a, _, _ in q.InstallExecuteSequence if re.search('ODBC|Service|ComPlus|TypeLib|SelfReg|SelfUnreg|Font|Ini[VW]?|Duplicate|Environment|BindImage|Assembl|Isolate|PatchFiles|MoveFiles', a) and a not in ('InstallInitialize', 'CostInitialize')}
            ex_ = [(a, c, 1501 if a == 'RemoveExistingProducts' else 50 if a == 'FindRelatedProducts' else n) for a, c, n in q.InstallExecuteSequence if a not in skip]
            msilib.add_data(db, 'InstallExecuteSequence', ex_); msilib.add_data(db, 'AdminExecuteSequence', q.AdminExecuteSequence); msilib.add_data(db, 'AdvtExecuteSequence', [a for a in q.AdvtExecuteSequence if 'Assembl' not in a[0]])
            msilib.add_data(db, 'InstallUISequence', [('FindRelatedProducts', None, 50), ('LaunchConditions', None, 100), ('CostInitialize', None, 800), ('FileCost', None, 900), ('CostFinalize', None, 1000), ('ExecuteAction', None, 1300)]); msilib.add_data(db, 'AdminUISequence', [('CostInitialize', None, 800), ('FileCost', None, 900), ('CostFinalize', None, 1000), ('ExecuteAction', None, 1300)])
            for k, rows in s.rows.items(): msilib.add_data(db, k, rows)
            for g, cab in enumerate(cabs):
                v = db.OpenView('INSERT INTO _Streams (Name, Data) VALUES (?, ?)'); r = msilib.CreateRecord(2); r.SetString(1, 'c%d' % (g + 1)); r.SetStream(2, cab); v.Execute(r); v.Close(); db.Commit()
            y = db.GetSummaryInformation(20); I = msilib
            for k, x in ((I.PID_TITLE, 'Installation Database'), (I.PID_SUBJECT, s.name), (I.PID_AUTHOR, s.maker), (I.PID_KEYWORDS, 'Installer'), (I.PID_COMMENTS, s.about), (I.PID_TEMPLATE, 'x64;1033'), (I.PID_REVNUMBER, '{%s}' % str(uuid.uuid4()).upper()), (I.PID_PAGECOUNT, 200), (I.PID_WORDCOUNT, 2), (I.PID_SECURITY, 2), (I.PID_APPNAME, 'installer/msi/build.py')): y.SetProperty(k, x)
            y.Persist(); db.Commit(); db.Close(); del y, v, r, db
        os.replace(tmpout, s.out); print('%s  %d files, %.1f MB, %.0f s\n   product %s  SHA-256 %s' % (s.out, len(s.files), os.path.getsize(s.out) / 1e6, time.time() - t, code, hashlib.sha256(open(s.out, 'rb').read()).hexdigest()), flush=True)

def office():
    p = Package('OFFICE 360', OFFICE, 'OFFICE-360-%s-x64.msi' % OFFICE, 'Kesh Business Hub LLC (based on ONLYOFFICE)', 'Documents, spreadsheets, presentations and PDF, without internet. A modified version of ONLYOFFICE Desktop Editors, licence GNU AGPL v3.', 'OFFICE 360'); skip = ('updater' + os.sep, J('editors', 'sdkjs-plugins', GUID) + os.sep)
    for d, _, names in os.walk(APP):
        for n in names:
            f = J(d, n); r = os.path.relpath(f, APP)
            if not r.startswith(skip): p.file(f, r, {'DesktopEditors.exe': 'main.exe'}.get(r))
    u = J(BUILD, 'OFFICE360Updates.exe'); compile_(u, 'updates.c', 'updates.rc', HERE); p.file(u, 'OFFICE360Updates.exe', 'updates.exe'); c = p.comp['DesktopEditors.exe']
    p.add('Directory', ('MENU', 'ProgramMenuFolder', 'OFFICE360|OFFICE 360'), ('RUN', 'INSTALLDIR', 'run')); p.add('RemoveFile', ('menu', c, None, 'MENU', 2), ('run', c, None, 'RUN', 2))      # their folders go too when they are empty
    for k, ic in dict(ICON, app=None).items(): p.add('Icon', ((ic or 'main') + '.ico', msilib.Binary(J(APP, 'icons', ic + '.ico') if ic else J(APP, 'app.ico'))))
    for d in 'MENU', 'DesktopFolder':
        p.link(c, d, 'OFFICE 360', '[#main.exe]', None, 'main.ico')
        for k in NEW: p.link(c, d, 'New ' + k, '[#main.exe]', '--new:' + NEW[k], ICON[k] + '.ico')
    P = 'Software\\Microsoft\\Windows\\CurrentVersion\\App Paths\\'; p.reg(c, P + 'office360.exe', None, '[#main.exe]')
    for w, a in dict(word360='word', sheet360='cell', slide360='slide', pdf360='form').items(): p.link(c, 'RUN', w, '[#main.exe]', '--new:' + a, 'main.ico'); p.reg(c, P + w + '.exe', None, '[RUN]%s.lnk' % w)
    K = 'Software\\Classes\\'
    for k, exts in TYPES.items():
        i = 'OFFICE360.' + k; p.reg(c, K + i, None, 'OFFICE 360 ' + k); p.reg(c, K + i + '\\DefaultIcon', None, '[INSTALLDIR]icons\\%s.ico' % ICON[k]); p.reg(c, K + i + '\\shell\\open\\command', None, '"[#main.exe]" "%1"')
        for e in exts: p.reg(c, K + '.%s\\OpenWithProgids' % e, i, None)
    p.reg(c, K + 'office360-update', None, 'URL:OFFICE 360 updates'); p.reg(c, K + 'office360-update', 'URL Protocol', None); p.reg(c, K + 'office360-update\\shell\\open\\command', None, '"[#updates.exe]"')
    p.reg(c, 'Software\\OFFICE 360', 'Version', OFFICE); p.reg(c, 'Software\\OFFICE 360\\DesktopEditors', 'autoUpdateMode', 'disabled'); p.save(J(APP, 'app.ico'))

def typing():
    e = J(BUILD, 'OFFICE360Typing.exe'); compile_(e, 'typing.c', 'typing.rc', J(ROOT, 'typing')); p = Package('OFFICE 360 Typing', TYPING, 'OFFICE-360-Typing-%s-x64.msi' % TYPING, 'Kesh Business Hub LLC', 'Type Sinhala, Tamil, Hindi, Urdu, Arabic, Korean, Russian and Japanese with English letters, in every program.', 'OFFICE 360 Typing')
    p.file(e, 'OFFICE360Typing.exe', 'typing.exe'); p.file(J(ROOT, 'typing', 'help.html'), 'help.html'); c = p.comp['OFFICE360Typing.exe']; p.link(c, 'ProgramMenuFolder', 'OFFICE 360 Typing', '[#typing.exe]'); p.link(c, 'DesktopFolder', 'OFFICE 360 Typing', '[#typing.exe]')
    p.reg(c, 'Software\\Microsoft\\Windows\\CurrentVersion\\Run', 'OFFICE 360 Typing', '"[#typing.exe]" /start'); p.save(J(ROOT, 'typing', 'typing.ico'))

def suite():
    """only the plugin folder: its helper in the spreadsheet page is part of OFFICE 360, where it does nothing without the plugin. The order of installing does not matter."""
    p = Package('Kesh Ultimate Suite', SUITE, 'Kesh-Ultimate-Suite-%s-x64.msi' % SUITE, 'Kesh Business Hub LLC', '69 spreadsheet tools for OFFICE 360. Needs OFFICE 360 installed with its .msi file.', 'OFFICE 360'); src = J(ROOT, 'plugins', 'kesh-suite')
    for d, _, names in os.walk(src):
        for n in names: f = J(d, n); p.file(f, J('editors', 'sdkjs-plugins', GUID, os.path.relpath(f, src)))
    p.save(J(ROOT, 'plugins', 'setup', 'kesh.ico'))

if __name__ == '__main__':
    for n in sys.argv[1:] or ['typing'] + (['suite'] if SUITE else []) + ['office']: dict(office=office, typing=typing, suite=suite)[n]()
