# Lance le serveur puis un tunnel Cloudflare gratuit (sans compte).
# L'URL publique (https://....trycloudflare.com) s'affiche dans cette fenetre.
# Elle cesse d'exister des que ce script ou l'ordinateur est arrete.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

# 1. Serveur local (si pas deja en ecoute sur 8000)
if (-not (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue)) {
    Start-Process -WindowStyle Hidden -FilePath py -ArgumentList 'server.py' -WorkingDirectory $root
    Write-Host 'Serveur demarre sur http://127.0.0.1:8000'
    for ($i = 0; $i -lt 20; $i++) {
        Start-Sleep -Milliseconds 500
        if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) { break }
    }
}

# 2. Tunnel Cloudflare
if (-not (Get-Process cloudflared -ErrorAction SilentlyContinue)) {
    Start-Process -WindowStyle Hidden -FilePath cloudflared `
        -ArgumentList 'tunnel','--url','http://127.0.0.1:8000' `
        -RedirectStandardOutput (Join-Path $root 'tunnel.log') `
        -RedirectStandardError (Join-Path $root 'tunnel.err')
}

# 3. Attendre l'URL publique
$url = $null
for ($i = 0; $i -lt 40; $i++) {
    Start-Sleep -Seconds 1
    $found = Select-String -Path (Join-Path $root 'tunnel.err') -Pattern 'https://[a-z0-9-]+\.trycloudflare\.com' `
        -ErrorAction SilentlyContinue | Select-Object -Last 1
    if ($found -and $found.Line -match '(https://[a-z0-9-]+\.trycloudflare\.com)') {
        $url = $Matches[1]; break
    }
}
if ($url) {
    Write-Host ''
    Write-Host "Site en ligne : $url" -ForegroundColor Green
    Write-Host 'Comptes : demo et Claire ; mots de passe définis par les variables d’environnement.'
    Write-Host 'Laisse cette fenetre ouverte ; Ctrl+C ferme le tunnel.'
    Start-Process $url
} else {
    Write-Host 'URL introuvable : regarde tunnel.err pour le detail.' -ForegroundColor Red
}
