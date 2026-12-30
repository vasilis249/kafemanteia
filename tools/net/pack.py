"""python pack.py net.npz ../../scan : writes the network for the page, one byte per number."""

import json, sys, numpy as np, doodles as s

Z = np.load(sys.argv[1])
out = b""
L = []
for k in ("c0", "b0", "c1", "b1", "c2", "b2", "c3", "b3", "d0", "e0", "d1", "e1"):
    v = Z[k]
    q = np.abs(v).max() / 127
    L.append(dict(key=k, shape=list(v.shape), scale=float(f"{q:.6g}")))
    out += np.clip(np.round(v / q), -127, 127).astype(np.int8).tobytes()
d = sys.argv[2]
open(d + "/net.bin", "wb").write(out)
json.dump(dict(names=s.NAMES, layers=L), open(d + "/net.json", "w"))
print(len(out) // 1024, "KB")
