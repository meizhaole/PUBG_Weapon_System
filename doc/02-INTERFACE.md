# 三人协作接口 V2.0

本文件约定三人分工、Python 函数和联调验收。浏览器与 FastAPI 的路由见 [03-API.md](03-API.md)，字段、编号和标签见 [04-DATA_SCHEMA.md](04-DATA_SCHEMA.md)。

## 1. 分工

| 负责人 | 文件 | 交接内容 |
| --- | --- | --- |
| A · 界面、信息管理与联调 | `frontend/`、`backend/`、`app.py`、`config/label_map.json` | 维护 Vue、FastAPI 和独立 Streamlit 入口。调用 B、C 的接口，负责玩家登录页、武器和玩家管理、库存、历史及状态管理。 |
| B · 音频与特征 | `audio_features.py` | 给 A 交付两张 Matplotlib 图，给 C 交付特征函数、批量特征表和提取配置。 |
| C · 训练、评估与预测 | `train.py`、`predict.py` | 交付训练流水线、评估结果、模型文件和有序特征元数据，给 A 提供单文件预测。 |

~~~mermaid
flowchart LR
    Vue["Vue 联调页面"] --> API["FastAPI 接口层"]
    API --> A["WeaponManager · 武器目录和玩家库存"]
    A --> State["data/state.json · 玩家与库存"]
    API --> Mock["mock_prediction() · 固定模拟结果"]
    Streamlit["独立 Streamlit 工具"] --> A
    Streamlit --> Mock
    Streamlit -->|绘图| Plot["B · plot_audio()"]
    API -->|特征分析| Extract["B · extract_features()"]
    API -->|正式预测| C["C · predict_mp3()"]
    Streamlit -->|正式预测| C
    C -->|单条特征| Extract
~~~

Vue 可验证玩家登录、库存增改删、网页上传、音频分析和 Excel 查库。部署模型后，Vue 和 Streamlit 均可运行正式预测。启动步骤见 [README.md](../README.md)。

## 2. 音频路径交接

处理音频的 Python 接口接收运行进程可读取的本地 MP3 路径，类型为 `str`。B、C 在调用返回前完成文件读取。

| 调用场景 | 路径由谁提供 | 文件生命周期 |
| --- | --- | --- |
| Vue 上传 | FastAPI 临时落盘，通过上传返回的 `audio_id` 查找同一文件并把路径传给 B、C。 | 当前 FastAPI 进程存续期间有效，正常关闭时清理。 |
| Streamlit 上传 | `app.py` 把内容写入临时文件，给绘图和预测传同一路径。 | 本次操作结束后清理。 |
| B、C 脚本或批量处理 | 调用方从项目根目录拼接路径，区分 `gun_sound_train/` 和 `gun_sound_test/`。 | 课程录音保存在 `data/gun_sound_v2/`。 |

组内用项目相对路径交接同一段录音，例如 `data/gun_sound_v2/gun_sound_test/kar_0m_center_0552.mp3`。根目录脚本可用 `Path(__file__).resolve().parent` 获取项目位置。页面上传时，A 保留原始文件名用于展示和后续历史写入。

### 课程演示的音频选择

先用已有的上传按钮。演示前从老师提供的测试录音里挑几段放进本机的演示文件夹，现场点击“选择 MP3 文件”，打开该文件夹并上传。这能复用已经联调的流程，也方便换文件重复演示。当前 `data/` 已经有课程 Excel 和 CSV。拿到老师发的原始录音后，解压到 `data/gun_sound_v2/`，保留原来的训练和测试子目录及文件名。

如果老师要求网页内直接选样例，或需让多人用同一组文件重复演示，再加网页样例列表。列表可显示“样例 01”等名称，同时在后台保留课程原始文件名和标签。选中样例后仍走同一套音频处理流程。

## 3. B 的 Python 接口

以下是 `audio_features.py` 的 Python 接口。

### 绘图

~~~python
from matplotlib.figure import Figure

def plot_audio(audio_path: str) -> tuple[Figure, Figure]:
    ...
~~~

