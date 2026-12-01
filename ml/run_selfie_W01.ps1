# Wedding W01: the studio's whole folder (all sub-folders) -> all faces -> guest selfie search, with three models
# one after the other on the GPU. Progress shows here and is saved to ml\runs\selfie-W01.log. Counts only.
# Faceprints are cached per model in ml\runs\selfie-W01\<model>\index.npz: a re-run skips models already done.
$ErrorActionPreference = "Continue"
$env:PYTHONIOENCODING = "utf-8"; $env:PYTHONUNBUFFERED = "1"; $env:PYTHONFAULTHANDLER = "1"
$ml = "D:\Photo Culling\ml"; $py = "$ml\.venv\Scripts\python.exe"; $log = "$ml\runs\selfie-W01.log"
Set-Location "$ml\src"
if (-not (Test-Path "$ml\data\selfies\W01_selfie_01.webp")) {
    Write-Host "Selfie missing: save it as $ml\data\selfies\W01_selfie_01.webp first." -ForegroundColor Red; exit 1
}
$start = "[" + (Get-Date -Format HH:mm:ss) + "] ===== W01 selfie search: ours, buffalo_l, antelopev2 (GPU)"
Write-Host $start -ForegroundColor Cyan; Add-Content -Path $log -Value $start -Encoding utf8
& $py selfie_search.py --photos "D:\training data\02 Ajay Chochan" --selfie "$ml\data\selfies\W01_selfie_01.webp" `
    --models "ours,buffalo_l,antelopev2" --event-id W01 --out "$ml\runs\selfie-W01" 2>&1 |
    ForEach-Object { $s = "$_"; if ($s -notmatch "UserWarning|x = x\[pos_axes") { Write-Host $s; Add-Content -Path $log -Value $s -Encoding utf8 } }
$end = "[" + (Get-Date -Format HH:mm:ss) + "] ===== exit code $LASTEXITCODE"
Write-Host $end -ForegroundColor Cyan; Add-Content -Path $log -Value $end -Encoding utf8
