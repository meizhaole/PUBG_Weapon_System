# C 模块接入说明

训练和预测遵循 [协作接口](doc/02-INTERFACE.md)。B 批量提取与 C 单条预测共同调用 `extract_features()`。

## 当前可运行部分

在项目根目录运行 `python train.py`：使用 data 中老师的训练/测试 CSV，训练 KNN 和随机森林，三折训练内选参，按训练 CV Macro F1 锁定模型后才评估测试集。StandardScaler 在 KNN Pipeline 内，输入只用声学白名单。随机种子 2026；KNN 16 组参数、随机森林 8 组参数，两个特征组使用相同规则。样本来源组尚未确认，默认样本级分层验证；报告中必须注明不能排除同源片段泄漏。

产物在 outputs/course_baseline：metrics.csv 四项指标，*_cv.csv 网格验证，*_per_class.csv 逐类表现，*_confusion.csv 原始混淆计数，figures/*.png 归一化混淆图，cv_folds.csv 验证折，data_audit.json 数量和划分说明，models/ 模型及元数据。基线模型不会自动覆盖项目 models，预测接口也拒绝将课程 CSV 基线用于 MP3。

## 正式训练与部署

把课程录音放在 `data/gun_sound_v2/gun_sound_train/` 和 `data/gun_sound_v2/gun_sound_test/`。目录在别处时，给批量命令指定 `--audio-root`。从项目根目录执行：

```powershell
python batch_extract.py --feature-set basic_mfcc
python train.py --train outputs/features/train_basic_mfcc.csv --test outputs/features/test_basic_mfcc.csv --source audio_reextracted --extractor-config outputs/features/feature_config.json --output outputs/formal
```

批量提取生成两份 CSV、各自的失败记录及 `feature_config.json` 清单。正式训练核对两份表的摘要、提取器版本和 38 类原始标签。任一批完全失败时没有可供本轮训练使用的清单。文件名、距离、方向和编号用于追溯。

省略训练命令的 `--feature-set` 会比较表中完整的特征组，也可指定 `basic` 或 `basic_mfcc`。若两张表已有可靠的录音来源组，追加 `--group-column source_group`，脚本会拒绝跨集合重复组并按组交叉验证。Python 调用 `train(feature_set="basic")` 会跑课程 CSV 基线。

将 `outputs/formal/models/` 中的 `best_model.joblib` 和 `feature_columns.json` 成对复制到项目 `models/`。部署前用同一个 MP3 核对批量特征、单条特征和流水线结果。正式预测可用时，网页继续通过原有上传和识别入口返回结果。

## 正式预测

`predict_mp3(path) -> PredictionResult` 保留五个字段、原始标签和独立的 `mock_prediction()`。预测前检查模型摘要、提取器版本及有序特征列，置信度取预测类别的概率。缺少任一模型文件时，HTTP 接口返回固定的 `501` 提示。模型文件或提取版本不匹配时应重新导出配套模型。

`nogun` 由页面按现有规则展示。提取器版本仅跟踪音频解码和特征计算，绘图变动不影响已部署模型的校验。

## 环境与检查

共享环境使用 Python 3.11。已提交课程基线的版本记录在该模型的元数据中。用当前环境部署正式模型前，应从正式特征重新训练并验证。joblib 和 threadpoolctl 由 scikit-learn 的依赖安装。

```powershell
python -m unittest discover -s tests -p '*checks.py' -v
```

骨架测试继续验证模拟、B 的图形与基础特征接口、标签映射；C 测试用特征替身验证契约与失败分支，不把替身测试当作音频算法准确率。最终需 B 的真实特征和 A 的页面完成 INTERFACE.md 第 7 节联调。完整 MFCC 实验报告仍保留在相邻 C 独立交付目录，仅对该版本提取器成立。

## PR 基线产物范围

本 PR 的 outputs/course_baseline/models 只包含课程 CSV 基线，不是可部署的音频模型；source=course_csv 会被正式预测拒绝。版本信息记录于同目录模型元数据，实验在 Python 3.12 上运行。基线 PNG 在 outputs/course_baseline/figures。本 PR 不包含原始数据、虚拟环境、旧独立目录或 A/B 源码。
