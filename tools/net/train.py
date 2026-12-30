"""python train.py rounds : first training on data.npz, saves net.npz."""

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
X, y, Xt, yt = (Z[k] for k in ("X", "y", "Xt", "yt"))
i = x = tf.keras.Input((48, 48, 1))
for k, w in enumerate(W):
    x = l.MaxPooling2D(2)(l.Conv2D(w, 3, padding="same", activation="relu", kernel_initializer="he_normal", name=f"c{k}")(x))
x = l.Dropout(0.3)(l.Dense(H, activation="relu", kernel_initializer="he_normal", name="d0")(l.Dropout(0.2)(l.Flatten()(x))))
m = tf.keras.Model(i, l.Dense(C, name="d1")(x))


def prep(a):
    a = tf.cast(a, tf.float32) / 255
    q, v = tf.nn.moments(a, [1, 2], keepdims=True)
    return ((a - q) / (tf.sqrt(v) + 0.05))[..., None]


n = len(X) // B
steps = E * n
lr = tf.keras.optimizers.schedules.CosineDecay(1e-4, steps - n // 2, 1e-2, warmup_target=2.5e-3, warmup_steps=n // 2)
opt = tf.keras.optimizers.AdamW(lr, weight_decay=1e-3, clipnorm=1.0)


@tf.function
def step(a, t):
    with tf.GradientTape() as g:
        L = tf.reduce_mean(tf.nn.softmax_cross_entropy_with_logits(tf.one_hot(t, C) * 0.95 + 0.05 / C, m(prep(a), training=True)))
    opt.apply_gradients(zip(g.gradient(L, m.trainable_variables), m.trainable_variables))
    return L


f = tf.function(lambda a: m(prep(a), training=False))
r = np.random.default_rng(0)
t0 = time.time()
print("numbers in the net:", m.count_params(), flush=True)
for e in range(E):
    o = r.permutation(len(X))
    T = 0
    for j in range(n):
        b = np.sort(o[j * B : j * B + B])
        a = X[b]
        a = a[:, :, ::-1] if r.random() < 0.5 else a
        v = step(tf.constant(a), tf.constant(y[b]))
        T += float(v) if j % 20 == 0 else 0
        if e == 0 and j == 60:
            print(f"about {(time.time() - t0) / 61 * n:.0f}s a round", flush=True)
    q = np.concatenate([f(tf.constant(Xt[j : j + 500])).numpy() for j in range(0, len(Xt), 500)])
    a = q.argmax(1)
    g = yt < s.NOTHING
    print(
        f"round {e + 1}: loss {T / (n / 20):.2f} | figures right {(a == yt)[g].mean():.0%}, top 3 {np.mean([u in z for u, z in zip(yt[g], q[g].argsort(1)[:, -3:])]):.0%} | nothing kept {(a == yt)[~g].mean():.0%} | {time.time() - t0:.0f}s",
        flush=True,
    )
    P = {}
    [
        P.update({k: m.get_layer(k).get_weights()[0], k.replace("c", "b").replace("d", "e"): m.get_layer(k).get_weights()[1]})
        for k in ("c0", "c1", "c2", "c3", "d0", "d1")
    ]
    np.savez("net.npz", **P)
