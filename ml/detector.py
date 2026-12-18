from collections import deque

import numpy as np
from scipy.stats import linregress
from sklearn.ensemble import IsolationForest
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

VERSION = "nominal-v1"


def features(z):
    return [
        z[-1],
        np.mean(z),
        np.std(z),
        linregress(np.arange(len(z)), z).slope if len(z) > 1 else 0,
    ]


def train():
    rng = np.random.default_rng(71)
    windows = [rng.normal(size=int(rng.integers(1, 21))) for _ in range(600)]
    return make_pipeline(
        StandardScaler(),
        IsolationForest(n_estimators=48, contamination=0.02, random_state=71),
    ).fit([features(w) for w in windows])


class Detector:
    def __init__(self, model):
        self.model = model
        self.window = deque(maxlen=20)

    def evaluate(self, z, settings):
        if z is None:
            return dict(severity="critical", reason="No sample received", votes=[], health=0)
        history = list(self.window)
        lo, hi = np.percentile(history, [25, 75]) if len(history) >= 8 else (-0.674, 0.674)
        margin = max(0.5, hi - lo) * settings.threshold / 2
        self.window.append(z)
        x = features(list(self.window))
        score = float(self.model.decision_function([x])[0])
        tests = {
            "Z": abs(z) > settings.threshold,
            "IQR": z < lo - margin or z > hi + margin,
            "Forest": score < 0,
        }
        votes = [k for k, v in tests.items() if v]
        hit = len(votes) >= 2 if settings.method == "Consensus" else tests[settings.method]
        return dict(
            severity=("critical" if abs(z) > 6 else "warning") if hit else "normal",
            reason=f"{', '.join(votes) or 'Within limits'} · z {z:+.2f} · slope {x[3]:+.2f} σ/sample",
            votes=votes,
            health=max(0, 100 - round(abs(z) * 9)) if hit else 100,
            mean=round(float(x[1]), 3),
            std=round(float(x[2]), 3),
            forest=round(score, 4),
            z=round(z, 3),
        )
