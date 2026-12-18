"""Independent synthetic test stream. No test sample is used to fit the forest."""

import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

from backend.contracts import Settings

from .detector import Detector, train


def stream():
    rng = np.random.default_rng(2027)
    for kind in ["overheat", "cooling", "surge", "drift", "missing", "failure"]:
        for i in range(100):
            bad = 50 <= i < 75
            z = rng.normal() + 0.6 * np.sin(i * 0.18)
            if bad:
                if kind in ("failure", "missing") and (i % 2 or kind == "failure"):
                    z = None
                else:
                    z += {
                        "overheat": 10,
                        "cooling": -8,
                        "drift": 0.25 * (i - 49),
                        "surge": 8 * (-1) ** i,
                    }.get(kind, 0)
            yield kind, i, z, bad


def evaluate():
    model = train()
    rows = []
    for kind, i, z, bad in stream():
        if i == 0:
            d = Detector(model)
        r = d.evaluate(z, Settings())
        for method in ["Z", "IQR", "Forest", "Consensus"]:
            hit = z is None or (
                len(r["votes"]) >= 2 if method == "Consensus" else method in r["votes"]
            )
            rows.append((kind, i, method, bad, hit))
    df = pd.DataFrame(rows, columns=["scenario", "t", "method", "label", "prediction"])
    for name, g in df.groupby("method"):
        tn, fp, fn, tp = confusion_matrix(g.label, g.prediction).ravel()
        p, r, f, _ = precision_recall_fscore_support(g.label, g.prediction, average="binary")
        delays = g[g.label & g.prediction].groupby("scenario").t.min() - 50
        print(
            f"{name}: P {p:.3f}, R {r:.3f}, F1 {f:.3f}, FPR {fp / (tn + fp):.3f}, TN/FP/FN/TP {tn}/{fp}/{fn}/{tp}, median delay {delays.median()} samples ({len(delays)}/6)"
        )
    return df


if __name__ == "__main__":
    evaluate()
