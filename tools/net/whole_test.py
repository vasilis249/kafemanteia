"""python whole_test.py net.npz : hides five unseen doodles in each of 100 invented cups, and counts names given on 100 cups without figures."""

import sys, multiprocessing as mp

LIMIT = 0.35  # the same as in scan/page.js


def part(a):
    path, seed, n = a
    import numpy as np, tensorflow as tf

    tf.config.threading.set_intra_op_parallelism_threads(1)
    tf.config.threading.set_inter_op_parallelism_threads(1)
    import cups as K, doodles as s, grounds as G2

    net = K.Net(path)
    g = np.random.default_rng(424242 + seed)
    m = G2.Mill(g, 20)
    d = s.load()
    empty = [K.cup(m) for _ in range(n)]
    planted = [K.place(m, K.cup(m), d, 2000, 2200, 5) for _ in range(n)]
    wrong = sum(len(K.scan(net, D, LIMIT)) for D in empty)
    given = found = right = top3 = hidden = 0
    for D, F in planted:
        hidden += len(F)
        for o, p in K.scan(net, D, LIMIT, 12):
            given += 1
            hit = [f for f in F if np.hypot(o[0] - f[1], o[1] - f[2]) < 0.35 * max(o[2], f[3])]
            if hit:
                found += 1
                right += p[:-1].argmax() == hit[0][0]
                top3 += hit[0][0] in p[:-1].argsort()[-3:]
    return [int(v) for v in (n, wrong, hidden, given, found, right, top3)]


if __name__ == "__main__":
    with mp.get_context("spawn").Pool(4) as p:
        n, wrong, hidden, given, found, right, top3 = map(sum, zip(*p.map(part, [(sys.argv[1], i, 25) for i in (1, 2, 3, 4)])))
    print(f"{wrong} names given on {n} cups without a figure")
    print(
        f"{hidden} figures hidden: {found} found ({found / hidden:.0%}), {right} named right ({right / hidden:.0%}), {top3} in the first three ({top3 / hidden:.0%})"
    )
    print(f"{given} names given: {right} right ({right / given:.0%})")
