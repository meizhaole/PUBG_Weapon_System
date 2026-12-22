# C 的正式模型训练与交接

C，麻烦你交付一套能在网页上传 MP3 后直接识别的模型。我收到后会把模型部署到项目根目录的 `models/`，再跑网页联调。

你已经提交了 KNN、随机森林的训练与评估代码，以及用老师提供的特征表训练的课程基线。老师允许用这份预提取特征表做分类和评估。系统集成另有一条要求，上传 MP3 时的预处理和特征提取要与训练时一致。现在网页会调用 B 的 `extract_features()`，所以这次需要交付一套用同一特征流程训练的模型。课程依据见课程设计说明第 4 页第 3、4 节，项目约定见 [C 模块接入说明](C_HANDOFF.md)。

**如果你已经用当前版本的 B 特征流程训练过，直接按第 3、4 步核验并交付即可。** 如果手头只有 `outputs/course_baseline/models/` 下标记为 `source=course_csv` 的模型，从第 1 步开始。

## 1. 确认课程 MP3 和代码版本

- 从项目根目录开始，使用已经装好依赖的 Conda 环境。本机记录的环境名是 `audio_env`，如果你的环境名不同，用你已有的环境即可。
- 使用和网页联调一致的 `algorithms/audio_features.py`、`algorithms/batch_extract.py`、`algorithms/train.py`、`algorithms/predict.py`。交付时附上训练所用 Git 提交号和环境版本。
- 课程录音按老师提供的划分放在 `data/gun_sound_v2/gun_sound_train/` 和 `data/gun_sound_v2/gun_sound_test/`。我这边确认训练目录有 1,317 段，测试目录有 878 段，两个目录的文件名都覆盖 38 个标签。按实际提取结果记录成功和失败数。

## 2. 用 B 的特征流程提取并训练

在项目根目录运行下面的 PowerShell 命令。第一条提取命令成功并核对输出后，再运行训练命令。

```powershell
conda activate audio_env
python -m algorithms.batch_extract --feature-set basic_mfcc
```

录音放在别处时，给批量提取命令加上 `--audio-root '包含 gun_sound_train 和 gun_sound_test 的目录'`。核对 `outputs/features/` 中的 `train_basic_mfcc.csv`、`test_basic_mfcc.csv`、各自的 `.errors.csv` 和同批 `feature_config.json`。若有失败，记录文件和原因。确认训练、测试各保留课程规定的 38 类，训练集每类至少 3 条，再继续。

```powershell
python -m algorithms.train `
  --train outputs/features/train_basic_mfcc.csv `
  --test outputs/features/test_basic_mfcc.csv `
  --source audio_reextracted `
  --extractor-config outputs/features/feature_config.json `
  --output outputs/formal
```

这条命令会用现有流程比较 KNN 和随机森林在基础特征、基础特征加 MFCC 两组输入上的表现。用训练集内三折交叉验证的 Macro F1 选定部署模型，独立测试集用于最终评估。训练输入沿用声学列，文件名、距离、方向和编号用于追溯。若能确认原始录音来源组，按分组要求检查训练和测试有无交叉；否则在评估里注明来源组未确认、使用样本级分层验证。

## 3. 用同一条课程测试 MP3 自测

建议用 `data/gun_sound_v2/gun_sound_test/m4_0m_center_0366.mp3`，我这边已有这段。也可以发我你实际验证的另一条测试录音的文件名。

1. 先检查同一次训练生成的 `feature_columns.json`。应包含 `source=audio_reextracted`、`extractor_sha256`、`model_sha256`、特征集合和有序特征列。
2. 在 `test_basic_mfcc.csv` 找到这条录音，按模型元数据里的列和顺序，对照 B 的 `extract_features()` 单条结果。用同一份模型比较批量行和单条预测，原始预测标签应一致。
3. 本地有这对模型时，可把它们成对复制到你本机项目根目录的 `models/`，调用 `predict_mp3()` 验证返回 `ok=True`。把实际预测标签、置信度和模型名发我。录音文件名里的 `m4` 用于核对真实标签，回传结果以实际预测为准。

## 4. 把这些文件一次发给我

| 内容 | 路径或说明 |
| --- | --- |
| 正式模型对 | `outputs/formal/models/best_model.joblib` 和同目录的 `feature_columns.json`，请从同一次训练一起取出。 |
| 正式评估 | `outputs/formal/metrics.csv`、`data_audit.json` 和 `figures/` 下的混淆矩阵。指标表保留 Accuracy、Macro Precision、Macro Recall、Macro F1。 |
| 复现信息 | `outputs/features/feature_config.json`、提取成功和失败数、训练提交号、环境版本。若有失败文件，请附相应的 `.errors.csv`。 |
| 联调用的样本结果 | 测试 MP3 文件名、真实标签、实际预测标签、置信度、模型名，以及批量与单条预测是否一致。 |

模型和评估产物通过组内文件交接发给我即可。收到后我会成对复制到 A 这边的根 `models/`，确认系统状态里的正式预测显示可用，再上传同一条 MP3 对照你的结果。
