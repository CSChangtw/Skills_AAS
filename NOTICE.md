# NOTICE — 來源與授權

## 論文
He, Q., Li, Z., & Gong, K. (2027). Reactivity-informed machine learning for performance prediction and design space exploration of alkali-activated slag. *Cement and Concrete Research*, 213, 108457. https://doi.org/10.1016/j.cemconres.2026.108457

`src/references/` 為依論文內容重新整理之摘要（非原文轉載）；公式、係數與建議範圍之出處見各檔。

## 資料庫與強度模型
- 資料：He, Q., Li, Z., & Gong, K. *Alkali-Activated Slag Database*（Curated_AAS_Dataset_v261207.xlsx），Zenodo record 24946807。
- 授權：Creative Commons Attribution-NonCommercial 4.0 International（CC BY-NC 4.0），https://creativecommons.org/licenses/by-nc/4.0/
- `src/scripts/gpr_model.json` 以該資料重新訓練，內含標準化後之訓練特徵與模型係數，屬衍生成果，**適用相同之非商業限制並須標示上述出處**。
- 商業用途（含營利估價平台、對外收費服務）須先取得資料作者同意。
- 本 repo 不散布原始 xlsx；重新訓練請自 Zenodo 下載。

## 免責
本 Skill 之預測值與建議範圍屬研究趨勢與替代模型結果，非規範規定，亦非設計強度。實際配比須經試拌驗證抗壓強度、凝結時間、工作性與乾縮，並由專業工程師判斷。
