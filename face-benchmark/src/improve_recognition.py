"""Items 6, 9, 10: mirror trick, query expansion, event clustering.

Pipeline for every image: YuNet -> align -> AuraFace (approach A, LFW faces are large).

1) Mirror trick (item 6): faceprint = average of face and its mirror image.
   Measured on LFW 6000 pairs and CFP-FP (profile faces) 7000 pairs.

2) Simulated event (items 9, 10) built from LFW:
     guests        = every person with >= 5 photos (423 people)
     other guests  = every person with exactly 1 photo (thousands of one-off faces)
     selfie        = one random photo of each guest; their other photos are the targets
   For every guest, each method scores every photo in the event; one global threshold is
   swept and we report how many target photos are returned when at most 1% / 0.5% / 0.1%
   of returned photos are wrong (recall @ precision 99 / 99.5 / 99.9).

   Methods
     base       selfie . photo
     mirror     same, with mirror-averaged faceprints
     QE         query expansion: photos the selfie matches with near-certainty are
                averaged into the query (weighted), 2 rounds, then search again
     cluster    all event faces are grouped into people first (strict average-linkage);
                a photo's score = max(own score, score of its group to the selfie)
     QE+cluster both
   The "near-certain" and grouping thresholds are calibrated per event WITHOUT labels,
   from the similarity of random photo pairs (almost all are different people).

usage: python src/improve_recognition.py
"""
from __future__ import annotations

import json
import random
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage
from tqdm import tqdm

from eval_recognition import DATA, lfw_path, pick_face, read_pairs, ten_fold
from pipeline import ROOT, AuraFace, YuNet, align

RES = ROOT / "results"


def tar_at_far(sims, labels, far):
    neg = np.sort(sims[labels == 0])[::-1]
    k = max(int(np.floor(far * len(neg))), 1)
    thr = neg[k - 1]
    return float((sims[labels == 1] > thr).mean())


# ------------------------------------------------------------- faceprints
def lfw_embeddings():
    cache = RES / "cache_lfw_yunet.npz"
    if cache.exists():
        z = np.load(cache, allow_pickle=True)
        return list(z["keys"]), z["emb"], z["emb_flip"]
    det, aura = YuNet(), AuraFace()
    files = sorted((DATA / "lfw_funneled").rglob("*.jpg"))
    keys, crops, lm_all, missed = [], [], [], []
    for f in tqdm(files, desc="LFW detect+align"):
        img = cv2.imread(str(f))
        b, s, l = det(img)
        lm = pick_face(b, s, l, img.shape)
        keys.append(f.stem)
        if lm is None:
            missed.append(len(crops)); crops.append(img); continue
        lm_all.append(lm); crops.append(align(img, lm))
    mean_lm = np.mean(lm_all, axis=0)
    for i in missed:
        crops[i] = align(crops[i], mean_lm)
    print(f"LFW: {len(missed)} of {len(files)} images had no face found (centre fallback)")
    emb = aura.embed(crops)
    emb_flip = aura.embed([c[:, ::-1].copy() for c in crops])
    np.savez(cache, keys=np.array(keys), emb=emb, emb_flip=emb_flip)
    return keys, emb, emb_flip


def mirror(e, ef):
    m = e + ef
    return m / np.linalg.norm(m, axis=1, keepdims=True)


def pairs_eval(keys, emb, emb_flip):
    pairs, folds = read_pairs()
    idx = {k: i for i, k in enumerate(keys)}
    a = np.array([idx[f"{n}_{i:04d}"] for (n, i), _, _ in pairs])
    b = np.array([idx[f"{n}_{i:04d}"] for _, (n, i), _ in pairs])
    lab = np.array([l for *_, l in pairs])
    out = {}
    for name, E in [("base", emb), ("mirror", mirror(emb, emb_flip))]:
        s = (E[a] * E[b]).sum(1)
        out[name] = {"LFW acc": ten_fold(s, lab, folds)[0], "LFW TAR@FAR1e-3": tar_at_far(s, lab, 1e-3)}
    return out


def cfp_mirror_eval():
    import io
    import pandas as pd
    from PIL import Image
    files = list(DATA.glob("cfp_fp-*.parquet"))
    if not files:
        return {}
    cache = RES / "cache_cfp_fp.npz"
    df = pd.read_parquet(files[0]); lab = df["target"].to_numpy()
    if cache.exists():
        z = np.load(cache); e1, f1, e2, f2 = z["e1"], z["f1"], z["e2"], z["f2"]
    else:
        aura = AuraFace()
        dec = lambda x: cv2.resize(np.array(Image.open(io.BytesIO(x["bytes"])).convert("RGB"))[..., ::-1], (112, 112))
        c1 = [dec(x) for x in tqdm(df["image1"], desc="CFP-FP decode")]; c2 = [dec(x) for x in df["image2"]]
        e1, e2 = aura.embed(c1), aura.embed(c2)
        f1, f2 = aura.embed([c[:, ::-1].copy() for c in c1]), aura.embed([c[:, ::-1].copy() for c in c2])
        np.savez(cache, e1=e1, f1=f1, e2=e2, f2=f2)
    out = {}
    for name, (x, y) in {"base": (e1, e2), "mirror": (mirror(e1, f1), mirror(e2, f2))}.items():
        s = (x * y).sum(1)
        out[name] = {"CFP-FP acc": ten_fold(s, lab)[0], "CFP-FP TAR@FAR1e-3": tar_at_far(s, lab, 1e-3)}
    return out


