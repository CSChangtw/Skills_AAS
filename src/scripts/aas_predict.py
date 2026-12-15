#!/usr/bin/env python3
"""aas_predict.py — 鹼激發爐石（AAS）抗壓強度預測（GPR 替代模型）

模型：依 He, Li & Gong (2027) CCR 213:108457 之方法（GPR，常數×有理二次＋白雜訊），
以作者公開資料庫 Curated_AAS_Dataset_v261207（3,053 筆，CC BY-NC 4.0）之 14 個特徵重新訓練。
特徵：AMODE、Na2O/GGBS、Ms、減水劑/GGBS、水/GGBS、細骨材/GGBS、粗骨材/GGBS、基準溫度、
附加溫度、ln(養護能量)、RH、長寬比、等效長度、ln(齡期+1)。（公開版無氧化物與 Blaine 細度）

只需標準函式庫；有 numpy 時自動加速。不連網。

命令列：
  python aas_predict.py predict --amode 298.5 --na2o 7 --ms 1.5 --w 0.40 --age 28 [--fa 2 --ca 2.5 --specimen cyl100]
  python aas_predict.py curve   --amode 298.5 --na2o 7 --ms 1.5 --w 0.40           # 1–180 天強度發展
  python aas_predict.py design  --amode 298.5 --target 40 --age 28 [--w-max 0.45 --specimen cyl100 --activator silicate]
  python aas_predict.py calibrate --amode 298.5 --trials trials.json               # 以自家試拌校正
函式式呼叫：import aas_predict; print(aas_predict.run("predict --amode 298 --na2o 6 --ms 1.5 --w 0.4 --age 28"))
"""
import argparse, json, math, os, shlex, sys

try:
    import numpy as np
except ImportError:  # 純 Python 備援
    np = None

HERE = os.path.dirname(os.path.abspath(__file__))
_M = None

SPECIMENS = {  # 名稱: (長寬比, 等效長度 mm, 說明)
    "cube50": (1.0, 50.0, "50 mm 立方體"), "cube100": (1.0, 100.0, "100 mm 立方體"),
    "cube150": (1.0, 150.0, "150 mm 立方體"), "cyl50": (2.0, 58.122, "Φ50×100 mm 圓柱"),
    "cyl100": (2.0, 116.245, "Φ100×200 mm 圓柱"), "cyl150": (2.0, 174.367, "Φ150×300 mm 圓柱"),
    "cube40": (1.0, 40.0, "40 mm 立方體（砂漿）")}

GROUP_CV_RMSE = 20.9   # 依文獻分組 5 折：新來源未校正時之 RMSE（MPa）
RANDOM_CV_RMSE = 7.1   # 隨機 5 折：資料庫內插 RMSE（MPa）
CALIB_RMSE = {1: 18.1, 2: 16.4, 3: 14.8, 4: 14.3, 5: 13.7}  # 以 n 組自家試拌偏移校正後之 RMSE（2、4 為內插）


def _model():
    global _M
    if _M is None:
        with open(os.path.join(HERE, "gpr_model.json"), encoding="utf-8") as f:
            _M = json.load(f)
        if np is not None:
            _M["_X"] = np.array(_M["X"]); _M["_a"] = np.array(_M["alpha"])
    return _M


def features(amode, na2o, ms, w, age, fa=0.0, ca=0.0, sp=0.0, base_temp=20.0,
             heat_temp=0.0, heat_days=0.0, rh=90.0, specimen="cube50", aspect=None, eq_len=None):
    """heat_temp：附加養護溫度（°C，相對於基準溫度之增量）；heat_days：附加養護天數"""
    ar, el, _ = SPECIMENS.get(specimen, (1.0, 50.0, ""))
    ar = aspect if aspect is not None else ar
    el = eq_len if eq_len is not None else el
    e = heat_temp * heat_days
    le = math.copysign(math.log(abs(e) + 1), e) if e else 0.0
    return [amode, na2o, ms, sp, w, fa, ca, base_temp, heat_temp, le, rh, ar, el, math.log(age + 1)]


def _scaled(x):
    m = _model()
    return [(v - mu) / sd for v, mu, sd in zip(x, m["x_mean"], m["x_std"])]


