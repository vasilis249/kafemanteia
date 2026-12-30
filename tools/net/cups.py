"""Whole-cup scan, the same steps as scan/see.js, in batches. Also makes invented cups that hold no figure."""

import os

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
import cv2, numpy as np, tensorflow as tf, doodles as s

R = 300
SIDES = (84, 118, 165, 232)
O = R + 10
EDGE = 0.94
n = 2 * O
yy, xx = np.mgrid[:n, :n]
IN = (np.hypot(xx - O, yy - O) < R * EDGE).astype(np.float32)


def spots():
    for side in SIDES:
        st, re = side * 0.32, R * EDGE - side * 0.36
        for y in np.arange(O - re, O + re + 1e-6, st):
            for x in np.arange(O - re, O + re + 1e-6, st):
                d = np.hypot(x - O, y - O)
                if d > re:
                    continue
                a = np.degrees(np.arctan2(x - O, O - y))
                yield x, y, side, 0
                if d > R * 0.35 and abs(a) > 25:
                    yield x, y, side, a


SP = list(spots())
u, v = np.meshgrid(np.arange(48), np.arange(48))


def looks(D, L):  # L: rows of x,y,side,angle,flip -> pictures, and whether a figure can be there
    soft = {q: cv2.GaussianBlur(D, (0, 0), 0.55 * q / 48) for q in SIDES}
    X = np.zeros((len(L), 48, 48), np.float32)
    ok = np.zeros(len(L), bool)
    for i, (x, y, side, a, fl, zoom) in enumerate(L):
        st = side * zoom / 48
        ca, sa = np.cos(np.radians(a)) * st, np.sin(np.radians(a)) * st
        px = (x + ca * (u - 24) - sa * (v - 24)).astype(np.float32)
        py = (y + sa * (u - 24) + ca * (v - 24)).astype(np.float32)
        p = cv2.remap(soft[side], px, py, cv2.INTER_LINEAR)
        w = cv2.remap(IN, px, py, cv2.INTER_NEAREST)
        sh = (p * w).sum() / max(w.sum(), 1)
        p = np.where(w > 0, 1 - p if fl else p, 0)
        X[i] = p
        ok[i] = w.mean() > 0.8 and p.std() > 0.08 and (sh > 0.45 if fl else 0.04 < sh < 0.75)
    return X, ok


class Net:
    def __init__(self, path="net.npz"):
        self.p = {k: tf.constant(v) for k, v in np.load(path).items()}

    @tf.function(input_signature=[tf.TensorSpec((None, 48, 48), tf.float32)])
    def f(self, x):
        q, w = tf.nn.moments(x, [1, 2], keepdims=True)
        x = ((x - q) / (tf.sqrt(w) + 0.05))[..., None]
        for i in range(4):
            x = tf.nn.max_pool2d(tf.nn.relu(tf.nn.conv2d(x, self.p[f"c{i}"], 1, "SAME") + self.p[f"b{i}"]), 2, 2, "VALID")
        x = tf.reshape(x, (-1, self.p["d0"].shape[0]))
        return tf.nn.softmax(tf.nn.relu(x @ self.p["d0"] + self.p["e0"]) @ self.p["d1"] + self.p["e1"])

    def __call__(self, X):
        return (
            np.concatenate([self.f(tf.constant(X[i : i + 512])).numpy() for i in range(0, len(X), 512)])
            if len(X)
            else np.zeros((0, s.NOTHING + 1))
        )


NUDGE = [(0, 0, 1), (0.07, 0, 1), (-0.07, 0, 1), (0, 0.07, 1), (0, -0.07, 1), (0, 0, 1.12), (0, 0, 0.9)]


