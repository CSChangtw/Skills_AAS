"""postprocess.py — 將 train.py 輸出之 gpr_full.json 加上適用域資訊，產生 Skill 用 gpr_model.json

用法：python postprocess.py Curated_AAS_Dataset_v261207.xlsx gpr_full.json gpr_model.json
加入：x_min／x_max、跨文獻最近距離 p50／p95、漿體／砂漿／混凝土 2.5–97.5 百分位範圍；移除 train_pred_check。
"""
import json, sys
import numpy as np, pandas as pd

xlsx, src, dst = sys.argv[1:4]
m = json.load(open(src))
d = pd.read_excel(xlsx)
X = d[m["features"]].values.astype(float)
m["x_min"] = X.min(0).tolist(); m["x_max"] = X.max(0).tolist()

# 與他篇文獻最近點之距離（標準化空間）
codes = pd.factorize(d["Source_reference"].astype(str))[0]
Xs = np.array(m["X"])
D = ((Xs[:, None, :] - Xs[None, :, :]) ** 2).sum(-1)
D[codes[:, None] == codes[None, :]] = np.inf
nn = np.sqrt(D.min(1))
m["nn_p50"] = float(np.percentile(nn, 50)); m["nn_p95"] = float(np.percentile(nn, 95))
m["nn_basis"] = "nearest point from a different source"


def typ(r):
    return "concrete" if r["Corase_aggre/GGBS"] > 0 else ("mortar" if r["Fine_aggre/GGBS"] > 0 else "paste")


d["type"] = d.apply(typ, axis=1)
rng = {}
for t, g in d.groupby("type"):
    rng[t] = {"n": int(len(g))}
    for c, k in (("Na2O", "na2o"), ("Ms", "ms"), ("Water/GGBS", "w"), ("GGBS_AMODE(kcal/mol)", "amode"),
                 ("Age", "age"), ("Equiv_length(mm)", "eq_len")):
        rng[t][k] = [round(float(g[c].quantile(0.025)), 3), round(float(g[c].quantile(0.975)), 3)]
m["type_ranges_p2_5_p97_5"] = rng
m.pop("train_pred_check", None)
m["source"] = "Retrained GPR on Curated_AAS_Dataset_v261207 (He, Li & Gong 2027; CC BY-NC 4.0)"
json.dump(m, open(dst, "w"), separators=(",", ":"))
print("written", dst, "nn_p50", m["nn_p50"], "nn_p95", m["nn_p95"])
