# Skills_AAS — 鹼激發爐石（AAS）最佳配比設計 Skill

Claude／Gemini 雙平台 Skill：`design-alkali-activated-slag-mix`（v1.1）

依據 He, Q., Li, Z., & Gong, K. (2027). *Reactivity-informed machine learning for performance prediction and design space exploration of alkali-activated slag.* Cement and Concrete Research, 213, 108457. https://doi.org/10.1016/j.cemconres.2026.108457（預印本 arXiv:2606.06765）

## 功能

| 功能 | 程式 | 說明 |
|------|------|------|
| 爐石反應性 | `aas_mix.py amode` | 由 XRF 氧化物計算修正 AMODE（kcal/mol）並分級 |
| 激發劑建議 | `aas_mix.py recommend` | 依反應性與齡期給 Na2O/GGBS、Ms 範圍（論文結果） |
| 投料計算 | `aas_mix.py batch` | 論文 S1.8 質量平衡：NaOH、水玻璃、五水物、額外 SiO2、加水；判斷可行性 |
| 碳排與成本 | `aas_mix.py footprint` | 論文排放係數與單價；可以 `--prices` 換在地單價 |
| 強度預測 | `aas_predict.py predict／curve` | 重新訓練之 GPR；附 95% 範圍、適用域 |
| 逆向設計 | `aas_predict.py design` | 達目標強度且碳排最低之配比 |
| 試拌校正 | `aas_predict.py calibrate` | 以自家試拌結果修正預測偏差 |

程式只需 Python 標準函式庫（有 numpy 時自動加速），不連網。

## 目錄

```
src/                  Skill 原始檔（兩平台共用 scripts/ 與 references/）
  SKILL_claude.md     Claude 版主檔
  SKILL_gemini.md     Gemini 版主檔（速查卡）
  scripts/            aas_mix.py、aas_predict.py、gpr_model.json
  references/         ch01–ch06、glossary、patterns、cheatsheet
dist/                 封裝檔：.skill（Claude）、.zip（Gemini）
evals/evals.json      測試題（5 題、18 項斷言）與觸發測試題組
training/             模型訓練與驗證程式
tools/skill_check.py  封裝前檢核
build.sh              由 src/ 重新組裝並打包到 dist/
```

## 安裝

- **Claude**：上傳 `dist/design-alkali-activated-slag-mix.skill`。
- **Gemini**：gemini.google.com（電腦版）→ 設定 → Skills → 上傳 `dist/design-alkali-activated-slag-mix.zip`；上傳後到 Skills 清單畫面確認已出現，且 `scripts/` 檔案都有列出。

修改 `src/` 後執行 `bash build.sh` 重新產生 `dist/`。

## 強度模型精度（2026-12-15 驗證）

| 驗證方式 | R² | RMSE（MPa） | 代表意義 |
|------|------|------|------|
| 隨機 80:20（3 組種子） | 0.939–0.951 | 6.4–7.2 | 資料庫內插 |
| 依文獻分組 5 折 | 0.49 | 20.9 | 新爐石／新實驗室（未校正） |
| ＋3 組自家試拌校正 | — | 14.8 | |
| ＋5 組自家試拌校正 | — | 13.7 | |

**未校正之預測只適合比較配比相對優劣，不可作為設計強度。** 混凝土資料之水膠比集中於 0.40–0.46，模型對混凝土水膠比效應學習不足，程式會提出警告。

## 重新訓練

資料庫不隨本 repo 散布，請自 Zenodo 下載：`Curated_AAS_Dataset_v261207.xlsx`（https://zenodo.org/records/24946807）。

```bash
cd training
pip install scikit-learn pandas openpyxl numpy
python train.py Curated_AAS_Dataset_v261207.xlsx gpr_full.json         # 驗證＋全資料最終模型（約 10 分鐘）
python postprocess.py Curated_AAS_Dataset_v261207.xlsx gpr_full.json ../src/scripts/gpr_model.json
python calib_exp.py Curated_AAS_Dataset_v261207.xlsx x                  # 校正效果實驗（選用）
```

## 授權

見 [NOTICE.md](NOTICE.md)。**強度模型由 CC BY-NC 4.0 資料訓練，限非商業用途。**
