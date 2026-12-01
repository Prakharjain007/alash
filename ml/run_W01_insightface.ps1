# W01: finish the four-model comparison (buffalo_l and antelopev2 still need their faceprints). Our two models are
# already cached, so they take seconds. Indexing saves progress every 100 photos: if this window is closed or the PC
# restarts, run this file again and it continues where it stopped. Keeps the PC awake while it runs.
# Log: ml\runs\selfie-W01.log. Summary: ml\runs\selfie-W01\summary.md
$ErrorActionPreference = "Continue"
$env:PYTHONIOENCODING = "utf-8"; $env:PYTHONUNBUFFERED = "1"; $env:PYTHONFAULTHANDLER = "1"
$ml = "D:\Photo Culling\ml"; $py = "$ml\.venv\Scripts\python.exe"; $log = "$ml\runs\selfie-W01.log"
Set-Location "$ml\src"
Add-Type -Namespace Win32 -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[void][Win32.Power]::SetThreadExecutionState([uint32]"0x80000001")   # stay awake while this window runs
$start = "[" + (Get-Date -Format HH:mm:ss) + "] ===== W01: ours, side-face, buffalo_l, antelopev2"
Write-Host $start -ForegroundColor Cyan; Add-Content -Path $log -Value $start -Encoding utf8
& $py -W ignore selfie_search.py --photos "D:\training data\02 Ajay Chochan" --selfie "$ml\data\selfies\W01_selfie_01.webp" `
    --models "ours,ckpt:$ml\runs\sideface\final.pt,buffalo_l,antelopev2" --event-id W01 --out "$ml\runs\selfie-W01" 2>&1 |
    ForEach-Object { $s = "$_"; if ($s -notmatch "UserWarning|x = x\[pos_axes") { Write-Host $s; Add-Content -Path $log -Value $s -Encoding utf8 } }
$end = "[" + (Get-Date -Format HH:mm:ss) + "] ===== exit code $LASTEXITCODE"
Write-Host $end -ForegroundColor Cyan; Add-Content -Path $log -Value $end -Encoding utf8
