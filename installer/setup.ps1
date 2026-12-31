# OFFICE 360 per-user setup. No administrator rights needed. Does not change your default apps.
param([string]$Target = "$env:LOCALAPPDATA\Programs\OFFICE 360", [switch]$Uninstall, [switch]$FilesOnly, [switch]$Update)
$Version = '10.0.3'   # our release number: raise it for every published setup, the updater compares it
$ErrorActionPreference = 'Stop'
$marker = Join-Path $Target 'office360.installed'
$menu = Join-Path ([Environment]::GetFolderPath('Programs')) 'OFFICE 360'
$desk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'OFFICE 360.lnk'
$cls = 'HKCU:\Software\Classes'; $un = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\OFFICE 360'
$types = @{ Document = 'docx','doc','odt','rtf','dotx'; Spreadsheet = 'xlsx','xls','ods','csv','xltx'; Presentation = 'pptx','ppt','odp','potx','ppsx'; PDF = ,'pdf' }
$run = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\App Paths'   # Win+R commands, like winword. Our own names: Microsoft Office keeps winword, excel and powerpnt
$words = [ordered]@{ office360 = ''; word360 = '--new:word'; sheet360 = '--new:cell'; slide360 = '--new:slide'; pdf360 = '--new:form' }

$running = Get-Process editors, DesktopEditors -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$Target\*" }
if ($running) { Write-Host 'OFFICE 360 is open. Save your work, close it, then run this again.' -ForegroundColor Yellow; exit 1 }

if ($Uninstall) {
    if (-not (Test-Path $marker)) { Write-Host "OFFICE 360 was not found in $Target"; exit 1 }
    Remove-Item $menu -Recurse -Force -ErrorAction SilentlyContinue; Remove-Item $desk -Force -ErrorAction SilentlyContinue
    $sh = New-Object -ComObject WScript.Shell                  # desktop icons: only the ones that open this program
    foreach ($k in $types.Keys) { $l = Join-Path (Split-Path $desk) "New $k.lnk"; if ((Test-Path $l) -and $sh.CreateShortcut($l).TargetPath -like "$Target\*") { Remove-Item $l -Force } }
    foreach ($k in $types.Keys) {
        foreach ($e in $types[$k]) { Remove-ItemProperty "$cls\.$e\OpenWithProgids" -Name "OFFICE360.$k" -ErrorAction SilentlyContinue }
        Remove-Item "$cls\OFFICE360.$k" -Recurse -Force -ErrorAction SilentlyContinue
    }
    foreach ($w in $words.Keys) { $k = Get-Item "$run\$w.exe" -ErrorAction SilentlyContinue; if ($k -and "$($k.GetValue(''))" -like "$Target\*") { Remove-Item "$run\$w.exe" -Recurse -Force } }
    Remove-Item $un -Recurse -Force -ErrorAction SilentlyContinue
    $up = "$env:LOCALAPPDATA\Programs\OFFICE 360 Update\OFFICE360Update.exe"; if (Test-Path $up) { Start-Process $up '/tidy' }   # goes too, unless the typing tool still needs it
    Set-Location $env:TEMP; Remove-Item $Target -Recurse -Force
    Write-Host 'OFFICE 360 was removed. Your documents were not touched.' -ForegroundColor Green; exit 0
}

$src = Join-Path $PSScriptRoot 'app'
if (-not (Test-Path "$src\editors.exe") -and -not (Test-Path "$PSScriptRoot\patch.txt")) { Write-Host 'Please extract the whole ZIP first, then run the installer.' -ForegroundColor Yellow; exit 1 }
if ((Test-Path $Target) -and -not (Test-Path $marker) -and (Get-ChildItem $Target -Force | Select-Object -First 1)) { Write-Host "$Target already contains other files. Nothing was changed." -ForegroundColor Yellow; exit 1 }
$patch = Join-Path $PSScriptRoot 'patch.txt'; $gone = @()   # a small update: only the changed files. First line: from-version, then the files to take away
if (Test-Path $patch) {
    $gone = @(Get-Content $patch -Encoding UTF8); $have = (Get-ItemProperty $un -ErrorAction SilentlyContinue).DisplayVersion
    if (-not $FilesOnly -and (-not (Test-Path $marker) -or $have -ne $gone[0])) { Write-Host "This small update is for version $($gone[0]). Please use the full setup."; exit 1 }
    $gone = @($gone | Select-Object -Skip 1 | Where-Object { $_ })
}
Write-Host 'Installing OFFICE 360...'
New-Item -ItemType Directory -Force $Target | Out-Null; Set-Content $marker 'OFFICE 360'
$how = if (Test-Path $patch) { '/E' } else { '/MIR' }
if (Test-Path $src) {   # a small update can have no program files at all
    robocopy $src $Target $how /XF office360.installed setup.ps1 /MT:16 /R:2 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw 'Copying files failed.' }
}
foreach ($g in $gone) { Remove-Item -LiteralPath (Join-Path $Target $g) -Force -ErrorAction SilentlyContinue }
Copy-Item $PSCommandPath (Join-Path $Target 'setup.ps1') -Force
if ($FilesOnly) { Write-Host 'Files copied.'; exit 0 }