def scan(net, D, limit=0.3, most=8, raw=False):
    L = [(x, y, q, a, f, 1) for x, y, q, a in SP for f in (0, 1)]
    X, ok = looks(D, L)
    L = [l for l, o in zip(L, ok) if o]
    X = X[ok]
    P = net(X)
    b = P[:, :-1].max(1)
    keep = b > 0.03
    if raw:
        return X[keep], b[keep]
    close = lambda a, b, f=0.55: np.hypot(a[0] - b[0], a[1] - b[1]) < f * max(a[2], b[2])
    firm = []
    for i in sorted(np.flatnonzero(keep), key=lambda i: -b[i]):
        if sum(close(k, L[i]) for k in firm) >= 3:
            continue
        firm.append(L[i])
        if len(firm) == 40:
            break
    if not firm:
        return []
    X, _ = looks(D, [(x + dx * q, y + dy * q, q, a, f, z) for x, y, q, a, f, _ in firm for dx, dy, z in NUDGE])
    P = net(X).reshape(len(firm), len(NUDGE), -1).mean(1)
    out = []
    for i in np.argsort(-P[:, :-1].max(1)):
        if P[i, :-1].max() < limit or len(out) == most:
            break
        n = P[i, :-1].argmax()
        same = [o for o in out if o[1][:-1].argmax() == n]
        if len(same) < 2 and not any(close(o[0], firm[i], 1 if o[1][:-1].argmax() == n else 0.55) for o in out):
            out.append((firm[i], P[i]))
    return out


def empty_cup(m):
    """An invented cup: mazes of grounds in rings and patches, clean china near the lip, and no figure."""
    g = m.g
    A, B = [m.T[g.integers(len(m.T))] for _ in range(2)]
    w = m.S[g.integers(len(m.S))][:n, :n]
    big = cv2.resize(m.S[g.integers(len(m.S))][:80, :80], (n, n), interpolation=cv2.INTER_CUBIC)
    mix = 1 / (1 + np.exp(-big * 4))
    D = A[:n, :n] * mix + B[:n, :n] * (1 - mix)
    r = np.hypot(xx - O, yy - O) / R
    t = np.arctan2(yy - O, xx - O)
    D = np.clip(D + g.uniform(0, 0.35) * np.sin(r * g.uniform(25, 70) + w * g.uniform(0.3, 1.5)), 0, 1)
    edge = g.uniform(0.62, 0.95) + 0.06 * np.sin(t * g.integers(1, 5) + g.uniform(0, 6)) + w * 0.012
    D = D / (1 + np.exp((r - edge) * g.uniform(30, 120)))
    if g.random() < 0.6:
        a = g.uniform(-3, 3)
        D = D * (1 - np.exp(-(((t - a) / g.uniform(0.05, 0.3)) ** 2)) * (r > 0.4))
    return (D * IN).astype(np.float32)


