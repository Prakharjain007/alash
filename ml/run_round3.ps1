# Round 3: hybrid training (sub-centre AdaFace + PK pair loss with photo-mate negatives + clean-teacher and
# relational distillation + model soup + WiSE-FT blend), then the weak-spot evaluation against round 2.
# Runs on this PC's GPU, one step after another. Progress shows here and goes to ml\runs\round3.log (numbers only).
$ErrorActionPreference = "Continue"
$env:PYTHONIOENCODING = "utf-8"; $env:PYTHONFAULTHANDLER = "1"; $env:PYTHONUNBUFFERED = "1"
$ml = "D:\Photo Culling\ml"; $py = "$ml\.venv\Scripts\python.exe"; $log = "$ml\runs\round3.log"
Set-Location "$ml\src"
function Stage($name) {
    $line = "[" + (Get-Date -Format HH:mm:ss) + "] ===== " + $name
    Write-Host $line -ForegroundColor Cyan
    Add-Content $log $line
}
function Run { & $py @args 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath $log -Append }

Stage "R3 BUILD start (round 2 model finds harder faces; detections are cached)"
Run build_dataset.py --parent "D:\training data" --out "$ml\data\wedding_ds_r3" --detector gpu --threads 6 --model "$ml\runs\round2\best.pt"
if ($LASTEXITCODE -ne 0) { Stage "STOPPED: build failed"; exit 1 }

Stage "R3 TUNE + FINAL start (10 trials, then the full training)"
Run tune.py --space hybrid --trials 10 --final-epochs 15 --out "$ml\runs\tune-r3" `
    --data "$ml/data/wedding_ds_r3/dataset" --aligned --identity-depth 2 --split-mode group `
    --lmdb "$ml\data\vec2face\HSFaces\hsface10k.lmdb" --lmdb-classes 1000 `
    --hard-weight 1.0 --soup 3 --wise "0.5,0.6,0.7,0.8,0.9"
if (-not (Test-Path "$ml\runs\tune-r3\final\final.pt")) { Stage "STOPPED: training failed"; exit 1 }

Stage "R3 CHECK: are the test clients the same as round 2's? (if not, round 2's numbers below are flattering)"
Run -c "import json;g=lambda p:{i.rsplit('|',1)[1].split('::')[-1].split('/')[0].split('_E')[0] for i in json.load(open(p))['test']};print('Same test clients as round 2:', g(r'$ml\runs\round2\split.json')==g(r'$ml\runs\tune-r3\final\split.json'))"

Stage "R3 EVAL start (base vs round 2 vs round 3)"
Run eval_pipeline.py --run "$ml\runs\tune-r3\final" --models "auraface,$ml\runs\round2\best.pt,$ml\runs\tune-r3\final\final.pt" --split-thr 0.80 --out "$ml\runs\tune-r3\final\weakspots.json"
Stage "R3 DONE (exit $LASTEXITCODE)"
