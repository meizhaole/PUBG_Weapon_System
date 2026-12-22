# 三人协作接口 V2.0

本文件约定三人分工、Python 函数和联调验收。浏览器与 FastAPI 的路由见 [03-API.md](03-API.md)，字段、编号和标签见 [04-DATA_SCHEMA.md](04-DATA_SCHEMA.md)。

## 1. 分工

| 负责人 | 文件 | 交接内容 |
| --- | --- | --- |
| A · 界面、信息管理与联调 | `frontend/`、`backend/`、`config/label_map.json` | 维护 Vue 页面和 FastAPI 接口。调用 B、C 的接口，负责玩家登录页、武器和玩家管理、库存、历史及状态管理。 |
| B · 音频与特征 | `algorithms/audio_features.py`、`algorithms/batch_extract.py`、`algorithms/plot_feature_distributions.py` | 给 A 交付波形和频谱坐标以及 Matplotlib 绘图函数，给 C 交付特征函数、批量特征表和提取配置。 |
| C · 训练、评估与预测 | `algorithms/train.py`、`algorithms/predict.py` | 交付训练流水线、评估结果、模型文件和有序特征元数据，给 A 提供单文件预测。 |

~~~mermaid
flowchart LR
    Vue["Vue 联调页面"] --> API["FastAPI 接口层"]
    API --> A["WeaponManager · 武器目录、玩家库存与历史"]
    A --> State["data/state.json · 持久化状态"]
    API --> Mock["mock_prediction() · 固定模拟结果"]
    API -->|波形和频谱坐标| Plot["B · get_audio_chart_points()"]
    API -->|特征分析| Extract["B · extract_features()"]
    API -->|正式预测| C["C · predict_mp3()"]
    C -->|单条特征| Extract
~~~

Vue 通过 FastAPI 验证玩家登录、库存增改删、网页上传、音频分析和 Excel 查库。部署模型后，可在同一页面运行正式预测。启动步骤见 [README.md](../README.md)。

## 2. 音频路径交接

处理音频的 Python 接口接收运行进程可读取的本地 MP3 路径，类型为 `str`。B、C 在调用返回前完成文件读取。

| 调用场景 | 路径由谁提供 | 文件生命周期 |
| --- | --- | --- |
| Vue 上传 | FastAPI 临时落盘，通过上传返回的 `audio_id` 查找同一文件并把路径传给 B、C。 | 当前 FastAPI 进程存续期间有效，正常关闭时清理。 |
| B、C 脚本或批量处理 | 调用方从项目根目录拼接路径，区分 `gun_sound_train/` 和 `gun_sound_test/`。 | 课程录音保存在 `data/gun_sound_v2/`。 |

组内用项目相对路径交接同一段录音，例如 `data/gun_sound_v2/gun_sound_test/kar_0m_center_0552.mp3`。`algorithms/` 和 `scripts/` 内的模块用 `Path(__file__).resolve().parents[1]` 定位项目根目录。上传时，A 在进程内用 `audio_id` 索引清理后的原始文件名，供页面展示与成功识别后写入历史。

### 课程演示的音频选择

演示前从老师提供的测试录音里挑几段放进本机的演示文件夹，现场用 Vue 的“选择 MP3 文件”上传。课程 Excel、基线 CSV 和原始 MP3 按组内约定取得。拿到原始录音后，将整套数据解压到 `data/gun_sound_v2/`，保留原来的训练和测试子目录及文件名。

如果老师要求网页内直接选样例，或需让多人用同一组文件重复演示，再加网页样例列表。列表可显示“样例 01”等名称，同时在后台保留课程原始文件名和标签。选中样例后仍走同一套音频处理流程。

## 3. B 的 Python 接口

以下是 `algorithms/audio_features.py` 的 Python 接口。

### 绘图

~~~python
from matplotlib.figure import Figure

def plot_audio(audio_path: str) -> tuple[Figure, Figure]:
    ...
~~~

