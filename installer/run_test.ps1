# Tests the Win+R commands of setup.ps1 (office360, word360, ...) with other names, so the OFFICE 360 on this PC is not touched.
# powershell -ExecutionPolicy Bypass -File installer\run_test.ps1
$ErrorActionPreference = 'Stop'; $root = Split-Path $PSScriptRoot; $d = Join-Path $env:TEMP 'o360runtest'; $to = "$d\inst all"; $log = "$d\log.txt"; $bad = 0
$ap = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\App Paths'; $real = 'office360', 'word360', 'sheet360', 'slide360', 'pdf360'
function Say($what, $ok, $more = '') { if ($ok) { "PASS $what $more" } else { "FAIL $what $more"; $script:bad++ } }
function Look { ($real | ForEach-Object { "$_=" + (Get-ItemProperty "$ap\$_.exe" -ErrorAction SilentlyContinue).'(default)' }) -join ';' }
function Setup { powershell -NoProfile -ExecutionPolicy Bypass -File "$d\setup.ps1" -Target $to @args | Out-Host }
Remove-Item $d -Recurse -Force -ErrorAction SilentlyContinue; New-Item -ItemType Directory "$d\app" | Out-Null; $before = Look
$s = [IO.File]::ReadAllText("$PSScriptRoot\setup.ps1").Replace('OFFICE 360', 'OFFICE 360 Test').Replace('OFFICE360.', 'OFFICE360T.').Replace('New $k', 'NewT $k')
foreach ($w in $real) { $s = $s.Replace("$w = '", "${w}t = '") }
[IO.File]::WriteAllText("$d\setup.ps1", $s)
[IO.File]::WriteAllText("$d\p.c", '#include <windows.h>' + "`n" + '#include <stdio.h>' + "`n" + 'int WINAPI WinMain(HINSTANCE a,HINSTANCE b,LPSTR c,int e){FILE*f=fopen("' + $log.Replace('\', '\\') + '","w");fprintf(f,"%s",c);fclose(f);return 0;}')
$env:PATH = "$root\downloads\w64devkit\w64devkit\bin;$env:PATH"; gcc -s -mwindows -o "$d\app\DesktopEditors.exe" "$d\p.c"; Copy-Item "$d\app\DesktopEditors.exe" "$d\app\editors.exe"
$want = [ordered]@{ office360t = ''; word360t = '--new:word'; sheet360t = '--new:cell'; slide360t = '--new:slide'; pdf360t = '--new:form' }
function Try-All($when) { foreach ($w in $want.Keys) { Remove-Item $log -ErrorAction SilentlyContinue; (New-Object -ComObject Shell.Application).ShellExecute($w)
    for ($i = 0; $i -lt 50 -and -not (Test-Path $log); $i++) { Start-Sleep -Milliseconds 100 }; Start-Sleep -Milliseconds 100
    $got = if (Test-Path $log) { "$(Get-Content $log -Raw)".Trim() } else { 'did not start' }; Say "$when, $w" ($got -eq $want[$w]) "[$got]" } }
try {
    Setup; Try-All 'installed'
    Remove-Item "$to\run", "$ap\word360t.exe" -Recurse -Force; Setup -Update; Try-All 'after an update'
    New-Item "$ap\pdf360t.exe" -Force | Out-Null; Set-Item "$ap\pdf360t.exe" 'C:\other\program.exe'          # taken by another program: must stay
    Setup -Uninstall; Say 'commands removed' (-not ($want.Keys | Where-Object { $_ -ne 'pdf360t' -and (Test-Path "$ap\$_.exe") })); Say 'a command of another program stays' (Test-Path "$ap\pdf360t.exe")
    Say 'program folder removed' (-not (Test-Path $to)); Say 'the real commands on this PC are as before' ((Look) -eq $before)
} finally { foreach ($w in $want.Keys) { Remove-Item "$ap\$w.exe" -Force -ErrorAction SilentlyContinue }; Remove-Item 'HKCU:\Software\OFFICE 360 Test' -Recurse -Force -ErrorAction SilentlyContinue; Remove-Item $d -Recurse -Force -ErrorAction SilentlyContinue }
"FINISHED, $bad failed"