- 返回顺序固定为时域波形图、单边幅度频谱图，横轴分别使用秒和赫兹。
- B 返回 Matplotlib `Figure`，绘图函数内不弹窗。Streamlit 继续通过 `st.pyplot` 展示并关闭两个图对象。
- 路径无法读取时抛出 `OSError`，音频为空、损坏或无法解码时抛出 `ValueError`。
- FastAPI 调用 `get_audio_chart_points()` 为 ECharts 返回坐标，和 `plot_audio()` 共用波形及频谱计算。坐标与响应结构见 [03-API.md](03-API.md)。

### 特征提取

~~~python
from typing import Literal

FeatureSet = Literal["basic", "basic_mfcc"]

def extract_features(
    audio_path: str, feature_set: FeatureSet = "basic"
) -> dict[str, float]:
    ...
~~~

- 结果是特征名到有限数值的字典，键与 B 交付的 CSV 列名一致。批量处理与单条预测复用此函数。
- `basic` 使用下面的列顺序。`basic_mfcc` 在其后增加 13 个系数的均值和标准差，约定草案为 `mfcc_01_mean`、`mfcc_01_std` 至 `mfcc_13_mean`、`mfcc_13_std`，按系数排列且第一项对应 C0。B、C 在批量提取前确认配置。
- B 记录采样率、单声道转换方式、帧长、帧移、窗口、统计口径和 MFCC 参数，与 C 的模型一起归档。RMS 和基于 FFT 的频谱质心按原分工由 B 用 NumPy 实现。
- 读文件和解码错误沿用绘图约定。特征值无法计算为有限数值、特征集合未知时抛出 `ValueError`。批量任务记录失败文件。

| `basic` 列顺序 | 含义 |
| --- | --- |
| 1. `duration` | 音频时长，秒 |
| 2–3. `rms_mean`、`rms_std` | 分帧 RMS 的均值和标准差 |
| 4–5. `zcr_mean`、`zcr_std` | 分帧过零率的均值和标准差 |
| 6–7. `spectral_centroid_mean`、`spectral_centroid_std` | 分帧频谱质心的均值和标准差，赫兹 |
| 8–9. `spectral_bandwidth_mean`、`spectral_bandwidth_std` | 分帧频谱带宽的均值和标准差，赫兹 |
| 10. `spectral_rolloff_mean` | 分帧频谱滚降频率的均值，赫兹 |

## 4. C 的 Python 接口

~~~python
def train(feature_set: FeatureSet = "basic") -> None:
    ...

def predict_mp3(audio_path: str) -> PredictionResult:
    ...

def mock_prediction() -> PredictionResult:
    ...
~~~

