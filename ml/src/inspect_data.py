"""One-off: inspect downloaded dataset formats (read-only)."""
import sys, pickle
import lmdb, pyarrow.parquet as pq

lm = r"D:\Photo Culling\ml\data\vec2face\HSFaces\hsface10k.lmdb"
env = lmdb.open(lm, subdir=False, readonly=True, lock=False, readahead=False)
with env.begin() as txn:
    print("entries:", txn.stat()["entries"])
    cur = txn.cursor()
    for i, (k, v) in enumerate(cur):
        print("key:", k[:60], "len:", len(v), "head:", v[:16])
        if i >= 4:
            break
    for special in (b"__len__", b"__keys__", b"length", b"keys"):
        v = txn.get(special)
        if v is not None:
            print("special", special, len(v), v[:80])

for name in ("agedb_30", "cfp_fp"):
    import glob
    f = glob.glob(rf"D:\Photo Culling\ml\data\eval\data\{name}-*.parquet")[0]
    t = pq.read_table(f)
    print(name, t.num_rows, t.schema)
    row = t.slice(0, 1).to_pylist()[0]
    print({k: (type(v).__name__, (list(v.keys()) if isinstance(v, dict) else str(v)[:60])) for k, v in row.items()})
