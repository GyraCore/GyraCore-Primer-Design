# SPDX-License-Identifier: GPL-3.0-or-later
# Buduje instalator .exe z kreatorem dla Windows.
#
#   powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
#
# Potrzebne raz: Python 3.10+ (python.org) i Inno Setup 6 (jrsoftware.org/isdl.php).
# Wynik: dist\GyraCore_Primer_Design-<wersja>-setup.exe — jeden plik do pobrania.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

$ver = (Select-String -Path "gyracore_primer\version.py" -Pattern 'VERSION = "([^"]+)"').Matches[0].Groups[1].Value
Write-Host "== GyraCore Primer Design $ver — instalator Windows"

python -m pip install --quiet --upgrade pyinstaller
python -m pip install --quiet -r requirements.txt

# teksty licencji bibliotek, ktore pojada w paczce (wymog MIT/BSD/GPL)
python packaging\collect_licenses.py

if (Test-Path build) { Remove-Item build -Recurse -Force }
if (Test-Path dist\GyraCorePrimerDesign) { Remove-Item dist\GyraCorePrimerDesign -Recurse -Force }
python -m PyInstaller packaging\gyracore_primer.spec --noconfirm --distpath dist --workpath build

$iscc = @(
  "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
  "${env:ProgramFiles}\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
  throw "Nie znaleziono Inno Setup 6 (ISCC.exe). Pobierz: https://jrsoftware.org/isdl.php"
}
& $iscc "/DMyAppVersion=$ver" "packaging\installer.iss"
Write-Host "== gotowe: dist\GyraCore_Primer_Design-$ver-setup.exe"