- C 可以用课程训练 CSV 拟合基线，用课程测试 CSV 做最终评估。部署模型使用 B 正式特征流程生成的训练输入。保留课程 `weapon` 列的全部 38 类标签，用已约定的声学列作为模型输入。文件名、距离 `distance_m` 和 `distance_label`、方向 `direction`、样本编号用于追溯或评估分析。
- C 在 `outputs/formal/models/` 成对交付模型与元数据，部署时复制到项目根目录的 `models/`。模型包含预处理和分类器。元数据至少含 `model_name`、`feature_set` 和有序 `feature_columns`。C 同步交付评估结果和依赖版本，正式评估图表位于 `outputs/formal/figures/`。
- `predict_mp3()` 按元数据调用 B，按有序列名组装单条输入。文件、解码、模型和特征错误通过失败的 `PredictionResult` 返回，缺列或非有限特征值也按失败处理。A 展示错误并跳过库存查询和历史写入。
- `mock_prediction()` 已可独立联调，固定返回 `m4`，模型名为 `mock`，置信度为 `None`。正式预测使用成对部署的模型文件。字段定义见 [04-DATA_SCHEMA.md](04-DATA_SCHEMA.md#predictionresult)。

## 5. A 的 Python 接口

`WeaponManager(project_dir: Path = PROJECT_DIR)` 从 `project_dir` 定位课程 Excel、标签映射和状态文件。`Weapon`、`Player` 与 `HistoryRecord` 见 [04-DATA_SCHEMA.md](04-DATA_SCHEMA.md)。

| 方法 | 当前状态 |
| --- | --- |
| `get_weapon(weapon_id: int) -> Weapon \| None` | 已接入，按 Excel 编号查库。 |
| `get_weapon_by_label(label: str) -> Weapon \| None` | 已接入，按原始标签映射到 Excel 编号查库。 |
| `initialize_data() -> None`、`load_data() -> None`、`save_data() -> None` | 已接入，首次初始化演示数据，读写已有玩家库存。 |
| `add_player(nickname: str) -> Player`、`get_player(player_id: str) -> Player \| None` | 已接入，创建时分配玩家编号。 |
| `register_player(nickname: str, password: str) -> Player`、`authenticate_player(player_id: str, password: str) -> Player \| None` | 已接入，供 HTTP 注册和登录使用。 |
| `get_inventory(player_id: str) -> dict[int, int]` | 已接入，返回当前库存。 |
| `set_inventory(player_id: str, weapon_id: int, ammo: int) -> dict[int, int]` | 已接入，添加持有项或设置弹药数，返回本次保存的库存副本。 |
| `remove_inventory(player_id: str, weapon_id: int) -> dict[int, int]` | 已接入，移除持有项并返回库存副本。 |
| `add_history(player_id: str, audio_file: str, dataset_label: str) -> HistoryRecord` | 历史写入待接入，由 A 分配编号、记录时间并查询武器编号。 |
| `get_history(player_id: str) -> list[HistoryRecord]` | 历史查询待接入。 |

课堂演示使用玩家编号和演示密码，后端校验通过后可读写该玩家的库存。新玩家通过创建流程获得编号。历史待接入，接入后由 A 将正式预测结果记入当前玩家的历史。[玩家登录](03-API.md#玩家登录)

老师的作业第 2 页要求玩家可以创建、选择和切换，从武器库增删持有项，记录剩余弹药并在重启后恢复。第 4 页要求识别结果与当前玩家的库存匹配。课堂验收可使用预配与空库存账号，分别验证持有与未持有。[演示账号与库存](03-API.md#演示账号与库存)

## 6. 协作与验收

A、B、C 先核对标签映射，随后按分工交付。需要调整签名、返回字段或错误约定时，先在本文件写明原因、原接口与新接口的差异、受影响的调用方和数据，再由相关组员确认并重跑联调用例。HTTP 和数据结构有变更时，同步更新对应文档与前端 TypeScript 类型。

| 阶段 | 验收条件 |
| --- | --- |
| 本阶段骨架 | Vue 和 Streamlit 模拟识别显示 `m4`、M416 和模拟标识。Vue 可上传文件和读状态，待接入的正式接口返回明确提示。 |
| B 特征交接 | 同一个 MP3 的批量和单条特征列一致，数值落在 B、C 约定的误差内，Streamlit 可显示两张 Matplotlib 图。 |
| C 模型交接 | 同一个 MP3 的单条接口和训练流水线推理标签一致，特征集合、列名和顺序与元数据相符。 |
| A 玩家与库存 | 正确的编号和密码可登录。新增玩家编号唯一，切换玩家后只展示其库存。验证添加、更新、移除、零弹药和进程重启。 |
| A 识别与历史 | 模拟识别可查看当前玩家的持有情况。正式识别可验证库外标签和 `nogun`。历史接入后，同一文件两次成功识别使用独立历史编号。 |
| 异常与恢复 | 无效账号、损坏 MP3、缺模型或识别失败有明确提示。模拟与失败操作均不写入识别历史。 |

## 7. V2.0 变更

- 新增 Vue 联调页面和 FastAPI HTTP 接口，Streamlit 仍可独立启动。
- HTTP 契约、数据结构与协作函数分别维护。本版本新增上传编号 `audio_id`，原有编号、标签、数据路径和 B、C 函数签名沿用 V0.6 约定。
- 系统状态、上传、模拟预测、音频特征、ECharts 序列、读武器目录、玩家登录与库存可用。正式预测依赖已部署的模型。武器目录写入和历史待接入。
