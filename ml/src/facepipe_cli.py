"""Integrated face pipeline - command line. Prints counts only.

  index  : python facepipe_cli.py index --photos "<event folder>" --out <index dir> [--model best.pt|auraface]
  search : python facepipe_cli.py search --index <index dir> --selfie a.jpg [--selfie b.jpg] [--confirm <photo path> ...]
           --results results.json
The results JSON lists photo paths for "Your photos" and "Maybe you" (for the app, not printed).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from facepipe.config import PipeConfig  # noqa: E402
from facepipe.detector import FaceFinder  # noqa: E402
from facepipe.embedder import Embedder  # noqa: E402
from facepipe.event_index import EventIndex, build_index, list_photos  # noqa: E402
from facepipe.search import search, selfie_faceprints  # noqa: E402


def log(m):
    print(time.strftime("[%H:%M:%S] ") + m, flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    pi = sub.add_parser("index")
    pi.add_argument("--photos", required=True)
    pi.add_argument("--out", required=True)
    pi.add_argument("--threads", type=int, default=6)
    ps = sub.add_parser("search")
    ps.add_argument("--index", required=True)
    ps.add_argument("--selfie", action="append", required=True)
    ps.add_argument("--confirm", action="append", default=[], help="photo path the guest marked 'this is me'")
    ps.add_argument("--results", default=None)
    for q in (pi, ps):
        q.add_argument("--model", default=None, help="best.pt of a fine-tuned run, or 'auraface'")
        q.add_argument("--device", default="auto")
        q.add_argument("--config", default=None, help="JSON with PipeConfig overrides")
    a = p.parse_args()

    cfg = PipeConfig.load(a.config) if a.config else PipeConfig()
    cfg.device = a.device
    if a.model:
        cfg.recog_model = a.model
    finder, emb = FaceFinder(cfg), Embedder(cfg)
    log(f"Detector on {finder.device.upper()}, faceprints: {emb.tag}")

    if a.cmd == "index":
        photos = list_photos(a.photos)
        log(f"Indexing {len(photos)} photos")
        idx = build_index(photos, cfg, finder, emb, threads=a.threads, log=log)
        idx.save(a.out)
        cfg.save(Path(a.out) / "config.json")
        log(f"Saved index -> {a.out}")
        return

    idx = EventIndex.load(a.index)
    if idx.model_tag != emb.tag:
        sys.exit(f"Index was built with {idx.model_tag}, search model is {emb.tag}: use the same model")
    Q = selfie_faceprints(a.selfie, finder, emb, cfg, log=log)
    if len(Q) == 0:
        sys.exit("No usable face in the selfies")
    pos = {p: i for i, p in enumerate(idx.photos)}
    conf = [pos[str(Path(c))] for c in a.confirm if str(Path(c)) in pos]
    r = search(idx.emb, idx.face_photo, idx.matchable, idx.group, idx.th, Q, cfg, conf)
    log(f"Selfies used: {len(Q)}, confirmed photos: {len(conf)} -> Your photos: {len(r['sure'])}, "
        f"Maybe you: {len(r['maybe'])} (of {len(idx.photos)} photos)")
    if a.results:
        Path(a.results).write_text(json.dumps({t: [{"photo": idx.photos[p], "score": round(s, 4)} for p, s in r[t]]
                                               for t in ("sure", "maybe")}, indent=1), encoding="utf-8")
        log(f"Results -> {a.results}")


if __name__ == "__main__":
    main()
