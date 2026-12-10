# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
# GyraCore Primer Design - starting on Windows (the same as: py main.py).
#  Only Python for Windows is needed. The missing parts (the Python packages,
#  BLAST+) the program installs itself on the "Environment" page, without an
#  administrator.
#  -CreateShortcut -> creates a desktop shortcut with the program icon
param([switch]$CreateShortcut)
# An error is to be visible: a silent failure to start is worse for the user than
# a message. The places where something missing is normal (looking for Python,
# creating the shortcut) handle the error themselves.
$ErrorActionPreference = 'Stop'
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$here = Split-Path -Parent $scripts            # folder programu (nad scripts/)
$title = 'GyraCore Primer Design'
$gui = $true
try { Add-Type -AssemblyName PresentationFramework } catch { $gui = $false }

function Show-Info([string]$text) {
  if ($gui) { [System.Windows.MessageBox]::Show($text, $title) | Out-Null }
  else { Write-Host "$title`n$text" }
}

if ($CreateShortcut) {
  try {
    $ws = New-Object -ComObject WScript.Shell
    $lnk = $ws.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) "$title.lnk"))
    $lnk.TargetPath = Join-Path $scripts 'GyraCore Primer Design.bat'
    $lnk.WorkingDirectory = $here
    $lnk.IconLocation = Join-Path $here 'assets\primer_design_icon.ico'
    $lnk.WindowStyle = 7
    $lnk.Save()
    Show-Info "Utworzono skrót na pulpicie."
    exit 0
  } catch {
    Show-Info "Nie udało się utworzyć skrótu na pulpicie:`n$($_.Exception.Message)"
    exit 1
  }
}

# Python dla Windows -> okno i obliczenia w Windows.
$py = $null
foreach ($c in @('pyw', 'pythonw', 'py', 'python')) {
  if (Get-Command $c -ErrorAction SilentlyContinue) { $py = $c; break }
}
if ($py) {
  $pyArgs = @()
  if ($py -in @('py', 'pyw')) { $pyArgs += '-3' }
  $pyArgs += "`"$here\main.py`""
  try {
    Start-Process -FilePath $py -ArgumentList $pyArgs -WorkingDirectory $here
    exit 0
  } catch {
    Show-Info "Nie udało się uruchomić programu ($py):`n$($_.Exception.Message)"
    exit 1
  }
}

# brak Pythona dla Windows
Show-Info ("Do uruchomienia potrzebny jest Python dla Windows (python.org, 3.9 lub nowszy).`n`n" +
  "Resztę — pakiety Pythona i programy BLAST+ — GyraCore doinstaluje sam na stronie " +
  "„Środowisko”, bez uprawnień administratora.`n`nOtwieram folder z wynikami.")
$out = Join-Path $here 'results'
if (-not (Test-Path $out)) { $out = Join-Path $here 'wyniki' }
if (-not (Test-Path $out)) { $out = $here }
try { Start-Process explorer.exe $out } catch { Show-Info "Nie udało się otworzyć folderu $out." }
exit 1