def cup(m):
    """Crisper relative of empty_cup: fine mazes, stretched along the wall as real grounds are, with runs down from the lip."""
    g = m.g
    m.runs = 1
    if g.random() < 0.35:
        return empty_cup(m)
    r = np.hypot(xx - O, yy - O) / R
    t = np.arctan2(yy - O, xx - O)
    w = m.S[g.integers(len(m.S))][:n, :n]
    w2 = m.S[g.integers(len(m.S))][-n:, -n:]
    lam = g.uniform(1.1, 2.6)
    N = g.normal(0, 1, (420, 1900)).astype(np.float32)
    st = g.uniform(1, 3)
    N = cv2.GaussianBlur(N, (0, 0), sigmaX=lam * st, sigmaY=lam) - cv2.GaussianBlur(N, (0, 0), sigmaX=lam * st * 1.8, sigmaY=lam * 1.8)
    N /= N.std()
    A = cv2.remap(
        N,
        ((t / np.pi + 1) * 949).astype(np.float32),
        (r * 330 + 20 + w * g.uniform(0, 6)).astype(np.float32),
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REFLECT,
    )  # rolled onto the wall
    lam = g.uniform(1.2, 3)
    F = g.normal(0, 1, (n, n)).astype(np.float32)
    F = cv2.GaussianBlur(F, (0, 0), lam) - cv2.GaussianBlur(F, (0, 0), lam * 1.8)
    F /= F.std()
    k = 1 / (1 + np.exp((r - g.uniform(0.25, 0.6)) * 20))
    A = A * (1 - k) + F * k
    big = cv2.resize(m.S[g.integers(len(m.S))][:70, :70], (n, n), interpolation=cv2.INTER_CUBIC)
    ring = sum(g.uniform(0.2, 1.1) * np.cos(r * g.uniform(6, 28) + g.uniform(0, 6) + w * g.uniform(0, 0.6)) for _ in range(2))
    D = 1 / (1 + np.exp(-(A + big * g.uniform(0.2, 1.3) + ring + g.uniform(-1, 0.9)) * g.uniform(3, 10)))
    edge = g.uniform(0.6, 0.93) + 0.05 * np.sin(t * g.integers(1, 5) + g.uniform(0, 6)) + w2 * g.uniform(0.004, 0.02)
    D = D / (1 + np.exp(np.clip((r - edge) * g.uniform(50, 200), -40, 40)))
    m.runs = int(g.integers(1, 7)) if g.random() < 0.5 else 0
    for _ in range(m.runs):  # runs and cracks
        a = g.uniform(-3.1, 3.1)
        P = [
            (O + R * q * np.cos(a + g.normal(0, 0.04)), O + R * q * np.sin(a + g.normal(0, 0.04)))
            for q in np.linspace(edge.mean() - g.uniform(0.1, 0.4), min(0.98, edge.mean() + g.uniform(0, 0.3)), 6)
        ]
        L = np.zeros((n, n), np.float32)
        cv2.polylines(L, [np.int32(P)], False, 1, int(g.integers(1, 7)), cv2.LINE_AA)
        D = np.maximum(D, L) if g.random() < 0.6 else D * (1 - L)
    return (np.clip(D, 0, 1) * IN).astype(np.float32)


def plant(m, D, strokes, x, y, side, angle, flip, clear=None):
    """Draws one figure into the cup, dark on china or white in grounds."""
    a = np.radians(angle)
    k = 96 / side
    ca, sa = np.cos(a) * k, np.sin(a) * k
    M = np.float32([[ca, sa, 48 - ca * x - sa * y], [-sa, ca, 48 + sa * x - ca * y]])
    P = 1 - D if flip else D
    t = cv2.warpAffine(P, M, (96, 96), flags=cv2.INTER_LINEAR)
    im = m.figure(strokes, tex=t, clear=clear).astype(np.float32)
    f = np.zeros((96, 96), np.float32)
    f[4:92, 4:92] = 1
    f = cv2.GaussianBlur(f, (0, 0), 2)
    W = cv2.WARP_INVERSE_MAP
    q = cv2.warpAffine(im, M, (n, n), flags=cv2.INTER_LINEAR | W)
    f = cv2.warpAffine(f, M, (n, n), flags=cv2.INTER_LINEAR | W)
    P = P * (1 - f) + q * f
    return ((1 - P if flip else P) * IN).astype(np.float32)


def place(m, D, dood, lo, hi, many, clear=None):
    g = m.g
    F = []
    for _ in range(40):
        if len(F) == many:
            break
        side = float(np.exp(g.uniform(np.log(76), np.log(250))))
        q = (R * EDGE - side * 0.5) * np.sqrt(g.random())
        b = g.uniform(-np.pi, np.pi)
        x, y = O + q * np.sin(b), O - q * np.cos(b)
        if any(np.hypot(x - f[1], y - f[2]) < 0.6 * (side + f[3]) for f in F):
            continue
        i = int(g.integers(s.NOTHING))
        an = 0.0 if g.random() < 0.5 or q < R * 0.35 else float(np.degrees(b))
        an += g.uniform(-8, 8)
        fl = bool(g.random() < 0.4)
        D = plant(m, D, dood[s.NAMES[i]][int(g.integers(lo, hi))], x, y, side, an, fl, clear)
        F.append((i, x, y, side, an, fl))
    return D, F
