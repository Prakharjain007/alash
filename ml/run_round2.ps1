# Round 2: cleaner labels (builder merge fix) + weak-spot sampling, same winning settings. GPU, one step after another.
$ErrorActionPreference = "Continue"
$env:PYTHONIOENCODING = "utf-8"; $env:PYTHONFAULTHANDLER = "1"
$ml = "D:\Photo Culling\ml"; $py = "$ml\.venv\Scripts\python.exe"; $log = "$ml\runs\round2.log"
Set-Location "$ml\src"
function Stage($name) { Add-Content $log ("[" + (Get-Date -Format HH:mm:ss) + "] ===== " + $name) }
Stage "R2 BUILD start (detections cached)"
& $py build_dataset.py --parent "D:\training data" --out "$ml\data\wedding_ds_r2" --detector gpu --threads 6 *>> $log
if ($LASTEXITCODE -ne 0) { Stage "STOPPED: build failed"; exit 1 }
Stage "R2 TRAIN start"
& $py train.py --data "$ml/data/wedding_ds_r2/dataset" --aligned --identity-depth 2 --split-mode group --lmdb "$ml\data\vec2face\HSFaces\hsface10k.lmdb" --lmdb-classes 1000 --head adaface --margin-m 0.5 --lr 3e-5 --head-lr 0.003 --kd 1.0 --freeze 0.7 --llrd 0.6 --aug 1.0 --hard-weight 1.0 --auto --epochs 15 --unfreeze-epoch 3 --patience 4 --compare "" --out "$ml\runs\round2" *>> $log
if ($LASTEXITCODE -ne 0) { Stage "STOPPED: training failed"; exit 1 }
Stage "R2 EVAL start"
& $py eval_pipeline.py --run "$ml\runs\round2" --models "auraface,$ml\runs\tune-final\final\best.pt,$ml\runs\round2\best.pt" --split-thr 0.80 --out "$ml\runs\round2\weakspots.json" *>> $log
Stage "R2 DONE (exit $LASTEXITCODE)"
