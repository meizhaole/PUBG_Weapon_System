# C 模块接入说明

训练和预测遵循 [协作接口](02-INTERFACE.md)。B 批量提取与 C 单条预测共同调用 `extract_features()`。

## 当前可运行部分

在项目根目录运行 `python -m algorithms.train`。脚本使用 data 中老师的训练/测试 CSV，训练 KNN 和随机森林，三折训练内选参，按训练 CV Macro F1 锁定模型后才评估测试集。StandardScaler 在 KNN Pipeline 内，输入只用声学白名单。随机种子 2026；KNN 16 组参数、随机森林 8 组参数，两个特征组使用相同规则。样本来源组尚未确认，默认样本级分层验证；报告中必须注明不能排除同源片段泄漏。

产物在 outputs/course_baseline：metrics.csv 四项指标，*_cv.csv 网格验证，*_per_class.csv 逐类表现，*_confusion.csv 原始混淆计数，figures/*.png 归一化混淆图，cv_folds.csv 验证折，data_audit.json 数量和划分说明，models/ 模型及元数据。基线模型不会自动覆盖项目 models，预测接口也拒绝将课程 CSV 基线用于 MP3。

## 正式训练与部署

交付的正式模型已训练完成。按照 [首次安装](../README.md#首次安装) 准备环境，再将 `outputs/formal/models/` 中的 `best_model.joblib` 和 `feature_columns.json` [成对复制](../README.md#部署正式模型)到项目根目录的 `models/`。仅部署时可直接使用这两个产物。

把课程录音放在 `data/gun_sound_v2/gun_sound_train/` 和 `data/gun_sound_v2/gun_sound_test/`。目录在别处时，给批量命令指定 `--audio-root`。从项目根目录执行：

```powershell
python -m algorithms.batch_extract --feature-set basic_mfcc
python -m algorithms.train --train outputs/features/train_basic_mfcc.csv --test outputs/features/test_basic_mfcc.csv --source audio_reextracted --extractor-config outputs/features/feature_config.json --output outputs/formal
```

批量提取生成两份 CSV、各自的失败记录及 `feature_config.json` 清单。正式训练核对两份表的摘要、提取器版本和 38 类原始标签。任一批完全失败时没有可供本轮训练使用的清单。文件名、距离、方向和编号用于追溯。

省略训练命令的 `--feature-set` 会比较表中完整的特征组，也可指定 `basic` 或 `basic_mfcc`。若两张表已有可靠的录音来源组，追加 `--group-column source_group`，脚本会拒绝跨集合重复组并按组交叉验证。Python 调用 `train(feature_set="basic")` 会跑课程 CSV 基线。

重新训练后，成对部署新产物，并用同一个 MP3 核对批量特征、单条特征和流水线结果。

## 正式预测

`predict_mp3(path) -> PredictionResult` 保留五个字段、原始标签和独立的 `mock_prediction()`。预测前检查模型摘要、提取器版本及有序特征列，置信度取预测类别的概率。部署配套模型后，预测成功时 HTTP 接口返回 `200`。缺少任一模型文件时返回 `501`，模型文件或提取版本不匹配时返回 `422`，应部署配套产物。

`nogun` 由页面按现有规则展示。提取器版本仅跟踪音频解码和特征计算，绘图变动不影响已部署模型的校验。

## 环境与检查

共享环境使用 `environment.yml` 指定的 Python 3.12.7。`requirements.txt` 固定正式模型的核心训练、提取和预测依赖。部署交付的模型对后，使用指定 MP3 验证批量和单条特征及预测结果。课程基线的依赖版本记录在该模型的元数据中。

```powershell
python -m unittest discover -s tests -p '*checks.py' -v
python -m scripts.verify_handoff
```

接口测试覆盖模拟、B 的图形与基础特征接口、标签映射，以及 C 的预测契约和失败分支。用真实 MP3 进行页面验收时，上传指定样本并核对原始标签。完整 MFCC 实验和样本结果见 [正式模型交接结果](正式模型交接结果.md)。

## 课程基线产物范围

`outputs/course_baseline/models/` 保存课程 CSV 基线，正式预测会拒绝 `source=course_csv` 的产物。基线版本信息记录在同目录的模型元数据中，图表位于 `outputs/course_baseline/figures/`。
