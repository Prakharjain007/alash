# Real test on a wedding no model has trained on: round 2 vs model A (round3) vs model B (round3-hs5k).
#   Step 1 (upload, ~1 h per model):  run_real_test.ps1 -Photos "D:\<wedding folder>"
#           finds and stores every face, like a studio upload (same detector for all three models)
#   Step 2 (selfie, minutes):          run_real_test.ps1 -Photos "D:\<wedding folder>" -Selfie "D:\<selfie>.jpg"
#   Add -Buffalo to also run buffalo_l as the benchmark (non-commercial: measuring only; ~45 min extra on first run)
#           matches the selfie with each model and writes your_photos / maybe / maybe_group folders per model,
#           plus summary.md and differences\ (photos only some models found) to check by eye.
# The current cut-offs are used (Your photos = 99.9th percentile, Maybe = 99.5th of this wedding's different-person
# scores). Own window, keeps the PC awake; if it stops, run the same command again and it continues.
# Results: ml\runs\selfie-<Id>\   Log (numbers only): ml\runs\selfie-<Id>.log
param([Parameter(Mandatory = $true)][string]$Photos, [string[]]$Selfie = @(), [string]$Id = "W02", [switch]$Buffalo)
$ErrorActionPreference = "Continue"
$env:PYTHONIOENCODING = "utf-8"; $env:PYTHONUNBUFFERED = "1"; $env:PYTHONFAULTHANDLER = "1"
$ml = "D:\Photo Culling\ml"; $py = "$ml\.venv\Scripts\python.exe"; $log = "$ml\runs\selfie-$Id.log"
Set-Location "$ml\src"
Add-Type -Namespace Win32 -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[void][Win32.Power]::SetThreadExecutionState([uint32]"0x80000001")   # stay awake while this window runs
if (-not (Test-Path $Photos)) { Write-Host "Folder not found: $Photos" -ForegroundColor Red; exit 1 }
if ((Resolve-Path $Photos).Path -like "D:\training data*" -or (Resolve-Path $Photos).Path -like "D:\Final*") {
    Write-Host "This folder was used for training - pick a wedding outside D:\training data and D:\Final" -ForegroundColor Red; exit 1
}
$models = "ours,ckpt:$ml\runs\round3\final.pt,ckpt:$ml\runs\round3-hs5k\final.pt"   # ours = round 2
if ($Buffalo) { $models += ",buffalo_l" }   # benchmark only (non-commercial licence: measuring, never shipped)
$mode = @(if ($Selfie.Count) { $Selfie | ForEach-Object { "--selfie"; $_ } } else { "--index-only" })
$what = if ($Selfie.Count) { "selfie search ($($Selfie.Count) selfie(s))" } else { "upload step (faces only)" }
$start = "[" + (Get-Date -Format HH:mm:ss) + "] ===== $Id $what : round 2, model A, model B"
Write-Host $start -ForegroundColor Cyan; Add-Content -Path $log -Value $start -Encoding utf8
& $py -W ignore selfie_search.py --photos $Photos @mode --models $models --event-id $Id --out "$ml\runs\selfie-$Id" 2>&1 |
    ForEach-Object { $s = "$_"; if ($s -notmatch "UserWarning|x = x\[pos_axes|^[A-Za-z]:\\") { Write-Host $s; Add-Content -Path $log -Value $s -Encoding utf8 } }
$end = "[" + (Get-Date -Format HH:mm:ss) + "] ===== exit code $LASTEXITCODE"
Write-Host $end -ForegroundColor Cyan; Add-Content -Path $log -Value $end -Encoding utf8
