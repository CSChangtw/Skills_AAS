#!/usr/bin/env python3
"""aas_mix.py — 鹼激發爐石（AAS）配比計算（依 He, Li & Gong, Cem. Concr. Res. 213 (2027) 108457）

只用 Python 標準函式庫；不連網。四個功能：
  amode     由爐石氧化物組成（wt.%）計算修正 AMODE（kcal/mol）並分級反應性
  batch     由 Na2O/GGBS(%)、Ms、水/GGBS 計算 NaOH、水玻璃、額外 SiO2、額外水（論文 S1.8 質量平衡）
  footprint 計算 CO2 與材料成本（論文排放係數與單價；可用 JSON 覆寫單價）
  recommend 依 AMODE、齡期、激發劑種類列出論文建議範圍

命令列：
  python aas_mix.py amode --CaO 40 --SiO2 35 --Al2O3 12 --MgO 8 [--Fe2O3 0.5 --Na2O 0.4 --K2O 0.5 --TiO2 0.8 --MnO 0.5]
  python aas_mix.py batch --na2o 6 --ms 1.5 --w 0.40 [--fa 0 --ca 0 --sp 0 --ggbs-kg 400]
  python aas_mix.py footprint --na2o 6 --ms 1.5 --w 0.40 [--ggbs-kg 400 --fa 2 --ca 2.5 --prices prices.json --cure-dT 40 --cure-h 24]
  python aas_mix.py recommend --amode 295 [--age 28 --activator silicate]

函式式呼叫（Gemini 沙盒）：
  import aas_mix; print(aas_mix.run("batch --na2o 6 --ms 1.5 --w 0.4"))
"""
import argparse
import json
import shlex
import sys

# ---------- 1. 修正 AMODE（論文式 3）----------
# 係數＝配位數×鍵強（kcal/mol），論文以固定配位數計
AMODE_COEF = {"Ca": 209, "Mg": 174, "Al": 368, "Si": 424, "Fe": 331,
              "Na": 157, "K": 133, "Mn": 198, "Ti": 353}
# 氧化物 → (陽離子, 每莫耳氧化物之陽離子數, 氧化物分子量 g/mol)
OXIDES = {"CaO": ("Ca", 1, 56.077), "MgO": ("Mg", 1, 40.304),
          "Al2O3": ("Al", 2, 101.961), "SiO2": ("Si", 1, 60.084),
          "Fe2O3": ("Fe", 2, 159.687), "Na2O": ("Na", 2, 61.979),
          "K2O": ("K", 2, 94.196), "MnO": ("Mn", 1, 70.937),
          "TiO2": ("Ti", 1, 79.866)}
AMODE_DATA_RANGE = (280.0, 311.0)   # 資料庫觀察範圍（約）
AMODE_GRID = (287.0, 311.0)         # 設計空間探索網格範圍


def amode(oxides: dict) -> dict:
    """oxides：{'CaO':40,...} wt.%；未提供者視為 0（與論文處理一致）"""
    n = {}
    for ox, val in oxides.items():
        if ox not in OXIDES:
            raise ValueError(f"不支援的氧化物：{ox}（可用：{', '.join(OXIDES)}）")
        if val is None or val == 0:
            continue
        if val < 0:
            raise ValueError(f"{ox} 不得為負值")
        cat, k, mw = OXIDES[ox]
        n[cat] = n.get(cat, 0.0) + k * val / mw
    total = sum(n.values())
    if total <= 0:
        raise ValueError("未輸入任何氧化物")
    a = sum(AMODE_COEF[c] * v for c, v in n.items()) / total
    if a < 293:
        cls = "高反應性（論文：AMODE < 293）"
    elif a < 302:
        cls = "過渡區 293–302（論文未明確分級）"
    else:
        cls = "中／低反應性（論文：AMODE ≈ 302–311）"
    warn = []
    if not (AMODE_GRID[0] <= a <= AMODE_GRID[1]):
        warn.append(f"AMODE 超出論文設計網格 {AMODE_GRID[0]:.0f}–{AMODE_GRID[1]:.0f}，建議範圍不可外推")
    ox_sum = sum(v for v in oxides.values() if v)
    if ox_sum < 90 or ox_sum > 102:
        warn.append(f"氧化物合計 {ox_sum:.1f}%，請確認成分資料（SO3、燒失量等不計入 AMODE）")
    return {"AMODE_kcal_per_mol": round(a, 1), "reactivity": cls,
            "cation_mol_per_100g": {k: round(v, 4) for k, v in n.items()},
            "oxide_sum_pct": round(ox_sum, 2), "warnings": warn}


