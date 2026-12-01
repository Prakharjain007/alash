# Head-to-head on the held-out weddings: photo upload (detect + faceprint every photo) and selfie matching.
# Numbers only. Progress shows here and is saved to ml\runs\compare.log (also if it crashes).
#   -Models  comma list: ours, auraface, buffalo_l, antelopev2, adaface, ckpt:<path>
#   -Mode    own (each model's own detector) | facefinder (all on our detector) | scrfd
param([string]$Models = "ours,buffalo_l,antelopev2", [string]$Mode = "own", [int]$MaxPhotos = 250)
$ErrorActionPreference = "Continue"
$env:PYTHONIOENCODING = "utf-8"; $env:PYTHONUNBUFFERED = "1"; $env:PYTHONFAULTHANDLER = "1"
$ml = "D:\Photo Culling\ml"; $py = "$ml\.venv\Scripts\python.exe"; $log = "$ml\runs\compare.log"
Set-Location "$ml\src"
$extra = @()
if ($Models -like "*adaface*") {
    $ckpt = Get-ChildItem "$ml\models\adaface\*.ckpt" -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $ckpt) { Write-Host "No AdaFace .ckpt in $ml\models\adaface - download it first." -ForegroundColor Red; exit 1 }
    $extra = @("--adaface-repo", "$ml\third_party\AdaFace", "--adaface-ckpt", $ckpt.FullName)
}
$start = "[" + (Get-Date -Format HH:mm:ss) + "] ===== compare: $Models, detector $Mode"
Write-Host $start -ForegroundColor Cyan; Add-Content -Path $log -Value $start -Encoding utf8
& $py compare_models.py --run "$ml\runs\round2" --models $Models --detector $Mode --max-photos $MaxPhotos `
    --insightface-dir "$ml\models\insightface" @extra --out "$ml\runs\compare-$Mode" 2>&1 |
    ForEach-Object { $s = "$_"; Write-Host $s; Add-Content -Path $log -Value $s -Encoding utf8 }
$end = "[" + (Get-Date -Format HH:mm:ss) + "] ===== exit code $LASTEXITCODE"
Write-Host $end -ForegroundColor Cyan; Add-Content -Path $log -Value $end -Encoding utf8
