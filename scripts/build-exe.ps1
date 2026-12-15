<#
.SYNOPSIS
  Builds the portable ThemeForge folder: dist/themeforge/themeforge.exe (PyInstaller --onedir, console)
  plus runtime/ (JS theme switcher) and skill/ (Claude skill). Used locally and by launcher-release.yml.
#>
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
# PyInstaller logs to stderr; Windows PowerShell 5.1 would turn that into a terminating error.
$ErrorActionPreference = 'Continue'
python -m PyInstaller --noconfirm --clean --onedir --console --name themeforge --icon "$PWD/assets/launcher-icon.ico" `
  --distpath dist --workpath build/pyinstaller --specpath build `
  --paths python --add-data "$PWD/python/themeforge/assets;themeforge/assets" `
  scripts/themeforge_entry.py 2>&1 | ForEach-Object { "$_" }
$code = $LASTEXITCODE
$ErrorActionPreference = 'Stop'
if ($code -ne 0) { throw "PyInstaller failed ($code)" }
$out = 'dist/themeforge'
New-Item -ItemType Directory -Force "$out/runtime", "$out/skill" | Out-Null
Copy-Item js/runtime.js, js/picker.js, js/README.md, js/package.json "$out/runtime/"
Copy-Item skill/* "$out/skill/" -Recurse -Force
Copy-Item README.md "$out/README.md"
Write-Host "built $out"
