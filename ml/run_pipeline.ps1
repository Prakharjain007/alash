# Full pipeline on the GPU, one stage after another: dataset build -> hyper-parameter tuning -> final fine-tuning.
# Full log: ml\runs\pipeline.log (counts, metrics and anonymised ids only).
$ErrorActionPreference = "Continue"
$env:PYTHONIOENCODING = "utf-8"; $env:PYTHONFAULTHANDLER = "1"
$ml = "D:\Photo Culling\ml"; $py = "$ml\.venv\Scripts\python.exe"; $log = "$ml\runs\pipeline.log"
Set-Location "$ml\src"
function Stage($name) { Add-Content $log ("[" + (Get-Date -Format HH:mm:ss) + "] ===== " + $name) }
Stage "BUILD start"
for ($try = 1; $try -le 3; $try++) {   # the cache makes a retry continue where it stopped
    & $py build_dataset.py --parent "D:\training data" --out "$ml\data\wedding_ds" --detector gpu --threads 6 *>> $log
    if ($LASTEXITCODE -eq 0) { break }
    Stage "BUILD failed (exit $LASTEXITCODE), retry $try"
}
if ($LASTEXITCODE -ne 0) { Stage "PIPELINE STOPPED: build failed"; exit 1 }
Stage "TUNE start"
& $py tune.py --data "$ml/data/wedding_ds/dataset" --aligned --identity-depth 2 --split-mode group --lmdb "$ml\data\vec2face\HSFaces\hsface10k.lmdb" --lmdb-classes 1000 --trials 12 --final-epochs 15 --out "$ml\runs\tune-final" *>> $log
Stage "PIPELINE DONE (exit $LASTEXITCODE)"