# ------------------------------------------------------------- event search
def recall_at_precision(scores, is_target, n_targets, precisions):
    order = np.argsort(-scores)
    t = is_target[order].astype(np.float64)
    tp = np.cumsum(t); fp = np.cumsum(1 - t)
    prec = tp / (tp + fp); rec = tp / n_targets
    out = {}
    for p in precisions:
        ok = prec >= p
        out[f"recall@P{p*100:g}"] = float(rec[ok].max()) if ok.any() else 0.0
    return out


def calibrate(G, rng, q=0.9999, n=300_000):
    G = G.astype(np.float32)
    i = rng.integers(0, len(G), n); j = rng.integers(0, len(G), n)
    m = i != j; i, j = i[m], j[m]
    sims = np.concatenate([(G[i[s:s + 20000]] * G[j[s:s + 20000]]).sum(1) for s in range(0, len(i), 20000)])
    return float(np.quantile(sims, q))


def query_expand(Q, G, t_sure, rounds=2, k=10):
    for _ in range(rounds):
        S = Q @ G.T
        newQ = Q.copy()
        for r in range(len(Q)):
            top = np.argsort(-S[r])[:k]
            top = top[S[r, top] >= t_sure]
            if len(top):
                newQ[r] = Q[r] + (S[r, top, None] * G[top]).sum(0)
        Q = newQ / np.linalg.norm(newQ, axis=1, keepdims=True)
    return Q


def cluster_groups(G, t_group):
    Z = linkage(G, method="average", metric="cosine")
    return fcluster(Z, t=1 - t_group, criterion="distance")


def cluster_scores(S, labels, topk=3):
    out = S.copy()
    groups = defaultdict(list)
    for i, g in enumerate(labels):
        groups[g].append(i)
    for members in groups.values():
        if len(members) < 2:
            continue
        m = np.array(members)
        sub = np.sort(S[:, m], axis=1)[:, ::-1][:, : min(topk, len(m))].mean(1)
        out[:, m] = np.maximum(out[:, m], sub[:, None])
    return out


def event_eval(keys, emb, emb_flip, seed=0):
    rng = np.random.default_rng(seed)
    by_person = defaultdict(list)
    for i, k in enumerate(keys):
        by_person[k.rsplit("_", 1)[0]].append(i)
    guests = sorted(p for p, v in by_person.items() if len(v) >= 5)
    others = sorted(p for p, v in by_person.items() if len(v) == 1)
    selfie, gallery, owner = [], [], []
    rnd = random.Random(seed)
    for gi, p in enumerate(guests):
        imgs = by_person[p][:]; rnd.shuffle(imgs)
        selfie.append(imgs[0])
        for x in imgs[1:]:
            gallery.append(x); owner.append(gi)
    for p in others:
        gallery.append(by_person[p][0]); owner.append(-1)
    gallery, owner, selfie = np.array(gallery), np.array(owner), np.array(selfie)
    info = {"guests": len(guests), "event photos (faces)": len(gallery),
            "target photos": int((owner >= 0).sum()), "one-off other guests": len(others)}
    print(info)

    E_m = mirror(emb, emb_flip)
    res = {}
    precisions = [0.99, 0.995, 0.999]
    target = owner[None, :] == np.arange(len(guests))[:, None]

    def score(name, S):
        r = recall_at_precision(S.ravel(), target.ravel(), target.sum(), precisions)
        res[name] = r; print(name, r)

    G0, Q0 = emb[gallery], emb[selfie]
    score("base", Q0 @ G0.T)
    G, Q = E_m[gallery], E_m[selfie]
    score("mirror", Q @ G.T)

    t_sure = calibrate(G, rng, 0.9999)
    t_group = calibrate(G, rng, 0.9995)
    info.update({"t_sure (unlabelled, 99.99% of random pairs)": t_sure,
                 "t_group (unlabelled, 99.95% of random pairs)": t_group})
    Qe = query_expand(Q, G, t_sure)
    score("mirror + QE", Qe @ G.T)

    groups = cluster_groups(G, t_group)
    n_groups = len(set(groups)); info["groups found"] = n_groups
    # how clean are the groups? fraction of multi-member groups with >1 real person
    mixed = 0; multi = 0
    for g in set(groups):
        m = owner[groups == g]
        if len(m) > 1:
            multi += 1
            people = len(set(m[m >= 0])) + int((m < 0).sum())  # each one-off face is its own person
            mixed += int(people > 1)
    info["multi-photo groups"] = multi; info["mixed groups"] = mixed
    score("mirror + cluster", cluster_scores(Q @ G.T, groups))
    score("mirror + QE + cluster", cluster_scores(Qe @ G.T, groups))

    # same two ideas without the mirror trick, to see each gain on its own
    t_sure0, t_group0 = calibrate(G0, rng, 0.9999), calibrate(G0, rng, 0.9995)
    Qe0 = query_expand(Q0, G0, t_sure0)
    groups0 = cluster_groups(G0, t_group0)
    score("QE", Qe0 @ G0.T)
    score("cluster", cluster_scores(Q0 @ G0.T, groups0))
    score("QE + cluster", cluster_scores(Qe0 @ G0.T, groups0))
    return info, res


def main():
    keys, emb, emb_flip = lfw_embeddings()
    out = {"pairs_LFW": pairs_eval(keys, emb, emb_flip)}
    print(out["pairs_LFW"])
    out["pairs_CFP_FP"] = cfp_mirror_eval(); print(out["pairs_CFP_FP"])
    info, res = event_eval(keys, emb, emb_flip)
    out["event_info"] = info; out["event_search"] = res
    (RES / "improve_recognition.json").write_text(json.dumps(out, indent=2))
    print("saved")


if __name__ == "__main__":
    main()
