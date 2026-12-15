---
name: design-alkali-activated-slag-mix
description: 依 He、Li、Gong（2027）Cement and Concrete Research 213:108457 反應性導向機器學習研究，進行鹼激發爐石（AAS，NaOH／水玻璃激發、無水泥）配比設計：由爐石粉氧化物組成計算修正 AMODE 並分級反應性，依反應性與目標齡期建議 Na2O/GGBS 鹼當量與模數 Ms，以質量平衡計算 NaOH、水玻璃、五水偏矽酸鈉、額外 SiO2 與加水量並判斷可行性，估算 CO2 與材料成本；以作者公開資料庫重新訓練之 GPR 模型預測抗壓強度與強度發展、逆向搜尋達目標強度之最低碳配比，並可用自家試拌結果校正。使用時機：設計或檢討鹼激發爐石配比、計算激發劑用量、由 XRF 成分判斷爐石粉活性、比較 AAS 與水泥混凝土碳排與成本、預估鹼激發爐石強度時；使用者提到強度預測、幾天強度、要達到多少 MPa、爐石粉最佳配比、鹼激發、鹼活化、無水泥混凝土、GGBS、GGBFS、水玻璃模數、Na2O 摻量、氫氧化鈉激發、低碳膠結材、AMODE，即使未提論文也應使用。
---

# 鹼激發爐石（AAS）最佳配比設計
來源：He、Li、Gong，Cem. Concr. Res. 213 (2027) 108457，doi:10.1016/j.cemconres.2026.108457｜版本：v1.1（加入強度預測）｜整理日期：2026-12-15

## 工作流程（逐項確認）
[ ] 1. 判斷範圍：無水泥、NaOH／水玻璃激發爐石粉才處理；水泥＋爐石粉部分取代 → 說明不在範圍
[ ] 2. 確認輸入：爐石 XRF、目標齡期、水/GGBS、爐石用量（kg/m³）、水玻璃規格
[ ] 3. 執行程式：amode → recommend → batch → footprint；問強度時：（calibrate）→ predict／curve／design
[ ] 4. 依輸出格式回答，標示「論文結果」或「本 Skill 推論」
[ ] 5. 提醒試拌驗證

## 核心規則（速查）
| AMODE（kcal/mol） | 反應性 | Na2O/GGBS | Ms |
|------|------|------|------|
| < 293 | 高 | 5–8% | 1.5–2.0 |
| 293–302 | 過渡（論文未分級） | 7–8%（推論） | 約 1.5 |
| ≈ 302–311 | 中／低 | 7–9% | 約 1.5 |
| 超出 287–311 | — | 不外推 | 不外推 |

| 情境 | 規則 |
|------|------|
| 純 NaOH 激發 | Na2O 約 5–7%，不受反應性影響 |
| 早強 3 天（AMODE 290） | Na2O ≈ 8%、Ms 1–1.5 |
| 28 天（AMODE 290） | Na2O ≈ 6%、Ms 1.5–2.0 |
| 長期 180 天（AMODE 290） | Na2O 4–5%、Ms 1.5–2.0 |
| Na2O > 9% | 增益有限，碳排與成本上升；低反應性爐石改換料 |
| 強度因子 | 齡期 ＞ Ms、Na2O ＞ 水/GGBS、試體尺寸（負）＞ AMODE（越低越強）＞ 細度 |
| 可行性 | 水玻璃溶液帶水 63%＋NaOH 溶液帶水 50% ≤ 總水；超過改五水物；仍超過或有負值 → 不可行 |
| 碳排結構 | 爐石 49–59%、激發劑 39–42%；對 OPC 平均減碳約 60–72%（非等強度） |
| 強度預測精度 | 資料庫內插 RMSE 約 7 MPa；新爐石未校正約 21 MPa（95% ±41）；3 組試拌校正約 15 MPa；5 組約 14 MPa |
| 逆向設計 | 加 --margin（約 1 σ），比較前幾名，不只看第一名 |
| 混凝土水膠比 | 模型對水膠比不敏感（資料集中 0.40–0.46）；水膠比依工作性決定，模型只比較 Na2O、Ms |
| 試體代碼 | 國內圓柱 cyl100／cyl150；漿體 cube50；砂漿 cube40 |