# ---------- 2. 激發劑質量平衡（論文 S1.8，以 100 g GGBS 為基準）----------
SOL_F_NA2O = 0.37 / 4.3          # 水玻璃溶液：37% 固含量，SiO2/Na2O 質量比 3.3
SOL_F_SIO2 = 0.37 * 3.3 / 4.3
SOL_F_WATER = 0.63
PEN_F_NA2O = 62 / 212            # Na2SiO3·5H2O
PEN_F_SIO2 = 60 / 212
PEN_F_WATER = 90 / 212
NAOH_CONC = 0.50                 # NaOH 溶液 50 wt.%
NAOH_TO_NA2O = 62 / (2 * 40)     # 0.775
MS_MOLAR_TO_MASS = 60 / 62


def batch(na2o, ms, w, fa=0.0, ca=0.0, sp=0.0, ggbs_kg=None) -> dict:
    """na2o：Na2O/GGBS (wt.%)；ms：SiO2/Na2O 莫耳比；w：水/GGBS（總水，含溶液中水）
    fa、ca：細、粗骨材/GGBS 質量比；sp：減水劑/GGBS (wt.%)；ggbs_kg：放大為實際 GGBS 用量"""
    if na2o <= 0:
        raise ValueError("Na2O/GGBS 須 > 0")
    if ms < 0 or w <= 0:
        raise ValueError("Ms 須 ≥ 0、水/GGBS 須 > 0")
    sio2_need = na2o * ms * MS_MOLAR_TO_MASS          # g / 100 g GGBS
    water_lim = 100 * w
    warn = []

    def _try(f_na, f_si, f_w):
        m_si = min(na2o / f_na, sio2_need / f_si) if ms > 0 else 0.0
        m_naoh = (na2o - f_na * m_si) / (NAOH_TO_NA2O * NAOH_CONC)
        m_xsio2 = sio2_need - f_si * m_si
        m_xw = water_lim - f_w * m_si - (1 - NAOH_CONC) * m_naoh
        return m_si, m_naoh, m_xsio2, m_xw

    source = "水玻璃溶液（37% 固含量，SiO2/Na2O 質量比 3.3）"
    m_si, m_naoh, m_xsio2, m_xw = _try(SOL_F_NA2O, SOL_F_SIO2, SOL_F_WATER)
    if SOL_F_WATER * m_si + (1 - NAOH_CONC) * m_naoh > water_lim + 1e-9:
        source = "五水偏矽酸鈉 Na2SiO3·5H2O（溶液帶入水量超過總水量）"
        m_si, m_naoh, m_xsio2, m_xw = _try(PEN_F_NA2O, PEN_F_SIO2, PEN_F_WATER)
    feasible = min(m_si, m_naoh, m_xsio2, m_xw) >= -1e-9
    if not feasible:
        warn.append("不可行：某材料用量為負（常見原因：水/GGBS 過低，結晶水或溶液水已超過總水量）")
    if ms == 0:
        source = "僅 NaOH（Ms = 0）"
    res = {"basis": "每 100 g GGBS",
           "inputs": {"Na2O_pct": na2o, "Ms": ms, "w_GGBS": w, "fa": fa, "ca": ca, "sp_pct": sp},
           "silicate_source": source, "feasible": feasible,
           "per_100g_GGBS": {"GGBS": 100.0, "silicate": round(m_si, 3),
                             "NaOH_50pct_solution": round(m_naoh, 3),
                             "extra_SiO2": round(m_xsio2, 3), "extra_water": round(m_xw, 3),
                             "fine_agg": round(100 * fa, 3), "coarse_agg": round(100 * ca, 3),
                             "superplasticizer": round(sp, 3)},
           "warnings": warn}
    if na2o > 9:
        warn.append("Na2O/GGBS > 9%：論文指出超過約 9% 強度增益有限，且 CO2 與成本上升")
    if not (1 <= na2o <= 20 and 0 <= ms <= 5 and 0.2 <= w <= 0.8):
        warn.append("輸入超出論文設計網格（Na2O 1–20%、Ms 0–5、水/GGBS 0.2–0.8）")
    if ggbs_kg:
        k = ggbs_kg / 100.0
        res["scaled_kg"] = {kk: round(v * k, 2) for kk, v in res["per_100g_GGBS"].items()}
        res["scaled_basis"] = f"GGBS {ggbs_kg} kg（其他材料等比例放大，單位 kg）"
    return res


