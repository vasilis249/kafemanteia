"""A drawn cup for tests. It is not a real photo and says nothing about real detection quality."""

import cv2
import numpy as np
from PIL import Image


def drawn_cup(size=(1600, 1200), handle_clock=6, seed=1) -> Image.Image:
    w, h = size
    rng = np.random.default_rng(seed)
    canvas = np.full((h, w, 3), (196, 186, 170), np.uint8)
    centre, radius = (w // 2, h // 2), int(min(w, h) * 0.36)
    angle = np.deg2rad(handle_clock * 30 - 90)
    tip = (int(centre[0] + np.cos(angle) * radius * 1.2), int(centre[1] + np.sin(angle) * radius * 1.2))
    cv2.line(canvas, centre, tip, (240, 238, 232), radius // 4)
    cv2.circle(canvas, centre, radius, (244, 242, 236), -1)
    for _ in range(140):  # grounds
        a, r = rng.uniform(0, 2 * np.pi), radius * 0.92 * rng.uniform(0.1, 1)
        spot = (int(centre[0] + np.cos(a) * r), int(centre[1] + np.sin(a) * r))
        axes = (int(rng.integers(6, 60)), int(rng.integers(4, 26)))
        cv2.ellipse(canvas, spot, axes, float(rng.uniform(0, 180)), 0, 360, (58, 36, 24), -1)
    noise = rng.normal(0, 4, canvas.shape)
    return Image.fromarray(np.clip(canvas + noise, 0, 255).astype(np.uint8))