def _predict_many(rows):
    """rows：原始特徵列 → (預測值, 最近距離, 局部 RMSE)"""
    m = _model()
    c, l2, a = m["const"], m["length_scale"] ** 2, m["rq_alpha"]
    xs = [_scaled(r) for r in rows]
    out = []
    if np is not None:
        Q = np.array(xs)
        d2 = ((Q[:, None, :] - m["_X"][None, :, :]) ** 2).sum(-1) if len(Q) <= 200 else None
        if d2 is None:  # 分批避免記憶體過大
            res = []
            for i in range(0, len(Q), 200):
                res += _predict_many(rows[i:i + 200])
            return res
        K = c * (1 + d2 / (2 * a * l2)) ** (-a)
        mu = K @ m["_a"] * m["y_std"] + m["y_mean"]
        res_oof = np.array(m["oof_residual"])
        idx = np.argsort(d2, axis=1)[:, :30]
        for i in range(len(Q)):
            out.append((float(mu[i]), float(math.sqrt(d2[i, idx[i, 0]])),
                        float(np.sqrt((res_oof[idx[i]] ** 2).mean()))))
        return out
    X, al, res_oof = m["X"], m["alpha"], m["oof_residual"]
    for q in xs:
        s, dl = 0.0, []
        for xi, ai, ri in zip(X, al, res_oof):
            d = sum((u - v) ** 2 for u, v in zip(q, xi))
            s += ai * c * (1 + d / (2 * a * l2)) ** (-a)
            dl.append((d, ri))
        dl.sort()
        out.append((s * m["y_std"] + m["y_mean"], math.sqrt(dl[0][0]),
                    math.sqrt(sum(r * r for _, r in dl[:30]) / 30)))
    return out


def _domain(x, nn):
    m = _model(); warn = []
    for name, v, lo, hi in zip(m["features"], x, m["x_min"], m["x_max"]):
        if v < lo - 1e-9 or v > hi + 1e-9:
            warn.append(f"{name}={v:.3g} 超出資料範圍 {lo:.3g}–{hi:.3g}")
    t = mix_type(x[5], x[6]); tr = m.get("type_ranges_p2_5_p97_5", {}).get(t)
    if tr:
        chk = {"na2o": x[1], "ms": x[2], "w": x[4], "amode": x[0], "age": math.exp(x[13]) - 1, "eq_len": x[12]}
        lab = {"na2o": "Na2O/GGBS", "ms": "Ms", "w": "水/GGBS", "amode": "AMODE", "age": "齡期(天)", "eq_len": "等效長度"}
        for k, v in chk.items():
            lo, hi = tr[k]
            if v < lo - 1e-9 or v > hi + 1e-9:
                warn.append(f"{TYPE_ZH[t]}資料之{lab[k]}多在 {lo:g}–{hi:g}，輸入 {v:.3g} 位於邊緣，可信度較低")
    if t == "concrete":
        warn.append("混凝土資料中水/GGBS 效應學習不足（預測對水膠比不敏感）：水膠比請依工作性與經驗決定，模型僅用於比較 Na2O、Ms")
    lvl = "資料密集區" if nn <= m["nn_p50"] else ("資料稀疏區" if nn <= m["nn_p95"] else "資料域外")
    if lvl != "資料密集區":
        warn.append(f"{lvl}：最近資料點距離 {nn:.2f}（資料中位數 {m['nn_p50']:.2f}、95 百分位 {m['nn_p95']:.2f}）")
    return lvl, warn


TYPE_ZH = {"paste": "漿體", "mortar": "砂漿", "concrete": "混凝土"}


def mix_type(fa, ca):
    return "concrete" if ca > 0 else ("mortar" if fa > 0 else "paste")


def _calib_adjust(pred, calib):
    if not calib:
        return pred, None
    if calib["method"] == "ratio":
        return pred * calib["factor"], calib
    return pred + calib["offset"], calib


def predict(calib=None, **kw):
    x = features(**kw)
    p, nn, loc = _predict_many([x])[0]
    lvl, warn = _domain(x, nn)
    p_adj, cal = _calib_adjust(p, calib)
    if cal:
        sig = cal["rmse_after"]; basis = f"已用 {cal['n']} 組自家試拌校正（{cal['method']}）"
    else:
        sig = max(loc, GROUP_CV_RMSE) if lvl != "資料密集區" else GROUP_CV_RMSE
        basis = "未校正：以依文獻分組驗證 RMSE 計，代表新爐石／新實驗室之誤差"
    return {"fc_pred_MPa": round(max(p_adj, 0.0), 1),
            "range_95pct_MPa": [round(max(p_adj - 1.96 * sig, 0), 1), round(p_adj + 1.96 * sig, 1)],
            "sigma_MPa": round(sig, 1), "uncertainty_basis": basis,
            "database_interp_rmse_MPa": round(loc, 1), "domain": lvl, "warnings": warn,
            "specimen": SPECIMENS.get(kw.get("specimen", "cube50"), ("", "", "自訂"))[2],
            "note": "GPR 替代模型預測值，非設計強度；須以試拌驗證"}


