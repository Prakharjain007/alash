# Step 1 of the retrain: turn the new photos in D:\Final (4 weddings) into a training dataset.
# Finds faces on the GPU, groups them into people per wedding, writes ml\data\wedding_ds_final\final\.
# Runs in its own window and keeps the PC awake. Face detections are cached, so if it stops, run it again.
# Log (numbers only): ml\runs\build_final.log
$ErrorActionPreference = "Continue"
$env:PYTHONIOENCODING = "utf-8"; $env:PYTHONUNBUFFERED = "1"; $env:PYTHONFAULTHANDLER = "1"
$ml = "D:\Photo Culling\ml"; $py = "$ml\.venv\Scripts\python.exe"; $log = "$ml\runs\build_final.log"
$out = "$ml\data\wedding_ds_final"
Set-Location "$ml\src"
Add-Type -Namespace Win32 -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[void][Win32.Power]::SetThreadExecutionState([uint32]"0x80000001")   # stay awake while this window runs
function Stage($name) {
    $line = "[" + (Get-Date -Format HH:mm:ss) + "] ===== " + $name
    Write-Host $line -ForegroundColor Cyan; Add-Content -Path $log -Value $line -Encoding utf8
}

if (Test-Path "$out\final") { Stage "dataset already built ($out\final) - nothing to do"; exit 0 }
Stage "BUILD dataset from D:\Final"
& $py -W ignore build_dataset.py --parent "D:\Final" --out $out --detector gpu --threads 6 2>&1 | ForEach-Object {
    $s = "$_"; if ($s -notmatch "UserWarning|x = x\[pos_axes|^[A-Za-z]:\\") { Write-Host $s; Add-Content -Path $log -Value $s -Encoding utf8 }
}
if ($LASTEXITCODE -ne 0 -or -not (Test-Path "$out\dataset")) { Stage "STOPPED: build failed (see above)"; exit 1 }
# training labels people as "<folder>::<wedding>/<person>"; the old dataset's folder is also called "dataset",
# so rename this one to keep the two sets of people apart
Rename-Item "$out\dataset" "final"
$people = (Get-ChildItem "$out\final" -Directory | ForEach-Object { Get-ChildItem $_.FullName -Directory }).Count
$faces = (Get-ChildItem "$out\final" -Recurse -File).Count
Stage "DONE: $people people, $faces face images in $out\final"
