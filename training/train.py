import json, sys, time
import numpy as np, pandas as pd
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel as C, RationalQuadratic as RQ, WhiteKernel as W
from sklearn.model_selection import train_test_split, GroupKFold
from sklearn.metrics import r2_score, mean_squared_error

d = pd.read_excel(sys.argv[1])
FEATS = ["GGBS_AMODE(kcal/mol)", "Na2O", "Ms", "Superplasticizer", "Water/GGBS", "Fine_aggre/GGBS",
         "Corase_aggre/GGBS", "Base_temp", "Additional_temp", "Ln(Energy+1)", "Relative_humidity(%)",
         "Aspect_ratio", "Equiv_length(mm)", "Ln(Age+1)"]
X = d[FEATS].values.astype(float); y = d["Compressive_strength(MPa)"].values.astype(float)
groups = d["Source_reference"].astype(str).values


def make():
    k = C(1.0, (1e-2, 1e3)) * RQ(length_scale=1.0, alpha=1.0, length_scale_bounds=(1e-2, 1e2),
                                 alpha_bounds=(1e-3, 1e3)) + W(0.1, (1e-4, 1.0))
    return GaussianProcessRegressor(k, normalize_y=True, n_restarts_optimizer=0, random_state=0)


def fit(Xtr, ytr):
    mu, sd = Xtr.mean(0), Xtr.std(0); sd[sd == 0] = 1
    g = make().fit((Xtr - mu) / sd, ytr)
    return g, mu, sd


res = {"random_8020": [], "group_5fold": []}
for seed in (10, 20, 30):
    t = time.time()
    # 依強度分層（分位數分箱），對應論文 stratified 切分
    bins = pd.qcut(y, 10, labels=False, duplicates="drop")
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=seed, stratify=bins)
    g, mu, sd = fit(Xtr, ytr)
    p = g.predict((Xte - mu) / sd)
    res["random_8020"].append((r2_score(yte, p), mean_squared_error(yte, p) ** .5))
    print("seed", seed, res["random_8020"][-1], g.kernel_, f"{time.time()-t:.0f}s", flush=True)

oof = np.zeros_like(y)
for tr, te in GroupKFold(5).split(X, y, groups):
    g, mu, sd = fit(X[tr], y[tr]); oof[te] = g.predict((X[te] - mu) / sd)
    res["group_5fold"].append((r2_score(y[te], oof[te]), mean_squared_error(y[te], oof[te]) ** .5))
print("group", res["group_5fold"], "overall", r2_score(y, oof), mean_squared_error(y, oof) ** .5, flush=True)

# 隨機 5 折 OOF 殘差（作為局部不確定度依據）
from sklearn.model_selection import KFold
oof_r = np.zeros_like(y)
for tr, te in KFold(5, shuffle=True, random_state=0).split(X):
    g, mu, sd = fit(X[tr], y[tr]); oof_r[te] = g.predict((X[te] - mu) / sd)
print("random5 OOF", r2_score(y, oof_r), mean_squared_error(y, oof_r) ** .5, flush=True)

# 全資料最終模型
g, mu, sd = fit(X, y)
Xs = (X - mu) / sd
k = g.kernel_
model = {
    "features": FEATS, "x_mean": mu.tolist(), "x_std": sd.tolist(),
    "y_mean": float(g._y_train_mean), "y_std": float(g._y_train_std),
    "const": float(k.k1.k1.constant_value), "length_scale": float(k.k1.k2.length_scale),
    "rq_alpha": float(k.k1.k2.alpha), "noise": float(k.k2.noise_level),
    "X": [[float(f"{v:.6g}") for v in row] for row in Xs],
    "alpha": [float(f"{v:.12g}") for v in g.alpha_.ravel()],
    "oof_residual": [float(f"{v:.4g}") for v in (y - oof_r)],
    "metrics": {"random_8020_R2_RMSE": res["random_8020"], "group_5fold_R2_RMSE": res["group_5fold"],
                "group_5fold_overall": [r2_score(y, oof), mean_squared_error(y, oof) ** .5],
                "random_5fold_overall": [r2_score(y, oof_r), mean_squared_error(y, oof_r) ** .5]},
    "train_pred_check": g.predict(Xs[:20]).tolist(),
}
json.dump(model, open(sys.argv[2], "w"), separators=(",", ":"))
print("kernel", k)
