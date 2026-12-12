# tivoli_refresh.ps1 -- aparte dagtaak "uitjes-agenda-tivoli" (14:00), alleen TivoliVredenburg.
#
# Waarom: Tivoli geeft in de geplande taak een Cloudflare-challenge (cf-mitigated: challenge), 's nachts EN overdag (2026-12-12), terwijl
# dezelfde scraper vanuit een interactieve shell 200 geeft (decisions.md 2026-12-12). We omzeilen niets:
# dit is dezelfde scraper op een ander tijdstip. Geen AI.
#
# Draait scrape_tivolivredenburg.py, exporteert, bouwt index.html en commit+pusht ALLEEN events_categorized.json en
# index.html. Staan er andere ongecommitte wijzigingen aan gevolgde bestanden (werk onderweg), dan wordt niet gecommit
# of gepusht, zodat er nooit half werk online komt. Logt naar refresh_log.txt (zelfde log als de nachtrun).

$ErrorActionPreference = 'Stop'
Set-Location -Path $PSScriptRoot
$logFile = Join-Path $PSScriptRoot 'refresh_log.txt'
$env:PYTHONIOENCODING = 'utf-8'

function Log($msg) {
    $line = "[{0:yyyy-MM-dd HH:mm:ss}] {1}" -f (Get-Date), $msg
    for ($i = 0; $i -lt 5; $i++) {
        try { Add-Content -Path $logFile -Value $line -Encoding utf8 -ErrorAction Stop; break }
        catch { if ($i -eq 4) { Write-Output "WAARSCHUWING: kon niet naar $logFile schrijven: $_" } else { Start-Sleep -Milliseconds 200 } }
    }
    Write-Output $line
}

# Native commando's: stderr als gewone regels doorlaten en de echte uitkomst aflezen via $LASTEXITCODE (zie weekly_refresh.ps1).
function Invoke-Step($label, [scriptblock]$cmd) {
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    & $cmd 2>&1 | ForEach-Object { Log $_ }
    $code = $LASTEXITCODE
    $ErrorActionPreference = $prev
    if ($code -ne 0) { Log "FOUT bij ${label} (exitcode $code)"; Log "=== Einde tivoli-refresh (met fout) ==="; exit 1 }
}

Log "=== Start tivoli-refresh (dagtaak) ==="
# Diagnose (2026-12-12): in de taak wordt Tivoli geblokkeerd, vanuit een interactieve shell niet. Leg vast waarin ze verschillen.
Log ("diagnose: python={0}; gebruiker={1}; SSLKEYLOGFILE=[{2}]; HTTPS_PROXY=[{3}]; sessie={4}" -f (Get-Command python).Source, $env:USERNAME, $env:SSLKEYLOGFILE, $env:HTTPS_PROXY, $env:SESSIONNAME)
Invoke-Step 'scrape_tivolivredenburg.py' { python scrape_tivolivredenburg.py }
Invoke-Step 'events_db.py export' { python events_db.py export }
Invoke-Step 'gen_uitjes.py' { python gen_uitjes.py }

$other = git status --porcelain | Where-Object { $_ -notmatch '^\?\?' -and $_ -notmatch 'events_categorized\.json$' -and $_ -notmatch 'index\.html$' }
if ($other) {
    Log "Andere ongecommitte wijzigingen in de werkmap; niet gecommit en niet gepusht:"
    $other | ForEach-Object { Log "  $_" }
    Log "=== Einde tivoli-refresh (zonder commit) ==="
    exit 0
}
$changes = git status --porcelain -- events_categorized.json index.html
if ([string]::IsNullOrWhiteSpace($changes)) {
    Log "Geen wijzigingen -- niets te committen."
} else {
    Invoke-Step 'git add' { git add events_categorized.json index.html }
    Invoke-Step 'git commit' { git commit -m "tivoli refresh $(Get-Date -Format 'yyyy-MM-dd')" -- events_categorized.json index.html }
    Invoke-Step 'git push' { git push }
    Log "Gepusht naar origin/main."
}
Log "=== Einde tivoli-refresh ==="
