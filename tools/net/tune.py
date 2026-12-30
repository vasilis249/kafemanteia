"""python tune.py rounds start.npz out.npz mined*.npz : goes on training with the network's own mistakes mixed in."""

import os, sys, time

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
import numpy as np, tensorflow as tf, doodles as s
from tensorflow.keras import layers as l

C = s.NOTHING + 1
W = [20, 40, 64, 96]
H = 192
E = int(sys.argv[1])
B = 256
Z = np.load("data.npz")
X0, y0, Xt, yt = (Z[k] for k in ("X", "y", "Xt", "yt"))
M = [np.load(p) for p in sys.argv[4:]]
X1 = np.concatenate([a["X"] for a in M])
y1 = np.concatenate([a["y"] for a in M])
print("mined", (y1 < s.NOTHING).sum(), (y1 == s.NOTHING).sum(), flush=True)
i = x = tf.keras.Input((48, 48, 1))
for k, w in enumerate(W):
    x = l.MaxPooling2D(2)(l.Conv2D(w, 3, padding="same", activation="relu", name=f"c{k}")(x))
x = l.Dropout(0.25)(l.Dense(H, activation="relu", name="d0")(l.Dropout(0.15)(l.Flatten()(x))))
m = tf.keras.Model(i, l.Dense(C, name="d1")(x))
P = np.load(sys.argv[2])
for k in ("c0", "c1", "c2", "c3", "d0", "d1"):
    m.get_layer(k).set_weights([P[k], P[k.replace("c", "b").replace("d", "e")]])


def prep(a):
    a = tf.cast(a, tf.float32) / 255
    q, v = tf.nn.moments(a, [1, 2], keepdims=True)
    return ((a - q) / (tf.sqrt(v) + 0.05))[..., None]


r = np.random.default_rng(len(X1))
per = int(os.environ.get("BASE", 90000))
n = (per + len(X1)) // B
opt = tf.keras.optimizers.AdamW(
    tf.keras.optimizers.schedules.CosineDecay(1e-4, E * n - n // 4, 2e-2, warmup_target=1.1e-3, warmup_steps=n // 4),
    weight_decay=1e-3,
    clipnorm=1.0,
)


@tf.function
def step(a, t):
    with tf.GradientTape() as g:
        L = tf.reduce_mean(tf.nn.softmax_cross_entropy_with_logits(tf.one_hot(t, C) * 0.95 + 0.05 / C, m(prep(a), training=True)))
    opt.apply_gradients(zip(g.gradient(L, m.trainable_variables), m.trainable_variables))
    return L


f = tf.function(lambda a: m(prep(a), training=False))
t0 = time.time()
for e in range(E):
    o = r.permutation(np.concatenate([r.choice(len(X0), per, False), len(X0) + np.arange(len(X1))]))
    T = 0
    for j in range(n):
        b = o[j * B : j * B + B]
        u = b[b < len(X0)]
        v = b[b >= len(X0)] - len(X0)
        a = np.concatenate([X0[u], X1[v]])
        t = np.concatenate([y0[u], y1[v]])
        a = a[:, :, ::-1] if r.random() < 0.5 else a
        q = step(tf.constant(a), tf.constant(t))
        T += float(q) if j % 20 == 0 else 0
    q = np.concatenate([f(tf.constant(Xt[j : j + 500])).numpy() for j in range(0, len(Xt), 500)])
    a = q.argmax(1)
    g = yt < s.NOTHING
    print(
        f"round {e + 1}: loss {T / (n / 20):.2f} | figures right {(a == yt)[g].mean():.0%}, top 3 {np.mean([u in z for u, z in zip(yt[g], q[g].argsort(1)[:, -3:])]):.0%} | nothing kept {(a == yt)[~g].mean():.0%} | {time.time() - t0:.0f}s",
        flush=True,
    )
    D = {}
    [
        D.update({k: m.get_layer(k).get_weights()[0], k.replace("c", "b").replace("d", "e"): m.get_layer(k).get_weights()[1]})
        for k in ("c0", "c1", "c2", "c3", "d0", "d1")
    ]
    np.savez(sys.argv[3], **D)