- 返回顺序固定为时域波形图、单边幅度频谱图，横轴分别使用秒和赫兹。
- B 返回 Matplotlib `Figure`，绘图函数内不弹窗。Python 调用方可保存图形，用完后关闭两个图对象。
- 路径无法读取时抛出 `OSError`，音频为空、损坏或无法解码时抛出 `ValueError`。
- FastAPI 调用 `get_audio_chart_points()` 为 Vue 的 ECharts 返回坐标，和 `plot_audio()` 共用波形及频谱计算。[HTTP 响应结构](03-API.md) · [图形与坐标一致性测试](../tests/interface_checks.py)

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

- 武器分类使用 `weapon` 标签。另一个独立距离分类器把 `distance_label` 当作目标标签，使用相同的 10 维基础声学特征或 36 维 basic_mfcc 声学特征作为输入。`filename`、`distance_m`、方向和样本编号只用于溯源，不进入声学特征。无距离标注的 `nogun` 不用于距离训练。
- C 在 `outputs/formal/models/` 成对交付模型与元数据，部署时复制到项目根目录的 `models/`。模型包含预处理和分类器。元数据至少含 `model_name`、`feature_set` 和有序 `feature_columns`。C 同步交付评估结果和依赖版本，正式评估图表位于 `outputs/formal/figures/`。
- `predict_mp3()` 按元数据调用 B，按有序列名组装单条输入。文件、解码、模型和特征错误通过失败的 `PredictionResult` 返回，缺列或非有限特征值也按失败处理。A 展示错误并跳过库存查询和历史写入。
- `mock_prediction()` 已可独立联调，固定返回 `m4`，模型名为 `mock`，置信度为 `None`。正式预测使用成对部署的模型文件。字段定义见 [04-DATA_SCHEMA.md](04-DATA_SCHEMA.md#predictionresult)。
- 正式武器预测沿用原结果字段。配套距离模型另返回 `distance_label` 与展示文本 `distance_text`，例如 `50m`、`50m 左右`。无枪声不作距离估计。将武器模型复制到 `models/`，将距离模型复制到 `models/distance/`。

## 5. A 的 Python 接口

[`backend/weapon_manager.py`](../backend/weapon_manager.py) 的 `WeaponManager(project_dir: Path = PROJECT_DIR)` 从 `project_dir` 定位课程 Excel、标签映射和状态文件。`Weapon`、`Player` 与 `HistoryRecord` 见 [04-DATA_SCHEMA.md](04-DATA_SCHEMA.md)。

| 方法 | 当前状态 |
| --- | --- |
| `get_weapon(weapon_id: int) -> Weapon \| None` | 按编号读取当前目录。 |
| `get_weapon_by_label(label: str) -> Weapon \| None` | 按原始标签查当前目录，映射对应条目已删除时返回 `None`。 |
| `list_weapons(sort_by="weapon_id", descending=False) -> list[Weapon]` | 复制并排序目录。可按编号、名称、伤害或射速排序。伤害与射速的空值最后，并列项按编号升序。 |
| `add_weapon(weapon: Weapon) -> Weapon`、`update_weapon(weapon_id: int, **changes) -> Weapon` | 保存新增或更新后的目录条目。新增保留 1 至 6 号，现存武器编号固定。 |
| `delete_weapon(weapon_id: int) -> None` | 库存无人持有时删除目录条目，标签映射和历史保留原编号。 |
| `initialize_data() -> None`、`load_data() -> None`、`save_data() -> None` | 首次初始化演示数据，读写玩家库存，从存档恢复目录。 |
| `add_player(nickname: str) -> Player`、`get_player(player_id: str) -> Player \| None` | 已接入，创建时分配玩家编号。 |
| `register_player(nickname: str, password: str) -> Player`、`authenticate_player(player_id: str, password: str) -> Player \| None` | 已接入，供 HTTP 注册和登录使用。 |
| `get_inventory(player_id: str) -> dict[int, int]` | 已接入，返回当前库存。 |
| `set_inventory(player_id: str, weapon_id: int, ammo: int) -> dict[int, int]` | 已接入，添加持有项或设置弹药数，返回本次保存的库存副本。 |
| `remove_inventory(player_id: str, weapon_id: int) -> dict[int, int]` | 已接入，移除持有项并返回库存副本。 |
| `add_history(player_id: str, audio_file: str, dataset_label: str) -> HistoryRecord` | 分配编号、记录时间、查询武器编号并保存历史。正式预测成功后为登录玩家调用。 |
| `get_history(player_id: str) -> list[HistoryRecord]` | 按历史编号降序返回指定玩家记录，HTTP 层校验本人会话。 |

课堂演示使用玩家编号和演示密码。Vue 登录后开放工作台，后端校验会话后允许读写本人库存、查询本人历史。新玩家通过创建流程获得编号。正式预测请求开始时绑定玩家身份，成功后用原始文件名和原始标签保存该玩家的历史。正式识别 API 允许匿名请求，模拟、失败与匿名请求无个人历史写入。[玩家登录](03-API.md#玩家登录) · [本人识别历史](03-API.md#本人识别历史)

教师课程设计说明第 2 页要求创建、选择和切换玩家，从武器库增删本人持有项，记录剩余弹药并在重启后恢复，还要求支持伤害、射速排序。第 4 页要求预测后显示对应武器的名称、类型、伤害和射速，与当前玩家库存匹配，并保存可查询的个人历史。课堂验收可使用预配与空库存账号验证两种情况。[演示账号与库存](03-API.md#演示账号与库存)

教师课程设计说明未规定全局目录授权和全体玩家列表的可见范围。本项目将目录读取公开，写入默认关闭，由部署者通过 `PUBG_CATALOG_ADMIN_IDS` 显式授权启动时已存在的账号。普通玩家可在 Vue 管理本人库存和查看本人历史，专用账号经授权后可在“维护目录”中新增、编辑和删除武器。写请求使用现有 Cookie 会话。[目录写入权限](03-API.md#写入权限)

## 6. 协作与验收

A、B、C 先核对标签映射，随后按分工交付。需要调整签名、返回字段或错误约定时，先在本文件写明原因、原接口与新接口的差异、受影响的调用方和数据，再由相关组员确认并重跑联调用例。HTTP 和数据结构有变更时，同步更新对应文档与前端 TypeScript 类型。

| 阶段 | 验收条件 |
| --- | --- |
| 页面联调 | Vue 模拟识别显示 `m4`、M416 和模拟标识，并支持上传文件和查看状态。部署模型后可在页面运行正式预测。 |
| B 特征交接 | 同一个 MP3 的批量和单条特征列一致，数值落在 B、C 约定的误差内。Vue 显示波形与频谱，Python 测试验证两张 Matplotlib 图及其坐标。 |
| C 模型交接 | 同一个 MP3 的单条接口和训练流水线推理标签一致，特征集合、列名和顺序与元数据相符。 |
| 正式评估展示 | Vue 读取 `outputs/formal/metrics.csv` 与 C 交付的混淆矩阵图片，展示四组测试指标。演示模型根据训练集交叉验证选定。 |
| A 玩家与库存 | 正确的编号和密码可登录。新增玩家编号唯一，切换玩家后只展示其库存。验证添加、更新、移除、零弹药和进程重启。 |
| A 识别与历史 | 模拟识别可查看当前玩家的持有情况。正式识别保存原始库外标签和 `nogun`，同一文件两次成功识别使用不同历史编号。用 Vue 验证自动刷新、换号清空和重启后重新登录读取，用 HTTP 验证跨账号访问返回 `403`。 |
| A 目录管理 | 用 HTTP 验证匿名读取和排序，用 Vue 验证登录后排序、普通玩家收到拒绝提示、授权账号增改删和库存选项刷新。库存仍持有的条目删除返回 `409`。 |
| 异常与恢复 | 无效账号、损坏 MP3、缺模型或识别失败有明确提示。访客、模拟与失败操作均无个人历史写入。 |

## 7. V2.0 变更

- 联调页面使用 Vue，音频、玩家、库存、武器目录和本人识别历史通过 FastAPI HTTP 接口接入。
- HTTP 契约、数据结构与协作函数分别维护。本版本新增上传编号 `audio_id`，原有编号、标签、数据路径和 B、C 函数签名沿用 V0.6 约定。
- 系统状态、上传、模拟预测、音频特征、ECharts 序列、目录读写、玩家登录、本人库存和本人历史的 HTTP 接口可用。正式预测依赖已部署的模型。全体玩家列表仍为预留接口。