## 程式呼叫（優先）
```python
import glob, sys, os
p = glob.glob('**/scripts/aas_mix.py', recursive=True)[0]
sys.path.insert(0, os.path.dirname(p)); import aas_mix
print(aas_mix.run("amode --CaO 40 --SiO2 35 --Al2O3 12 --MgO 8"))
print(aas_mix.run("recommend --amode 297 --age 28"))
print(aas_mix.run("batch --na2o 6 --ms 1.5 --w 0.40 --ggbs-kg 450"))
print(aas_mix.run("footprint --na2o 6 --ms 1.5 --w 0.40 --ggbs-kg 450 --opc-cement-kg 450"))
import aas_predict
print(aas_predict.run("predict --amode 298.5 --na2o 7 --ms 1.5 --w 0.40 --age 28 --fa 1.8 --ca 2.4 --specimen cyl100"))
print(aas_predict.run("curve --amode 298.5 --na2o 7 --ms 1.5 --w 0.40 --specimen cyl100"))
print(aas_predict.run('calibrate --amode 298.5 --out calib.json --trials \'[{"na2o":6,"ms":1,"w":0.45,"age":28,"measured":52,"specimen":"cyl100"}]\''))
print(aas_predict.run("design --amode 298.5 --target 35 --age 28 --margin 15 --calib calib.json --specimen cyl100 --fa 1.8 --ca 2.4 --ggbs-kg 420"))
```
蒸養：--heat-temp（高於基準溫度之增量 °C）、--heat-days。
**程式無法執行時**：依 references/patterns.md 第 1～3 節手算，並註明「手算，數值以程式結果為準」。驗算基準：Na2O 6%、Ms 1.5、w 0.40 → 每 100 g 爐石：水玻璃溶液 30.673 g、NaOH 溶液 8.673 g、加水 16.340 g。強度預測無法手算：程式不能執行時，只能依 cheatsheet 給定性趨勢，並明示「未執行模型，無預測值」。

## 參考檔索引（需要時才開啟）
| 檔案 | 內容 | 何時讀取 |
|------|------|------|
| references/cheatsheet.md | 速查表 | 快速給起始配比 |
| references/patterns.md | 計算步驟、係數 | 手算或說明計算 |
| references/glossary.md | 術語表 | 術語、縮寫 |
| references/ch01_dataset_features.md | 資料庫與特徵 | 資料來源、特徵定義 |
| references/ch02_amode_reactivity.md | AMODE | 反應性依據 |
| references/ch03_models_shap.md | 模型與 SHAP | 模型精度、影響因子 |
| references/ch04_design_space_tradeoffs.md | 設計空間 | 激發劑範圍、碳排成本 |
| references/ch05_limitations.md | 限制 | 適用性、報告限制說明 |
| references/ch06_strength_model.md | 強度模型說明 | 預測精度、校正、授權 |
| scripts/aas_mix.py | 配比、碳排程式 | 配比與碳排計算 |
| scripts/aas_predict.py | 強度預測程式（讀取 scripts/gpr_model.json） | 任何強度問題 |

## 輸出格式
- 【結論】Na2O __%、Ms __、水/GGBS __（反應性 __，AMODE __）
- 【投料】每 __ kg 爐石：水玻璃 __、NaOH(50%) __、額外 SiO2 __、加水 __（可行／不可行）
- 【預測強度】__ 天 __ MPa（95% 範圍；未校正／__ 組校正；適用域）
- 【碳排與成本】__ kg CO2-eq、__（幣別、是否在地單價）
- 【依據】論文章節；標示論文結果或推論
- 【待確認】缺漏參數
- 【提醒】須試拌驗證強度、凝結、工作性、乾縮

## 缺漏資訊處理
- 缺 XRF → 先詢問；只要概略值時給 Na2O 5–9%、Ms 約 1.5 並標明未考慮反應性，因為反應性會改變建議鹼量
- 缺水膠比或目標齡期 → 先詢問，不自行假設，因為兩者決定可行性與 Ms
- 缺水玻璃規格 → 以 37% 固含量、質量比 3.3 計算並明示，因為規格不同投料量會變
- 預測強度缺試體種類 → 詢問；混凝土預設 cyl100 並明示，因為試體尺寸影響大
- 無自家試拌 → 可預測，但寫明「未校正，95% 約 ±41 MPa」並建議做 3 組試拌校正
- 原文無對應內容 → 說明「本 Skill 未涵蓋」

## 常見錯誤（禁止事項）
- 不得只給預測強度而不附 95% 範圍、校正狀態與適用域，因為跨來源誤差約 21 MPa
- 不得把預測值當作設計強度，因為它只是文獻資料替代模型
- 不得不執行 aas_predict.py 而自行估強度，因為沒有誤差依據
- 不得未提醒授權即用於商業服務，因為訓練資料為 CC BY-NC 4.0
- 不得套用到水泥＋爐石粉混凝土，因為反應機制與資料庫不同
- 不得把論文趨勢寫成規範規定，因為它是文獻模型結果、不具跨研究轉移性
- 不得把 293–302 區間推論值說成論文結論，因為論文未分級
- 不得直接用 USD 文獻單價做國內估價，因為須以在地報價為準
- 不得把減碳百分比說成等強度比較，因為論文 OPC 基準非等強度
- 不得略過質量平衡檢查，因為高鹼、高模數、低水膠比常無法配製

## 範圍與限制
本 Skill 僅涵蓋上述論文內容。實際配比須經試拌驗證並由專業工程師判斷；國內材料規範與驗收條文不在範圍。
