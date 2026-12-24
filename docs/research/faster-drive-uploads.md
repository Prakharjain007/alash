# Faster uploads of originals to Google Drive

Status: built 2026-12-23 (ADR 0018, "Keeping the line full"). Owner's decision: full-quality originals
only, and a photo shows once its original has arrived. No previews first, no smaller-file option.

## What is possible

The studio's upload speed sets the time. At 90% of the line:

| Upload speed | 10 GB | 50 GB |
|---|---|---|
| 300 Mbps | 5 min | 25 min |
| 100 Mbps | 15 min | 75 min |
| 20 Mbps | 75 min | 6.2 h |
| 10 Mbps | 2.5 h | 12.3 h |

## Options

| Option | Finding | Verdict |
|---|---|---|
| Several files at once, tuned live | Transfer papers: matters most for many small files, too many hurts; tune by measuring, with a cost per extra stream | Used |
| Next work ready early | Up to 2x on small files in the paper's networks | Used |
| Bigger or single PUT per file | Google advises the largest chunks possible | Used: 64 MB in the browser. Live test 2026-12-24: 30 MB of a cut 48 MB chunk was kept |
| Parallel parts of one file | A Drive session is sequential | No |
| Relay through R2, a VM or the edge | Same studio line, more cost, undoes ADR 0018 | No |
| JPEG XL repacking | About 20% smaller, but Drive would hold `.jxl` files | No |
| Forcing HTTP/2 or HTTP/3 | A web page can't choose | No |
| More TCP connections | Can help on lossy mobile lines; a browser shares one | Slate Cull only |

Google's limits: 750 GB a day per user, and 325,000 quota units a minute per user at 50 per new file.
Forum reports put new files at about 2 to 4 a second per account (unofficial), hence three a second.
That caps 7 to 8 MB JPEGs near 165 to 190 Mbps per Drive; bigger files are affected less.

## Measured (2026-12-23)

Old and new upload code in Chromium on one Windows PC, against a local stand-in for our API and Google
behind a line of fixed speed. The stand-in's delays (250 ms folder check, 500 ms session open, 400 ms
to finish a file) are assumptions, so this shows how full each version keeps the line, not real Google
times. Generated 24 MP JPEGs, one run each unless noted.

| Line | Files | Tab | Best possible | Before | After |
|---|---|---|---|---|---|
| 10 Mbps | 6 x 7 MB | visible | 33.8 s | 36.1 s | 35.5 s |
| 100 Mbps | 40 x 7 MB | visible | 22.5 s | 25.7 s | 24.4 s |
| 100 Mbps | 40 x 7 MB | hidden | 22.9 s | 26.4 s | 24.8 s |
| 300 Mbps | 50 x 17.5 MB | visible | 24 s | 30.8 s | 27.0 s |
| 300 Mbps | 50 x 17.5 MB | hidden | 24 s | 37.5 s | 27.0 s (two runs: 27.0, 26.8) |

Once running, the new code used the whole line in every case; the rest is starting up and finishing.
On slow lines the old code was already close to the limit, so there is little left to win there.
Slate Cull used to send one photo at a time; its gain has not been timed.

### Real Google Drive (2026-12-24)

`backend/scripts/drive_upload_bench.py` on one home line, one run, 25 s per setting, random bytes:

| Files at once | File | Chunk | Speed |
|---|---|---|---|
| 1 | 25 MB | 16 MB | 25 Mbps |
| 3 | 25 MB | 16 MB | 37 Mbps |
| 6 | 25 MB | 16 MB | 36 Mbps |
| 12 | 25 MB | 16 MB | 37 Mbps |
| 6 | 25 MB | 64 MB | 35 Mbps |
| 6 | 8 MB | 16 MB | 37 Mbps |
| 12 | 8 MB | 16 MB | 37 Mbps |

Three files at once already fill this line; more, or bigger chunks, add nothing at this speed. Google
refused nothing. A 48 MB chunk cut after 30 MB kept all 30 MB, and sending the rest from there worked.

## Sources

[Drive quotas](https://developers.google.com/workspace/drive/api/guides/quotas) ·
[Drive uploads](https://developers.google.com/workspace/drive/api/guides/manage-uploads) ·
[Transfer tuning paper](https://arxiv.org/pdf/1708.05425.pdf) ·
[Adaptive concurrency paper](https://arxiv.org/pdf/2511.06159v1) ·
[HTTP/2 sharding on lossy networks](https://arxiv.org/pdf/1707.05836) ·
[JPEG XL](https://research.google/pubs/benchmarking-jpeg-xl-lossylossless-image-compression/) ·
[Chrome timer throttling](https://developer.chrome.com/blog/timer-throttling-in-chrome-88) ·
[rclone: many small files](https://forum.rclone.org/t/best-settings-for-many-small-files-to-google-drive/3014)

The two transfer papers were read as extracted key passages, the sharding paper as abstract and summary.