# ---------- 3. CO2 與成本（論文係數；kg CO2-eq/kg；USD/kg）----------
FACTORS = {  # 名稱: (CO2, 單價)
    "GGBS": (0.147, 0.14), "NaOH_50pct_solution": (0.410, 0.204),
    "silicate_solution": (0.34571, 0.572), "silicate_pentahydrate": (1.24, 0.891),
    "extra_SiO2": (0.00397, 0.397), "extra_water": (0.00212, 0.0),
    "fine_agg": (0.00503, 0.00595), "coarse_agg": (0.00503, 0.00992),
    "superplasticizer": (1.53, 2.982), "cement": (0.922, 0.16)}
CURE_CO2_PER_KWH = 0.367
CURE_USD_PER_KWH = 0.1268
F_E = 2.81e-6  # kWh / (°C·h·kg)


def footprint(na2o, ms, w, fa=0.0, ca=0.0, sp=0.0, ggbs_kg=100.0,
              cure_dT=0.0, cure_h=0.0, prices=None, opc_cement_kg=None) -> dict:
    b = batch(na2o, ms, w, fa, ca, sp)
    if not b["feasible"]:
        return {"error": "配比不可行，無法計算", "batch": b}
    fac = {k: list(v) for k, v in FACTORS.items()}
    if prices:
        for k, v in prices.items():
            if k not in fac:
                raise ValueError(f"未知材料：{k}")
            fac[k] = [v.get("co2", fac[k][0]), v.get("price", fac[k][1])] if isinstance(v, dict) else [fac[k][0], v]
    k = ggbs_kg / 100.0
    m = dict(b["per_100g_GGBS"])
    sil_key = "silicate_pentahydrate" if "五水" in b["silicate_source"] else "silicate_solution"
    m[sil_key] = m.pop("silicate")
    co2, cost, rows = 0.0, 0.0, []
    for name, mass in m.items():
        if mass <= 0:
            continue
        mk = mass * k
        c, p = fac[name]
        co2 += mk * c
        cost += mk * p
        rows.append({"item": name, "kg": round(mk, 2), "CO2_kg": round(mk * c, 3), "cost": round(mk * p, 3)})
    total_mass = sum(r["kg"] for r in rows)
    if cure_dT and cure_h:
        e = F_E * cure_dT * cure_h * total_mass
        co2 += e * CURE_CO2_PER_KWH
        cost += e * CURE_USD_PER_KWH
        rows.append({"item": "curing_energy_kWh", "kg": round(e, 3),
                     "CO2_kg": round(e * CURE_CO2_PER_KWH, 3), "cost": round(e * CURE_USD_PER_KWH, 3)})
    act = sum(r["CO2_kg"] for r in rows if r["item"] in ("NaOH_50pct_solution", sil_key, "extra_SiO2"))
    res = {"GGBS_kg": ggbs_kg, "total_CO2_kg": round(co2, 2), "total_cost": round(cost, 2),
           "currency": "USD（論文單價，2020s 文獻值；實務請以 --prices 覆寫為在地單價）",
           "share_GGBS_CO2_pct": round(100 * ggbs_kg * fac["GGBS"][0] / co2, 1),
           "share_activator_CO2_pct": round(100 * act / co2, 1),
           "items": rows, "warnings": b["warnings"]}
    if opc_cement_kg:
        ref = opc_cement_kg * fac["cement"][0]
        res["OPC_cement_only_CO2_kg"] = round(ref, 2)
        res["note_OPC"] = ("對照值只計水泥本身（0.922 kg CO2/kg），未含骨材與水；"
                           "論文 OPC 基準非等強度配比，比較僅供篩選")
        res["CO2_reduction_vs_cement_pct"] = round(100 * (1 - co2 / ref), 1)
    return res