def curve(ages=(1, 3, 7, 14, 28, 56, 90, 180), calib=None, **kw):
    rows = [features(age=a, **kw) for a in ages]
    res = _predict_many(rows)
    return {"age_d": list(ages),
            "fc_pred_MPa": [round(max(_calib_adjust(p, calib)[0], 0), 1) for p, _, _ in res],
            "domain": [_domain(r, nn)[0] for r, (_, nn, _) in zip(rows, res)]}


def design(amode, target, age, w_min=None, w_max=None, activator="silicate", calib=None,
           ggbs_kg=None, top=5, margin=0.0, **kw):
    """逆向搜尋：達到目標強度且 Na2O 最低（碳排與成本最低）之可行配比"""
    sys.path.insert(0, HERE)
    import aas_mix
    t = mix_type(kw.get("fa", 0.0), kw.get("ca", 0.0))
    if w_min is None or w_max is None:
        w_min, w_max = (0.40, 0.45) if t == "concrete" else (0.30, 0.50)
    coarse = np is None  # 純 Python 時用粗網格，控制在約 30 秒內
    na_grid = [float(x) for x in range(2, 13)] if coarse else [x / 2 for x in range(4, 25)]  # 2–12 %
    ms_grid = [0.0] if activator == "naoh" else ([x / 2 for x in range(0, 6)] if coarse
                                                 else [x / 4 for x in range(0, 11)])  # 0–2.5
    w_grid = [round(w_min + 0.05 * i, 2) for i in range(int(round((w_max - w_min) / 0.05)) + 1)]
    cand = []
    for n in na_grid:
        for s in ms_grid:
            for w in w_grid:
                if aas_mix.batch(n, s, w)["feasible"]:
                    cand.append((n, s, w))
    rows = [features(amode=amode, na2o=n, ms=s, w=w, age=age, **kw) for n, s, w in cand]
    res = _predict_many(rows)
    ok, best = [], []
    for (n, s, w), r, (p, nn, loc) in zip(cand, rows, res):
        lvl, _ = _domain(r, nn)
        p = _calib_adjust(p, calib)[0]
        if lvl != "資料域外":
            best.append({"Na2O_pct": n, "Ms": s, "w_GGBS": w, "fc_pred_MPa": round(p, 1), "domain": lvl})
        if p >= target + margin and lvl != "資料域外":
            fp = aas_mix.footprint(n, s, w, kw.get("fa", 0.0), kw.get("ca", 0.0), kw.get("sp", 0.0),
                                   ggbs_kg or 100.0)
            ok.append({"Na2O_pct": n, "Ms": s, "w_GGBS": w, "fc_pred_MPa": round(p, 1), "domain": lvl,
                       "CO2_kg": fp["total_CO2_kg"], "cost_USD": fp["total_cost"]})
    ok.sort(key=lambda d: (d["CO2_kg"], -d["fc_pred_MPa"]))
    return {"mix_type": TYPE_ZH[t], "w_range_searched": [w_min, w_max],
            "target_MPa": target, "margin_MPa": margin, "age_d": age, "AMODE": amode, "searched": len(cand), "meets_target": len(ok),
            "best_low_CO2": ok[:top],
            "max_achievable": (sorted(best, key=lambda d: -d["fc_pred_MPa"])[:3] if not ok else None),
            "advice": (None if ok else "搜尋範圍內無配比達目標＋餘裕：考慮降低水/GGBS、改用反應性較高之爐石或熱養護，"
                       "不建議 Na2O 超過約 9%"),
            "basis": f"CO2／成本以 GGBS {ggbs_kg or 100} kg 計",
            "caution": ("預測值未校正時誤差約 ±40 MPa（95%），候選配比僅作試拌起點"
                        if not calib else "已校正，仍須試拌驗證")}


