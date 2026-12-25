"""Hand-written detections. Not model output, and not from a real cup."""

from kafemanteia.detect import Detection, Shape


def shape(id, symbol, confidence=0.7, zone="walls", clock=9, size="medium", attributes=(), **extra):
    fields = {"kind": "figure", "visible": f"made-up test shape for {symbol}", "made_of": "dark_grounds", "photo": "above",
              "box": {"left": 0, "top": 0, "right": 9, "bottom": 9}, "runs_found": 3} | extra
    names = [] if symbol == "unclear" else [{"symbol": symbol, "confidence": confidence}]
    return Shape(id=id, symbol=symbol, confidence=confidence, candidates=names, zone=zone, clock=clock, size=size,
                 attributes=list(attributes), **fields)


def cup(*shapes):
    return Detection(shapes=list(shapes), single_run_shapes=2, runs=3, photo_sizes={"above": (100, 100)})


EXAMPLE = cup(
    shape("s1", "bird", 0.82, "rim", 2, attributes=["flying"]),
    shape("s2", "mountain", 0.74, "walls", 9, "large"),
    shape("s3", "anchor", 0.61, "bottom", None),
    shape("s4", "key", 0.55, "rim", 11, "small"),
    shape("s5", "cat", 0.48, "walls", 4),
    shape("s6", "dot", 0.45, "walls", 8, "small", attributes=["several"], kind="dots"),
    shape("s7", "path", 0.66, "walls", 1, "large", kind="path"),
    shape("s8", "unclear", 0.2, "walls", 12, "large", kind="patch"),
    shape("s9", "scales", 0.5, "saucer", 3),
)
