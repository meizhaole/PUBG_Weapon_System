# C 模块接入说明

本次按 INTERFACE.md 0.6 实现，仅修改 C 的训练、预测代码并新增 C 测试和本文档。A/B 源码、共享接口文档与函数签名保持原约定。训练只依赖 B 已约定的 BASIC_FEATURE_COLUMNS、FeatureSet；不要求 B 增加 CONFIG 或 MFCC_COLUMNS 常量。

## 当前可运行部分

在项目根目录运行 `python train.py`：使用 data 中老师的训练/测试 CSV，训练 KNN 和随机森林，三折训练内选参，按训练 CV Macro F1 锁定模型后才评估测试集。StandardScaler 在 KNN Pipeline 内，输入只用声学白名单。随机种子 2026；KNN 16 组参数、随机森林 8 组参数，两个特征组使用相同规则。样本来源组尚未确认，默认样本级分层验证；报告中必须注明不能排除同源片段泄漏。

产物在 outputs/course_baseline：metrics.csv 四项指标，*_cv.csv 网格验证，*_per_class.csv 逐类表现，*_confusion.csv 原始混淆计数，figures/*.png 归一化混淆图，cv_folds.csv 验证折，data_audit.json 数量和划分说明，models/ 模型及元数据。基线模型不会自动覆盖项目 models，预测接口也拒绝将课程 CSV 基线用于 MP3。

## B 交付后的正式训练

先确认 B 的 basic 为约定 10 列，basic_mfcc 再增加 mfcc_01_mean/std 至 mfcc_13_mean/std（第一项 C0）。B 交付两份含全部 38 类 weapon 标签的 CSV 和特征参数 JSON；训练与推理共同调用 B 的 extract_features。文件名、距离、方向和编号仅追溯，不作为输入。

```powershell
python train.py --train data/train_features.csv --test data/test_features.csv --source audio_reextracted --extractor-config data/feature_config.json --output outputs/formal
```

省略 --feature-set 会运行表内所有完整特征组；也可指定 basic 或 basic_mfcc。给出可靠来源组时追加 --group-column source_group，脚本会拒绝跨训练/测试重复组并使用 StratifiedGroupKFold。不要用样本编号冒充来源。CLI 的路径相对当前目录，默认课程文件则始终从脚本目录定位。Python 调用 train(feature_set='basic') 会跑对应课程 CSV 基线。

确认 B 的提取参数、同一 MP3 批量/单条数值以及流水线推理一致后，将 outputs/formal/models 的 best_model.joblib 和 feature_columns.json 成对复制到项目 models。评估插图可复制到 outputs/figures，交 A 放入报告。远程 main 已包含 B 的基础音频实现；不要将旧独立交付目录的 MFCC 模型直接配不同的 B 提取器使用。

## 正式预测

`predict_mp3(path) -> PredictionResult` 保留六字段、原始标签和独立 mock_prediction。只调用 B 的约定函数。按元数据排列特征，校验缺列、非有限值、模型列顺序/数量；confidence 取预测类别的概率，而非盲取最大值。缺模型、元数据异常、B 未完成、解码失败均返回 ok=False，其余结果字段为空。模型每次重新读取以免替换文件后沿用旧缓存；B 代码哈希若随元数据提供，会校验是否一致。

`nogun` 展示由 A 已有页面处理，不更改预测标签。此次未运行 A 界面，也未使用远程 B 的提取器重新训练正式模型，因此不宣称真实 MP3 端到端接通。B 后续仅修改绘图也可能使整文件哈希变化；需核对实际特征算法后重新导出配套元数据，不能静默跳过版本校验。

## 环境与检查

共享环境要求 Python 3.11；本机已使用之前的 Python 3.12 独立实验环境验证，本次实际版本见 outputs/c_environment.txt，不能将本次二进制基线模型当作已经验证的 Python 3.11 交付。组内 3.11 环境安装 requirements.txt 后应重新训练并复验。joblib 和 threadpoolctl 由 scikit-learn 的依赖安装。

```powershell
python -m unittest discover -s tests -p '*checks.py' -v
```

骨架测试继续验证模拟、B 的图形与基础特征接口、标签映射；C 测试用特征替身验证契约与失败分支，不把替身测试当作音频算法准确率。最终需 B 的真实特征和 A 的页面完成 INTERFACE.md 第 7 节联调。完整 MFCC 实验报告仍保留在相邻 C 独立交付目录，仅对该版本提取器成立。

## PR 基线产物范围

本 PR 的 outputs/course_baseline/models 只包含课程 CSV 基线，不是可部署的音频模型；source=course_csv 会被正式预测拒绝。版本信息记录于同目录模型元数据，实验在 Python 3.12 上运行。基线 PNG 在 outputs/course_baseline/figures。本 PR 不包含原始数据、虚拟环境、旧独立目录或 A/B 源码。
