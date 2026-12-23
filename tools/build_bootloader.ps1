# Ricompila il "motore di avvio" di PyInstaller su questo PC e lo mette nell'ambiente .venv.
# Quello gia' pronto e' uguale per tutti (anche per i malware) e fa scattare falsi positivi negli antivirus.
# Servono i Microsoft C++ Build Tools (carico di lavoro "Sviluppo desktop con C++").
# Va rifatto se si ricrea .venv o si cambia versione di PyInstaller (una volta per PC).
#
# Uso:  .\tools\build_bootloader.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root '.venv\Scripts\python.exe'
$version = (& $py -m PyInstaller --version).Trim()
$work = Join-Path ([IO.Path]::GetTempPath()) ('lingo_bootloader_' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory $work | Out-Null

# Sorgente ufficiale da PyPI, controllato con l'impronta pubblicata
$info = Invoke-RestMethod "https://pypi.org/pypi/pyinstaller/$version/json"
$sdist = $info.urls | Where-Object packagetype -eq 'sdist' | Select-Object -First 1
$archive = Join-Path $work $sdist.filename
Invoke-WebRequest $sdist.url -OutFile $archive
if ((Get-FileHash $archive -Algorithm SHA256).Hash -ne $sdist.digests.sha256) { throw 'Il file scaricato non corrisponde.' }
tar -xzf $archive -C $work

Push-Location (Join-Path $work "pyinstaller-$version\bootloader")
try {
    & $py waf distclean all
    if ($LASTEXITCODE -ne 0) { throw 'Compilazione non riuscita.' }
} finally { Pop-Location }

$compiled = Join-Path $work "pyinstaller-$version\PyInstaller\bootloader\Windows-64bit-intel"
$target = (& $py -c "import PyInstaller, os; print(os.path.dirname(PyInstaller.__file__))").Trim()
Copy-Item (Join-Path $compiled '*.exe') (Join-Path $target 'bootloader\Windows-64bit-intel') -Force
Remove-Item $work -Recurse -Force
Write-Host 'Fatto: il motore di avvio compilato su questo PC e'' in uso.'
