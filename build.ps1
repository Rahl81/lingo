# Costruisce Lingo.exe (cartella dist\Lingo).
# Uso:  powershell -ExecutionPolicy Bypass -File build.ps1 [-Dist <cartella di uscita>]
param([string]$Dist = '')
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$py = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { throw 'Manca .venv: crea l''ambiente con  py -3.12 -m venv .venv  e installa requirements.txt e requirements-dev.txt' }

$nome = 'Lingo'
$nomeVecchio = 'Sims4TranslatorITA'       # nome usato fino alla 1.7.21: se esiste ancora, i dati dell'utente si prendono da li'
if (-not $Dist) { $Dist = Join-Path $root 'dist' }
$out = Join-Path $Dist $nome

# I file dell'utente stanno accanto all'.exe e PyInstaller svuota la cartella di uscita: si mettono al sicuro e si rimettono.
$utente = @('prefs\config.xml', 'prefs\scan_marks.json', 'prefs\scan_cache.json', 'prefs\scan_last.json', 'prefs\script_done.json', 'glossario_utente.yaml', 'glossario_comunita.yaml', 'scelte_traduzioni.yaml', 'regole.yaml', 'regole_aggiunte.yaml', 'stanze', 'assistenti', 'dictionary', 'logs', 'backup_import', 'recupero')
# Copia un file o una cartella del riparo al suo posto. Una cartella va copiata per contenuto: se la destinazione esiste
# gia' (compilazione fallita a meta') Copy-Item la annida dentro se stessa (dictionary\dictionary).
function Copy-Utente($da, $a) {
    New-Item -ItemType Directory -Force (Split-Path -Parent $a) | Out-Null
    if (Test-Path $da -PathType Container) {
        New-Item -ItemType Directory -Force $a | Out-Null
        Copy-Item (Join-Path $da '*') $a -Recurse -Force
    } else {
        Copy-Item $da $a -Force
    }
}
$riserva = Join-Path ([IO.Path]::GetTempPath()) ('s4t_utente_' + [guid]::NewGuid().ToString('N'))
$origine = $out
$vecchia = Join-Path $Dist $nomeVecchio
if (-not (Test-Path $out) -and (Test-Path $vecchia)) {
    $origine = $vecchia
    Write-Host "Prima costruzione con il nome nuovo: i dati dell'utente si prendono da $vecchia"
}
foreach ($f in $utente) {
    $src = Join-Path $origine $f
    if (Test-Path $src) {
        Copy-Utente $src (Join-Path $riserva $f)
    }
}

# Nome, versione e autore scritti dentro l'.exe
$versione = Join-Path $root 'build\version_info.txt'
& $py (Join-Path $root 'tools\make_version_info.py') $versione
if ($LASTEXITCODE -ne 0) { throw 'Non riesco a preparare le informazioni di versione.' }

& $py -m PyInstaller --noconfirm --clean --windowed `
    --name $nome `
    --version-file $versione `
    --noupx `
    --hidden-import keyring.backends.Windows `
    --collect-submodules keyring.backends `
    --copy-metadata keyring `
    --collect-all anthropic `
    --icon (Join-Path $root 'resources\logo.ico') `
    --specpath (Join-Path $root 'build') `
    --workpath (Join-Path $root 'build\work') `
    --distpath $Dist `
    (Join-Path $root 'main.py')
if ($LASTEXITCODE -ne 0) {
    # Compilazione fallita (es. cartella bloccata da un'altra finestra): i file dell'utente tornano dov'erano
    if (Test-Path $riserva) {
        foreach ($f in $utente) {
            $src = Join-Path $riserva $f
            if (Test-Path $src) {
                Copy-Utente $src (Join-Path $out $f)
                Write-Host "Ripristinato dopo l'errore: $f"
            }
        }
        Remove-Item $riserva -Recurse -Force -ErrorAction SilentlyContinue
    }
    throw 'PyInstaller non è riuscito.'
}

# File che il programma legge e scrive accanto all'.exe (percorsi relativi alla cartella del programma).
# config.xml (impostazioni e chiavi personali) e sync.py non vengono mai copiati.
robocopy (Join-Path $root 'prefs') (Join-Path $out 'prefs') /E /XF config.xml config.xml.tmp sync.py /XD __pycache__ /NFL /NDL /NJH /NJS | Out-Null
robocopy (Join-Path $root 'fonts') (Join-Path $out 'fonts') /E /NFL /NDL /NJH /NJS | Out-Null
foreach ($f in 'regole_it.yaml', 'regole_modello.yaml', 'LICENSE', 'README.md', 'PRIVACY.md', 'GUIDA.md', 'GUIDE.md', 'NOVITA.md', 'NEWS.md') {
    if (Test-Path (Join-Path $root $f)) { Copy-Item (Join-Path $root $f) $out -Force }     # regole_it.yaml manca nella copia pubblica
}

# Rimette i file dell'utente (ha la precedenza su qualunque copia arrivata con la compilazione).
if (Test-Path $riserva) {
    foreach ($f in $utente) {
        $src = Join-Path $riserva $f
        if (Test-Path $src) {
            Copy-Utente $src (Join-Path $out $f)
            Write-Host "Mantenuto: $f"
        }
    }
    Remove-Item $riserva -Recurse -Force
}

Write-Host "Fatto: $out\$nome.exe"
