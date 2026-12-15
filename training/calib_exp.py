import sys, numpy as np, pandas as pd, warnings
warnings.filterwarnings("ignore")
sys.argv += []
exec(open("train.py").read().split("res = {")[0])  # 共用資料與 fit()
oof = np.zeros_like(y)
for tr, te in GroupKFold(5).split(X, y, groups):
    g, mu, sd = fit(X[tr], y[tr]); oof[te] = g.predict((X[te] - mu) / sd)
np.save("group_oof.npy", oof)
rng = np.random.default_rng(0)
out = {"none": [], "offset": [], "ratio": []}
for k in (1, 3, 5):
    acc = {m: [] for m in out}
    for s in np.unique(groups):
        idx = np.where(groups == s)[0]
        if len(idx) < k + 5:
            continue
        for _ in range(20):
            cal = rng.choice(idx, k, replace=False); ev = np.setdiff1d(idx, cal)
            r = y[cal] - oof[cal]
            pr = {"none": oof[ev], "offset": oof[ev] + r.mean(),
                  "ratio": oof[ev] * (y[cal].sum() / max(oof[cal].sum(), 1e-6))}
            for m, p in pr.items():
                acc[m].append((y[ev] - p) ** 2)
    print("k", k, {m: round(float(np.sqrt(np.concatenate(v).mean())), 2) for m, v in acc.items()}, flush=True)
