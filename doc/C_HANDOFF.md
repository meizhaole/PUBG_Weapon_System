# C 模块接入说明

训练和预测遵循 [协作接口](02-INTERFACE.md)。B 批量提取与 C 单条预测共同调用 `extract_features()`。

## 当前可运行部分

在项目根目录运行 `python -m algorithms.train`。脚本使用 data 中老师的训练/测试 CSV，训练 KNN 和随机森林，三折训练内选参，按训练 CV Macro F1 锁定模型后才评估测试集。StandardScaler 在 KNN Pipeline 内，输入只用声学白名单。随机种子 2026；KNN 16 组参数、随机森林 8 组参数，两个特征组使用相同规则。样本来源组尚未确认，默认样本级分层验证；报告中必须注明不能排除同源片段泄漏。

产物在 outputs/course_baseline：metrics.csv 四项指标，*_cv.csv 网格验证，*_per_class.csv 逐类表现，*_confusion.csv 原始混淆计数，figures/*.png 归一化混淆图，cv_folds.csv 验证折，data_audit.json 数量和划分说明，models/ 模型及元数据。基线模型不会自动覆盖项目 models，预测接口也拒绝将课程 CSV 基线用于 MP3。

## 正式训练与部署

武器与距离是两个独立的分类模型。按照[部署正式模型](../README.md#部署正式模型)，将 `outputs/formal/models/` 中的武器模型复制到 `models/`，把 `outputs/distance/models/` 中的距离模型复制到 `models/distance/`。

把课程录音放在 `data/gun_sound_v2/gun_sound_train/` 和 `data/gun_sound_v2/gun_sound_test/`。目录在别处时，给批量命令指定 `--audio-root`。从项目根目录执行：

```powershell
python -m algorithms.batch_extract --feature-set basic_mfcc
python -m algorithms.train --train outputs/features/train_basic_mfcc.csv --test outputs/features/test_basic_mfcc.csv --source audio_reextracted --extractor-config outputs/features/feature_config.json --output outputs/formal
python -m algorithms.train --target distance_label
```

批量提取生成两份 CSV、各自的失败记录及 `feature_config.json` 清单。正式训练核对两份表的摘要、提取器版本和 38 类原始标签。任一批完全失败时没有可供本轮训练使用的清单。文件名、距离、方向和编号用于追溯。

省略训练命令的 `--feature-set` 会比较表中完整的特征组，也可指定 `basic` 或 `basic_mfcc`。若两张表已有可靠的录音来源组，追加 `--group-column source_group`，脚本会拒绝跨集合重复组并按组交叉验证。Python 调用 `train(feature_set="basic")` 会跑课程 CSV 基线。

重新训练后，成对部署新产物，并用同一个 MP3 核对批量特征、单条特征和流水线结果。

## 正式预测

`predict_mp3(path) -> PredictionResult` 保留原武器预测结果。距离模型可用时再返回 `distance_label` 和 `distance_text`；只根据声学特征估计，不读取文件名。无枪声不输出距离，缺少可选距离模型不影响武器预测。独立测试指标、分枪型差异和限制见[距离模型交接报告](../outputs/distance/交接结果.md)。

`nogun` 由页面按现有规则展示。提取器版本仅跟踪音频解码和特征计算，绘图变动不影响已部署模型的校验。

## 环境与检查

共享环境使用 `environment.yml` 指定的 Python 3.12.7。`requirements.txt` 固定正式模型的核心训练、提取和预测依赖。部署交付的模型对后，使用指定 MP3 验证批量和单条特征及预测结果。课程基线的依赖版本记录在该模型的元数据中。

```powershell
python -m unittest discover -s tests -p '*checks.py' -v
python -m scripts.verify_handoff
```

接口测试包括 `tests/distance_checks.py`，涵盖六档预测、伪造距离文件名以及旧模型和无枪声兼容性。模型指标和数据限制见[距离模型交接报告](../outputs/distance/交接结果.md)。

## 课程基线产物范围

`outputs/course_baseline/models/` 保存课程 CSV 基线，正式预测会拒绝 `source=course_csv` 的产物。基线版本信息记录在同目录的模型元数据中，图表位于 `outputs/course_baseline/figures/`。