$exe = Join-Path $Target 'DesktopEditors.exe'; $ico = Join-Path $Target 'app.ico'
New-Item -ItemType Directory -Force $menu | Out-Null; $sh = New-Object -ComObject WScript.Shell
$kinds = @{ Document = 'document'; Spreadsheet = 'sheet'; Presentation = 'slides'; PDF = 'pdf' }
function Add-Link($path, $arguments, $picture = $ico, $always) { if ($Update -and -not $always -and -not (Test-Path $path)) { return }   # an icon the user deleted stays deleted
    $l = $sh.CreateShortcut($path); $l.TargetPath = $exe; $l.Arguments = $arguments; $l.IconLocation = $picture; $l.WorkingDirectory = [Environment]::GetFolderPath('MyDocuments')
    # Windows or a virus scanner can hold an icon for a moment: one locked icon must not stop the rest of the setup
    for ($i = 1; ; $i++) { try { $l.Save(); return } catch { if ($i -ge 10) { Write-Host "Warning: this icon could not be saved: $path"; return }; Start-Sleep -Milliseconds 300 } } }
Add-Link $desk ''; Add-Link "$menu\OFFICE 360.lnk" ''
$new = @{ Document = '--new:word'; Spreadsheet = '--new:cell'; Presentation = '--new:slide'; PDF = '--new:form' }
foreach ($k in $new.Keys) { foreach ($folder in $menu, (Split-Path $desk)) { Add-Link "$folder\New $k.lnk" $new[$k] "$Target\icons\$($kinds[$k]).ico" } }

$links = Join-Path $Target 'run'; New-Item -ItemType Directory -Force $links | Out-Null   # a Run command cannot hold "--new:word" itself, so it opens a link that does
foreach ($w in $words.Keys) { $to = $exe; if ($words[$w]) { $to = "$links\$w.lnk"; Remove-Item $to -Force -ErrorAction SilentlyContinue; Add-Link $to $words[$w] $ico $true }
    New-Item "$run\$w.exe" -Force | Out-Null; Set-Item "$run\$w.exe" $to }

foreach ($k in $types.Keys) {   # adds OFFICE 360 to the right-click "Open with" list
    $id = "$cls\OFFICE360.$k"; New-Item "$id\shell\open\command" -Force | Out-Null; New-Item "$id\DefaultIcon" -Force | Out-Null
    Set-Item $id "OFFICE 360 $k"; Set-Item "$id\DefaultIcon" "$Target\icons\$($kinds[$k]).ico"; Set-Item "$id\shell\open\command" "`"$exe`" `"%1`""
    foreach ($e in $types[$k]) { if (-not (Test-Path "$cls\.$e\OpenWithProgids")) { New-Item "$cls\.$e\OpenWithProgids" -Force | Out-Null }; New-ItemProperty "$cls\.$e\OpenWithProgids" -Name "OFFICE360.$k" -Value '' -Force | Out-Null }
}
$cfg = 'HKCU:\Software\OFFICE 360\DesktopEditors'; if (-not (Test-Path $cfg)) { New-Item $cfg -Force | Out-Null }
Set-ItemProperty $cfg autoUpdateMode 'disabled'
New-Item $un -Force | Out-Null
$props = @{ DisplayName = 'OFFICE 360'; DisplayVersion = $Version; Publisher = 'OFFICE 360 (based on ONLYOFFICE)'; DisplayIcon = $ico; InstallLocation = $Target
    UninstallString = "powershell -NoProfile -ExecutionPolicy Bypass -File `"$Target\setup.ps1`" -Uninstall -Target `"$Target`"" }
foreach ($n in $props.Keys) { Set-ItemProperty $un $n $props[$n] }
$up = Join-Path $Target 'updater\OFFICE360Update.exe'; if (Test-Path $up) { $w = Start-Process $up '/install' -PassThru; [void]$w.WaitForExit(20000) }   # not -Wait: that would also wait for the welcome window
& "$env:SystemRoot\System32\ie4uinit.exe" -show   # Windows shows the new icons at once
Write-Host 'Done. Open OFFICE 360 from the desktop or Start menu, or press Win+R and type office360.' -ForegroundColor Green
