# 術語表（依英文字母／筆畫排序）

**AAM（Alkali-Activated Material）鹼激發材料** — 以鹼性溶液激發鋁矽酸鹽前驅物而成之膠結材料，不使用卜特蘭水泥（第 1 章）。
**AAS（Alkali-Activated Slag）鹼激發爐石** — 以爐石粉為唯一前驅物之 AAM；本 Skill 範圍（第 1 章）。
**ALE（Accumulated Local Effects）累積局部效應** — 描述單一特徵對預測之平均局部影響，較不受共線性干擾（第 3 章）。
**AMODE（Average Metal–Oxygen Dissociation Energy）平均金屬–氧鍵解離能** — 爐石網絡強度指標，kcal/mol；越低越活潑（第 2 章）。
**Basicity coefficient 鹼度係數（Kb）** — 傳統反應性指標，(CaO+MgO)/(SiO2+Al2O3)；論文指出解釋力不如 AMODE（第 2 章）。
**Blaine fineness 布萊恩細度** — 比表面積，cm²/g；資料庫常見 4,000–6,000（第 1 章）。
**D_M（Mahalanobis distance）馬氏距離** — 衡量設計點與資料分布距離；門檻約 5.243（第 4 章）。
**Equivalent length 等效長度** — 試體體積立方根，mm；強度之強烈負向因子（第 1、3 章）。
**GGBS／GGBFS（Ground Granulated Blast-Furnace Slag）水淬高爐爐石粉** — 簡稱爐石粉（第 1 章）。
**GPR（Gaussian Process Regression）高斯過程迴歸** — 論文主要替代模型（第 3 章）。
**Ms（Silicate modulus）模數** — 激發劑 SiO2/Na2O 莫耳比；強度峰值約 1.5（第 1、4 章）。
**Na2O/GGBS 鹼當量** — 激發劑所供 Na2O 占爐石粉質量百分比；建議 5–9%（第 1、4 章）。
**Na2SiO3·5H2O 五水偏矽酸鈉** — 固體矽酸鈉；溶液帶水過多時之替代來源（patterns）。
**NBO/T** — 每四面體非橋氧數，傳統玻璃聚合度指標；解釋力不如 AMODE（第 2 章）。
**Pareto front 柏拉圖前緣** — 強度、CO2、成本多目標下之非劣解集合（第 4 章）。
**R²／RMSE** — 決定係數／均方根誤差；本研究最佳 RMSE 約 7.7 MPa（第 3 章）。
**SHAP（SHapley Additive exPlanations）** — 特徵貢獻解釋方法（第 3 章）。
**Water glass 水玻璃** — 矽酸鈉溶液；論文假設 37% 固含量、SiO2/Na2O 質量比 3.3（patterns）。
**w/GGBS 水膠比（水/爐石粉）** — 含溶液帶入水之總水量比；負向因子（第 1、3 章）。
**OOF（Out-of-fold）交叉驗證外預測** — 每筆資料由未含它的模型預測，用以估計真實誤差（第 6 章）。
**依文獻分組驗證** — 整篇文獻資料留作測試，代表對新爐石、新實驗室之預測力；RMSE 約 21 MPa（第 6 章）。
**自家試拌校正** — 以自己的試拌結果求預測偏差並修正後續預測；3 組可將 RMSE 降至約 15 MPa（第 6 章）。
**適用域** — 模型可信的輸入範圍；以與資料最近距離分為密集、稀疏、域外（第 6 章）。
**修正 AMODE** — 以固定配位數簡化之 AMODE（論文式 3）（第 2 章）。
**設計空間探索** — 以替代模型掃描配比網格，找出可行且較佳之區域（第 4 章）。
**質量平衡篩選** — 檢查激發劑帶入之水是否超過總水量、各材料用量是否為負（patterns）。