# ---------- 4. 論文建議範圍 ----------
def recommend(amode_val=None, age=None, activator="silicate") -> dict:
    out = {"source": "He, Li & Gong (2027) CCR 213:108457，GPR 模型設計空間探索結果；屬資料庫內趨勢，非規範規定"}
    if activator == "naoh":
        out["Na2O_pct"] = "約 5–7%（NaOH 激發，對反應性不敏感）"
        out["Ms"] = "0（僅 NaOH）"
    else:
        if amode_val is None:
            out["Na2O_pct"] = "5–9%（整體）"
        elif amode_val < 293:
            out["Na2O_pct"] = "5–8%（高反應性）"
        elif amode_val >= 302:
            out["Na2O_pct"] = "7–9%（中／低反應性）"
        else:
            out["Na2O_pct"] = "論文未明列；兩側建議重疊區約 7–8%（本 Skill 推論，須試拌確認）"
        out["Ms"] = ("峰值約 1.5；高反應性爐石至約 2.0 仍接近峰值強度"
                     if amode_val is not None and amode_val < 293 else "峰值約 1.5")
        out["upper_limit"] = "Na2O > 約 9% 增益有限"
    if age is not None:
        out["age_dependent_AMODE290"] = {
            3: "Na2O ≈ 8%，Ms ≈ 1–1.5", 28: "Na2O ≈ 6%，Ms 1.5–2.0", 180: "Na2O 4–5%，Ms 1.5–2.0"
        }.get(int(age), "論文僅列 3、28、180 天（AMODE 290）；其他齡期請內插並標註為推論")
        if amode_val is not None and abs(amode_val - 290) > 3:
            out["age_note"] = (f"齡期建議值取自 AMODE 290（高反應性）示範；本爐石 AMODE {amode_val:.1f} "
                               "反應性較低時，Na2O 宜依上方反應性分級上調，不可直接套用")
    if amode_val is not None and not (AMODE_GRID[0] <= amode_val <= AMODE_GRID[1]):
        out["warning"] = "AMODE 超出 287–311 設計網格，不可外推"
    return out


# ---------- CLI ----------
def _parser():
    p = argparse.ArgumentParser(description="AAS 配比計算")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("amode")
    for ox in OXIDES:
        a.add_argument(f"--{ox}", type=float, default=0.0)
    for name in ("batch", "footprint"):
        s = sub.add_parser(name)
        s.add_argument("--na2o", type=float, required=True)
        s.add_argument("--ms", type=float, required=True)
        s.add_argument("--w", type=float, required=True)
        s.add_argument("--fa", type=float, default=0.0)
        s.add_argument("--ca", type=float, default=0.0)
        s.add_argument("--sp", type=float, default=0.0)
        s.add_argument("--ggbs-kg", type=float, default=None if name == "batch" else 100.0)
        if name == "footprint":
            s.add_argument("--cure-dT", type=float, default=0.0)
            s.add_argument("--cure-h", type=float, default=0.0)
            s.add_argument("--prices", default=None, help="JSON 檔：{\"GGBS\": 0.1, \"NaOH_50pct_solution\": {\"price\":0.3}}")
            s.add_argument("--opc-cement-kg", type=float, default=None)
    r = sub.add_parser("recommend")
    r.add_argument("--amode", type=float, default=None)
    r.add_argument("--age", type=float, default=None)
    r.add_argument("--activator", choices=["silicate", "naoh"], default="silicate")
    return p


def run(argstr):
    """函式式入口：run('batch --na2o 6 --ms 1.5 --w 0.4') → JSON 字串"""
    args = _parser().parse_args(shlex.split(argstr) if isinstance(argstr, str) else argstr)
    if args.cmd == "amode":
        res = amode({ox: getattr(args, ox) for ox in OXIDES})
    elif args.cmd == "batch":
        res = batch(args.na2o, args.ms, args.w, args.fa, args.ca, args.sp, args.ggbs_kg)
    elif args.cmd == "footprint":
        prices = None
        if args.prices:
            with open(args.prices, encoding="utf-8") as f:
                prices = json.load(f)
        res = footprint(args.na2o, args.ms, args.w, args.fa, args.ca, args.sp, args.ggbs_kg,
                        args.cure_dT, args.cure_h, prices, args.opc_cement_kg)
    else:
        res = recommend(args.amode, args.age, args.activator)
    return json.dumps(res, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    try:
        print(run(sys.argv[1:]))
    except ValueError as e:
        print(f"輸入錯誤：{e}", file=sys.stderr)
        sys.exit(1)
