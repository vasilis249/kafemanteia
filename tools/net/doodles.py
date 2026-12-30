"""Doodles (Quick, Draw!, CC BY 4.0) and a few hand-made outlines, drawn so that they look like coffee grounds."""

import json, os, pickle, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
QD = dict(
    bird="bird",
    fish="fish",
    snake="snake",
    cat="cat",
    dog="dog",
    horse="horse",
    rabbit="rabbit",
    swan="swan",
    duck="duck",
    butterfly="butterfly",
    spider="spider",
    tree="tree",
    palm="palm tree",
    flower="flower",
    leaf="leaf",
    mushroom="mushroom",
    mountain="mountain",
    sun="sun",
    crescent="moon",
    star="star",
    clouds="cloud",
    lightning="lightning",
    circle="circle",
    square="square",
    triangle="triangle",
    line="line",
    eye="eye",
    face="face",
    hand="hand",
    foot="foot",
    key="key",
    crown="crown",
    house="house",
    bridge="bridge",
    ladder="ladder",
    fence="fence",
    sword="sword",
    axe="axe",
    umbrella="umbrella",
    envelope="envelope",
    hat="hat",
    boat="sailboat",
    airplane="airplane",
    snail="snail",
    elephant="elephant",
    apple="apple",
    scissors="scissors",
)
MADE = ["heart", "arrow", "cross", "forked_line", "path", "anchor", "question_mark"]
NAMES = list(QD) + MADE
NOTHING = len(NAMES)


def fetch(q, size=1_700_000):
    r = urllib.request.Request(
        "https://storage.googleapis.com/quickdraw_dataset/full/simplified/" + urllib.parse.quote(q) + ".ndjson",
        headers={"Range": f"bytes=0-{size}"},
    )
    out = []
    for l in urllib.request.urlopen(r, timeout=60).read().split(b"\n")[:-1]:
        d = json.loads(l)
        if d["recognized"]:
            out.append([np.array(s, np.float32).T for s in d["drawing"]])
    return out[:2200]


def made(name, g):
    t = np.linspace(0, 2 * np.pi, 40)
    u = lambda a, b: g.uniform(a, b)
    c = lambda *p: np.array(p, np.float32)
    bend = lambda a, b, k: np.array(
        [np.add(np.multiply(1 - s, a), np.multiply(s, b)) + [k * np.sin(np.pi * s), 0] for s in np.linspace(0, 1, 9)], np.float32
    )
    if name == "heart":
        return [
            np.stack(
                [
                    128 + u(6, 7.5) * 16 * np.sin(t) ** 3,
                    120 - u(6, 7.5) * (13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)),
                ],
                1,
            ).astype(np.float32)
        ]
    if name == "arrow":
        w, h = u(35, 75), u(45, 90)
        return [bend((128, 250), (128, 10), u(-15, 15)), c((128 - w, 10 + h), (128, 10), (128 + w, 10 + h))]
    if name == "cross":
        y = u(60, 130)
        w = u(60, 115)
        return [bend((128, 8), (128, 248), u(-10, 10)), bend((128 - w, y), (128 + w, y + u(-12, 12)), 0)]
    if name == "forked_line":
        y = u(90, 170)
        a, b = u(35, 110), u(35, 110)
        return [
            bend((128, 250), (128, y), u(-20, 20)),
            bend((128, y), (128 - a, u(5, 40)), u(-12, 12)),
            bend((128, y), (128 + b, u(5, 40)), u(-12, 12)),
        ]
    if name == "path":
        g2 = u(22, 55)
        k = u(-55, 55)
        return [bend((128 - g2, 250), (128 - g2 * u(0.6, 1.1), 6), k), bend((128 + g2, 250), (128 + g2 * u(0.6, 1.1), 6), k)]
    if name == "anchor":
        a = np.linspace(0.12 * np.pi, 0.88 * np.pi, 14)
        r = u(70, 95)
        s = u(12, 22)
        return [
            bend((128, 45), (128, 238), 0),
            bend((128 - u(35, 55), 75), (128 + u(35, 55), 75), 0),
            np.stack([128 + r * np.cos(a), 150 + r * np.sin(a)], 1).astype(np.float32),
            np.stack([128 + s * np.cos(t), 25 + s * np.sin(t)], 1).astype(np.float32),
        ]
    a = np.linspace(-np.pi, 0.45 * np.pi, 16)
    r = u(48, 65)
    return [
        np.concatenate([np.stack([128 + r * np.cos(a), 75 + r * np.sin(a)], 1), [[128, 175]]]).astype(np.float32),
        c((127, 228), (129, 232)),
    ]


def load():
    p = os.path.join(HERE, "doodles.pkl")
    if not os.path.exists(p):
        with ThreadPoolExecutor(8) as e:
            d = dict(zip(QD, e.map(fetch, QD.values())))
        g = np.random.default_rng(5)
        d.update({n: [made(n, g) for _ in range(2200)] for n in MADE})
        pickle.dump(d, open(p, "wb"))
    return pickle.load(open(p, "rb"))
