"""python mine.py seed seconds net.npz out.npz : windows with a figure, and windows the net is wrong about."""

import sys, time, numpy as np, grounds as G2, cups as K, doodles as s
import tensorflow as tf

tf.config.threading.set_intra_op_parallelism_threads(1)
tf.config.threading.set_inter_op_parallelism_threads(1)
seed, secs, path, out = int(sys.argv[1]), float(sys.argv[2]), sys.argv[3], sys.argv[4]
T = time.time()
g = np.random.default_rng(seed)
m = G2.Mill(g, 16)
d = s.load()
LINES = [s.NAMES.index(k) for k in ("line", "path", "forked_line")]
net = K.Net(path)
X = []
y = []
cups = 0
while time.time() - T < secs:
    if cups % 25 == 24:
        m = G2.Mill(g, 16)
    D = K.cup(m)
    D, F = K.place(m, D, d, 0, 2000, int(g.integers(4, 9)))
    cups += 1
    L = []
    Y = []
    for i, x, y0, side, an, fl in F:
        for _ in range(3):
            q = min(K.SIDES, key=lambda z: abs(np.log(z / side) + g.normal(0, 0.12)))
            j = g.normal(0, 0.05 * side, 2)
            L.append((x + j[0], y0 + j[1], q, an + g.uniform(-14, 14), int(fl), side * g.uniform(0.92, 1.15) / q))
            Y.append(i)
        for _ in range(3):
            w = side * g.uniform(0.8, 1.35)
            q = min(K.SIDES, key=lambda z: abs(np.log(z / w)))
            u, v = g.uniform(-np.pi, np.pi), 0.36 * side * np.sqrt(g.random())
            L.append((x + v * np.cos(u), y0 + v * np.sin(u), q, an + g.uniform(-14, 14), int(fl), w / q))
            Y.append(i)  # cut off or off centre: still the same figure
    if L:
        P, ok = K.looks(D, L)
        X.append(P[ok])
        y.append(np.array(Y)[ok])
    A = [(x, y0, q, a, f, 1) for x, y0, q, a in K.SP for f in (0, 1)]
    A = [A[i] for i in g.permutation(len(A))[:500] if all(np.hypot(A[i][0] - f[1], A[i][1] - f[2]) > 0.5 * max(f[3], A[i][2]) for f in F)]
    P, ok = K.looks(D, A)
    P = P[ok]
    Q = net(P)
    w = ~(np.isin(Q.argmax(1), LINES) & (m.runs > 0))
    P = P[w]
    Q = Q[w]  # a run down the wall really is a line
    b = Q[:, :-1].max(1)
    h = np.argsort(-b)[:18]
    h = h[b[h] > 0.08]
    r = g.permutation(len(P))[:6]
    h = np.unique(np.concatenate([h, r]))
    X.append(P[h])
    y.append(np.full(len(h), s.NOTHING))
X = np.concatenate(X)
y = np.concatenate(y)
np.savez(out, X=(X * 255).astype(np.uint8), y=y.astype(np.int32))
print(seed, cups, "cups", (y < s.NOTHING).sum(), "figures", (y == s.NOTHING).sum(), "nothing", round(time.time() - T), "s")
