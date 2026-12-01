# Step 2 of the retrain (run after run_build_final.ps1). Continues from round 2's weights with the new D:\Final
# people added to the old data, then tests on held-out people. Two models, one after another:
#   A  round 3        = round 2 + D:\Final, 1,000 synthetic HSFaces people (same as round 2)
#   B  round 3 hs5k  = the same with 5,000 synthetic HSFaces people (more people to learn from)
# GPU, own window, keeps the PC awake. If it stops, run it again: a finished model is skipped, an unfinished
# one continues from its last epoch. Log (numbers only): ml\runs\retrain_final.log
$ErrorActionPreference = "Continue"
$env:PYTHONIOENCODING = "utf-8"; $env:PYTHONUNBUFFERED = "1"; $env:PYTHONFAULTHANDLER = "1"
$ml = "D:\Photo Culling\ml"; $py = "$ml\.venv\Scripts\python.exe"; $log = "$ml\runs\retrain_final.log"
Set-Location "$ml\src"
Add-Type -Namespace Win32 -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[void][Win32.Power]::SetThreadExecutionState([uint32]"0x80000001")   # stay awake while this window runs
function Stage($name) {
    $line = "[" + (Get-Date -Format HH:mm:ss) + "] ===== " + $name
    Write-Host $line -ForegroundColor Cyan; Add-Content -Path $log -Value $line -Encoding utf8
}
function Run {
    & $py -W ignore @args 2>&1 | ForEach-Object {
        $s = "$_"; if ($s -notmatch "UserWarning|x = x\[pos_axes|^[A-Za-z]:\\") { Write-Host $s; Add-Content -Path $log -Value $s -Encoding utf8 }
    }
}
if (-not (Test-Path "$ml\data\wedding_ds_final\final")) { Stage "STOPPED: run run_build_final.ps1 first"; exit 1 }

function Train($name, $out, $hsClasses) {
    if (Test-Path "$out\final.pt") { Stage "$name already trained - skipping"; return }
    $resume = @(); if (Test-Path "$out\last.pt") { $resume = @("--resume"); Stage "$name continuing from last epoch" }
    else { Stage "$name training" }
    Run train.py --data "$ml/data/wedding_ds_r2/dataset" --data "$ml/data/wedding_ds_final/final" `
        --aligned --identity-depth 2 --split-mode group `
        --lmdb "$ml\data\vec2face\HSFaces\hsface10k.lmdb" --lmdb-classes $hsClasses `
        --base checkpoint --base-path "$ml\runs\round2\best.pt" `
        --head adaface --margin-m 0.5 --lr 2e-5 --head-lr 0.003 --kd 1.0 --freeze 0.7 --llrd 0.6 --aug 1.0 `
        --hard-weight 1.0 --auto --epochs 10 --unfreeze-epoch 2 --patience 3 --compare= --out $out @resume
    if (-not (Test-Path "$out\final.pt")) { Stage "STOPPED: $name training failed (see above)"; exit 1 }
}
Train "A round 3" "$ml\runs\round3" 1000
Train "B round 3 hs5k" "$ml\runs\round3-hs5k" 5000

Stage "TEST on held-out people: base vs round 2 vs A vs B"
Run eval_pipeline.py --run "$ml\runs\round3" `
    --models "auraface,$ml\runs\round2\best.pt,$ml\runs\round3\final.pt,$ml\runs\round3-hs5k\final.pt" `
    --split-thr 0.80 --out "$ml\runs\round3\weakspots.json"
Stage "DONE - results above and in $ml\runs\round3\weakspots.json"
