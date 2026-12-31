# installs silently, checks every part, uninstalls, checks that nothing is left
$setup = Join-Path $PSScriptRoot '..\dist\OFFICE-360-Typing-Setup.exe'; $dir = "$env:LOCALAPPDATA\Programs\OFFICE 360 Typing"
$run = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'; $un = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\OFFICE 360 Typing'
$links = (Join-Path ([Environment]::GetFolderPath('Programs')) 'OFFICE 360 Typing.lnk'), (Join-Path ([Environment]::GetFolderPath('Desktop')) 'OFFICE 360 Typing.lnk')
if ((Test-Path $dir) -or (Test-Path $un)) { 'Already installed on this PC: not touched, test skipped.'; exit }
# not -Wait: that would also wait for the program the setup starts
function Go($exe, $how) { $p = Start-Process $exe $how -PassThru; if (-not $p.WaitForExit(20000)) { "FAIL $how did not finish" } }
function Say($what, $ok) { "$(if ($ok) {'PASS'} else {'FAIL'}) $what" }
Go $setup '/S'; Start-Sleep 3
Say 'files' ((Test-Path "$dir\OFFICE360Typing.exe") -and (Test-Path "$dir\help.html"))
Say 'shortcuts' ((Test-Path $links[0]) -and (Test-Path $links[1])); "  target: " + (New-Object -ComObject WScript.Shell).CreateShortcut($links[0]).TargetPath
Say 'starts with Windows' ((Get-ItemProperty $run).'OFFICE 360 Typing' -like '*OFFICE360Typing.exe*/start')
Say 'in the list of apps' ((Get-ItemProperty $un).UninstallString -like '*/uninstall')
Say 'running' (@(Get-Process OFFICE360Typing -ErrorAction SilentlyContinue).Count -eq 1)
Go $setup '/S'; Start-Sleep 3; Say 'install again over a running copy' (@(Get-Process OFFICE360Typing -ErrorAction SilentlyContinue).Count -eq 1)
Go "$dir\OFFICE360Typing.exe" '/uninstall /S'; Start-Sleep 5
Say 'removed: program' (-not (Get-Process OFFICE360Typing -ErrorAction SilentlyContinue)); Say 'removed: folder' (-not (Test-Path $dir)); Say 'removed: shortcuts' (-not ((Test-Path $links[0]) -or (Test-Path $links[1])))
Say 'removed: registry' (-not (Test-Path $un) -and -not (Get-ItemProperty $run).'OFFICE 360 Typing' -and -not (Test-Path 'HKCU:\Software\OFFICE 360\Typing'))