def calibrate(amode, trials, method="offset"):
    """trials：[{na2o, ms, w, age, measured, (fa, ca, specimen…)}]；回傳校正參數"""
    preds, meas = [], []
    for t in trials:
        t = dict(t); y = t.pop("measured")
        preds.append(_predict_many([features(amode=t.pop("amode", amode), **t)])[0][0]); meas.append(y)
    n = len(meas)
    if n == 0:
        raise ValueError("至少需 1 組試拌結果")
    if method == "ratio" and n < 3:
        method = "offset"  # 驗證顯示 1–2 組時比例法不穩定
    offset = sum(m - p for m, p in zip(meas, preds)) / n
    factor = sum(meas) / max(sum(preds), 1e-6)
    before = math.sqrt(sum((m - p) ** 2 for m, p in zip(meas, preds)) / n)
    # 校正後誤差：取自依文獻分組驗證之校正實驗（未見過之文獻，隨機抽 n 組校正）
    sig = CALIB_RMSE.get(min(n, 5), CALIB_RMSE[5])
    return {"method": method, "n": n, "offset": round(offset, 2), "factor": round(factor, 4),
            "rmse_before": round(before, 1), "rmse_after": sig,
            "predicted": [round(p, 1) for p in preds], "measured": meas,
            "note": "至少 3 組、涵蓋不同齡期或 Na2O 較可靠；校正值只適用同一爐石、同一實驗室條件"}


# ---------- CLI ----------
def _common(p):
    p.add_argument("--amode", type=float, required=True)
    p.add_argument("--fa", type=float, default=0.0); p.add_argument("--ca", type=float, default=0.0)
    p.add_argument("--sp", type=float, default=0.0); p.add_argument("--base-temp", type=float, default=20.0)
    p.add_argument("--heat-temp", type=float, default=0.0); p.add_argument("--heat-days", type=float, default=0.0)
    p.add_argument("--rh", type=float, default=90.0)
    p.add_argument("--specimen", default="cube50", choices=list(SPECIMENS))
    p.add_argument("--calib", default=None, help="calibrate 輸出之 JSON 檔")


def _parser():
    P = argparse.ArgumentParser(); sub = P.add_subparsers(dest="cmd", required=True)
    for name in ("predict", "curve"):
        s = sub.add_parser(name); _common(s)
        s.add_argument("--na2o", type=float, required=True); s.add_argument("--ms", type=float, required=True)
        s.add_argument("--w", type=float, required=True)
        if name == "predict":
            s.add_argument("--age", type=float, required=True)
    s = sub.add_parser("design"); _common(s)
    s.add_argument("--target", type=float, required=True); s.add_argument("--age", type=float, required=True)
    s.add_argument("--w-min", type=float, default=None); s.add_argument("--w-max", type=float, default=None)
    s.add_argument("--activator", choices=["silicate", "naoh"], default="silicate")
    s.add_argument("--ggbs-kg", type=float, default=None); s.add_argument("--top", type=int, default=5)
    s.add_argument("--margin", type=float, default=0.0, help="預測值須超過目標之餘裕（MPa）")
    s = sub.add_parser("calibrate")
    s.add_argument("--amode", type=float, required=True); s.add_argument("--trials", required=True)
    s.add_argument("--method", choices=["offset", "ratio"], default="offset")
    s.add_argument("--out", default=None)
    return P


def run(argstr):
    a = _parser().parse_args(shlex.split(argstr) if isinstance(argstr, str) else argstr)
    if a.cmd == "calibrate":
        tr = a.trials
        trials = json.load(open(tr, encoding="utf-8")) if os.path.exists(tr) else json.loads(tr)
        r = calibrate(a.amode, trials, a.method)
        if a.out:
            json.dump(r, open(a.out, "w", encoding="utf-8"), ensure_ascii=False)
        return json.dumps(r, ensure_ascii=False, indent=2)
    calib = json.load(open(a.calib, encoding="utf-8")) if a.calib else None
    kw = dict(fa=a.fa, ca=a.ca, sp=a.sp, base_temp=a.base_temp, heat_temp=a.heat_temp,
              heat_days=a.heat_days, rh=a.rh, specimen=a.specimen)
    if a.cmd == "predict":
        r = predict(calib, amode=a.amode, na2o=a.na2o, ms=a.ms, w=a.w, age=a.age, **kw)
    elif a.cmd == "curve":
        r = curve(calib=calib, amode=a.amode, na2o=a.na2o, ms=a.ms, w=a.w, **kw)
    else:
        r = design(a.amode, a.target, a.age, a.w_min, a.w_max, a.activator, calib, a.ggbs_kg, a.top, a.margin, **kw)
    return json.dumps(r, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    try:
        print(run(sys.argv[1:]))
    except (ValueError, KeyError) as e:
        print(f"輸入錯誤：{e}", file=sys.stderr); sys.exit(1)
