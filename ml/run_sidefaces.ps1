# W01 full run: fixed thresholds + person-group discovery, side-face retrain, then all four models compared.
# Runs on this PC's GPU, one step after another, in its own window (independent of Claude). Keeps the PC awake while
# it runs. Progress shows here and goes to ml\runs\sidefaces.log (numbers only).
#   1. W01 search, current model, new thresholds + group tier (cached faceprints, minutes) -> folders to check now
#   2. side-face training: round 2 recipe + side-face sampling + cross-pose loss + hybrid extras   (several hours)
#   3. held-out test weddings: base AuraFace vs round 2 vs the side-face model, split by weak spot
#   4. W01 search with all four: current model, side-face model, buffalo_l, antelopev2 (each indexes ~1-2 h)
$ErrorActionPreference = "Continue"
$env:PYTHONIOENCODING = "utf-8"; $env:PYTHONUNBUFFERED = "1"; $env:PYTHONFAULTHANDLER = "1"
$ml = "D:\Photo Culling\ml"; $py = "$ml\.venv\Scripts\python.exe"; $log = "$ml\runs\sidefaces.log"
$out = "$ml\runs\sideface"; $selfie = "$ml\data\selfies\W01_selfie_01.webp"; $wedding = "D:\training data\02 Ajay Chochan"
Set-Location "$ml\src"

# keep the PC awake (not the screen) while this window runs; Windows restores normal sleep when it closes
Add-Type -Namespace Win32 -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[void][Win32.Power]::SetThreadExecutionState([uint32]"0x80000001")   # ES_CONTINUOUS | ES_SYSTEM_REQUIRED

function Stage($name) {
    $line = "[" + (Get-Date -Format HH:mm:ss) + "] ===== " + $name
    Write-Host $line -ForegroundColor Cyan; Add-Content -Path $log -Value $line -Encoding utf8
}
function Run {
    & $py -W ignore @args 2>&1 | ForEach-Object {
        $s = "$_"; if ($s -notmatch "UserWarning|x = x\[pos_axes") { Write-Host $s; Add-Content -Path $log -Value $s -Encoding utf8 }
    }
}

Stage "1/4 W01 search, current model, new thresholds + person groups"
New-Item -ItemType Directory -Force "$ml\runs\selfie-W01-now\ours" | Out-Null
Copy-Item "$ml\runs\selfie-W01\ours\index.npz" "$ml\runs\selfie-W01-now\ours\index.npz" -ErrorAction SilentlyContinue
Run selfie_search.py --photos $wedding --selfie $selfie --models ours --event-id W01 --out "$ml\runs\selfie-W01-now"

if (Test-Path "$out\final.pt") {
    Stage "2/4 side-face model already trained ($out\final.pt) - skipping training"
} else {
    Stage "2/4 side-face training"
    Run train.py --data "$ml/data/wedding_ds_r2/dataset" --aligned --identity-depth 2 --split-mode group `
        --lmdb "$ml\data\vec2face\HSFaces\hsface10k.lmdb" --lmdb-classes 1000 `
        --base auraface --head adaface --margin-m 0.5 --subcenters 3 --epochs 15 --lr 3e-5 --head-lr 3e-3 --freeze 0.7 `
        --llrd 0.6 --kd 1.0 --aug 1.0 --auto --effective-batch 128 --workers 4 `
        --pk 8 --pair-loss 0.5 --cooccur-frac 0.5 --clean-kd --rkd 1.0 `
        --hard-weight 1.0 --side-weight 2.0 --pose-loss 0.5 `
        --soup 3 --wise "0.5,0.6,0.7,0.8,0.9" --out $out
    if (-not (Test-Path "$out\final.pt")) { Stage "STOPPED: training failed (see above)"; exit 1 }
}

Stage "3/4 held-out weddings: base vs round 2 vs side-face model"
Run eval_pipeline.py --run $out --models "auraface,$ml\runs\round2\best.pt,$out\final.pt" --split-thr 0.80 `
    --out "$out\weakspots.json"

Stage "4/4 W01 search, four models"
# buffalo_l's old faceprints were made before the large-face fix: rebuild them
Remove-Item "$ml\runs\selfie-W01\buffalo_l\index.npz" -ErrorAction SilentlyContinue
Run selfie_search.py --photos $wedding --selfie $selfie --models "ours,ckpt:$out\final.pt,buffalo_l,antelopev2" `
    --event-id W01 --out "$ml\runs\selfie-W01"
Stage "DONE - summary: $ml\runs\selfie-W01\summary.md"
