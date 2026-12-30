"""Invented coffee grounds, and doodles drawn into them. Run it to make the first training set, data.npz."""

import time, numpy as np, cv2, multiprocessing as mp, doodles as s

G = 640


def sheet(g):
    """A sheet of coffee texture: a maze of ridges whose density drifts from clean china to solid grounds."""
    lam = g.uniform(1.3, 5)
    r = g.uniform(1, 3.2)
    w = g.normal(0, 1, (G, G)).astype(np.float32)
    n = cv2.GaussianBlur(w, (0, 0), sigmaX=lam * r, sigmaY=lam) - cv2.GaussianBlur(w, (0, 0), sigmaX=lam * r * 1.8, sigmaY=lam * 1.8)
    f = cv2.GaussianBlur(g.normal(0, 1, (G // 8, G // 8)).astype(np.float32), (0, 0), g.uniform(4, 12))
    f = cv2.resize(f / f.std(), (G, G), interpolation=cv2.INTER_CUBIC)
    M = cv2.getRotationMatrix2D((G / 2, G / 2), g.uniform(0, 180), 1.45)
    n = cv2.warpAffine(n / n.std(), M, (G, G))
    return 1 / (1 + np.exp(-(n + f * g.uniform(0.3, 1.6) + g.uniform(-1, 0.6)) * g.uniform(2, 9)))


def smooth(g):
    x = cv2.GaussianBlur(g.normal(0, 1, (G, G)).astype(np.float32), (0, 0), 5)
    return x / x.std()


class Mill:
    def __init__(m, g, n=70):
        m.g = g
        m.T = [sheet(g) for _ in range(n)]
        m.S = [smooth(g) for _ in range(6)]

    def cut(m, P, size=96):
        p = P[m.g.integers(len(P))]
        y, x = m.g.integers(0, G - size, 2)
        q = p[y : y + size, x : x + size]
        return (q.T if m.g.random() < 0.5 else q)[:: m.g.choice([-1, 1]), :: m.g.choice([-1, 1])].copy()

    def tex(m):
        g = m.g
        t = m.cut(m.T)
        if g.random() < 0.45:  # an edge of the grounds crosses the view, straight or curved
            yy, xx = np.mgrid[:96, :96]
            a = g.uniform(0, 6.28)
            d = (
                (xx - 48) * np.cos(a)
                + (yy - 48) * np.sin(a)
                + g.uniform(-40, 40)
                + ((xx - 48) * np.sin(a) - (yy - 48) * np.cos(a)) ** 2 * g.uniform(-0.006, 0.006)
                + m.cut(m.S) * g.uniform(0, 5)
            )
            e = 1 / (1 + np.exp(-d * g.uniform(0.3, 1.5)))
            t = t * e if g.random() < 0.7 else 1 - (1 - t) * e
        return t

    def end(m, im):
        g = m.g
        im = cv2.GaussianBlur(im.astype(np.float32), (0, 0), g.uniform(0.6, 2.4))
        lo, hi = (0, 1) if g.random() < 0.6 else (g.uniform(0, 0.3), g.uniform(0.6, 1))
        im = cv2.resize(im, (48, 48), interpolation=cv2.INTER_AREA) * (hi - lo) + lo
        return (np.clip(im + g.normal(0, 0.02, (48, 48)), 0, 1) * 255).astype(np.uint8)

    def figure(m, strokes, tex=None, clear=None):
        g = m.g
        sh = solid(strokes, m)
        t = m.tex() if tex is None else tex
        clear = g.uniform(0.25, 1) if clear is None else clear
        halo = cv2.GaussianBlur(cv2.dilate(sh, np.ones((2 * int(g.integers(1, 10)) + 1,) * 2, np.uint8)), (0, 0), 2.5)
        inner = 1 - g.uniform(0, 0.5) * (1 - m.cut(m.T))
        return np.maximum(sh * inner, t * (1 - clear * halo))

    def nothing(m, D):
        g = m.g
        k = g.random()
        if k < 0.6:
            return m.tex()
        if k < 0.8:
            b = m.cut(m.S)
            yy, xx = np.mgrid[:96, :96]
            b = b * 1.2 - ((xx - 48) ** 2 + (yy - 48) ** 2) / g.uniform(500, 1800) + g.uniform(-0.2, 0.9)
            return np.maximum(1 / (1 + np.exp(-b * g.uniform(4, 14))), m.tex() * g.uniform(0, 0.8))
        im = m.figure(D[s.NAMES[g.integers(s.NOTHING)]][int(g.integers(2000))])
        dx, dy = g.choice([-1, 1], 2) * g.integers(34, 62, 2)
        dx = 0 if g.random() < 0.5 else dx
        return cv2.warpAffine(im.astype(np.float32), np.float32([[1, 0, dx], [0, 1, dy]]), (96, 96), borderMode=cv2.BORDER_WRAP)


def solid(strokes, m, size=96, turn=25):
    g = m.g
    P = np.concatenate(strokes)
    lo, hi = P.min(0), P.max(0)
    k = size * g.uniform(0.6, 0.88) / max((hi - lo).max(), 1)
    a = np.radians(g.uniform(-turn, turn))
    R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]) * k * g.uniform(0.85, 1.12, 2)
    mid = (lo + hi) / 2
    off = size / 2 + g.uniform(-0.07, 0.07, 2) * size
    im = np.zeros((size, size), np.uint8)
    th = int(g.integers(5, 12))
    S = [((q - mid) @ R.T + off).astype(np.int32).reshape(-1, 1, 2) for q in strokes]
    cv2.polylines(im, S, False, 255, th)
    if g.random() < 0.6:
        cs, _ = cv2.findContours(cv2.morphologyEx(im, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8)), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        im = np.zeros_like(im)
        cv2.drawContours(im, cs, -1, 255, -1)
        if g.random() < 0.4:
            thin = np.zeros_like(im)
            cv2.polylines(thin, S, False, 255, int(g.integers(2, 4)))
            im[(thin > 0) & (cv2.erode(im, np.ones((9, 9), np.uint8)) > 0)] = 0
    yy, xx = np.mgrid[:size, :size].astype(np.float32)
    return (
        cv2.remap(im, xx + m.cut(m.S) * g.uniform(0.5, 2.4), yy + m.cut(m.S) * g.uniform(0.5, 2.4), cv2.INTER_LINEAR).astype(np.float32)
        / 255
    )


def work(a):
    seed, J = a
    m = Mill(np.random.default_rng(seed))
    D = s.load()
    return np.stack([m.end(m.figure(D[s.NAMES[c]][j]) if c < s.NOTHING else m.nothing(D)) for c, j in J]), np.array(
        [c for c, _ in J], np.int32
    )


def build(per, neg, lo, hi, seed, n=16):
    g = np.random.default_rng(seed)
    J = [(c, int(j)) for c in range(s.NOTHING) for j in g.integers(lo, hi, per)] + [(s.NOTHING, 0)] * neg
    g.shuffle(J)
    with mp.Pool(4) as p:
        r = p.map(work, [(seed * 100 + i, J[i::n]) for i in range(n)], chunksize=1)
    return np.concatenate([a for a, _ in r]), np.concatenate([b for _, b in r])


if __name__ == "__main__":
    t = time.time()
    s.load()
    X, y = build(3000, 34000, 0, 2000, 1)
    Xt, yt = build(40, 1500, 2000, 2200, 2, 4)
    np.savez("data.npz", X=X, y=y, Xt=Xt, yt=yt)
    print(X.shape, Xt.shape, f"{time.time() - t:.0f}s")
    cv2.imwrite(
        "samples.png",
        cv2.resize(
            255
            - np.vstack(
                [np.hstack(X[y == c][:18]) for c in (0, 1, 3, 11, 30, 47, 48, 51, 2, 32, s.NOTHING, s.NOTHING)]
                + [np.hstack(X[y == s.NOTHING][20:38])]
            ),
            None,
            fx=1.5,
            fy=1.5,
        ),
    )
