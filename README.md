# PUBG 武器库存与音频识别联调 V2.0

Vue 页面通过 FastAPI 提供玩家登录、自己的武器库存管理、MP3 上传、模拟识别和正式预测。模拟识别固定返回标签 `m4`，并从课程武器表查到 M416，置信度为 `null`。

第一次接触这个项目，从 [01 入门指南](doc/01-入门指南.md) 开始。先跑通一次模拟，再按 A、B、C 的分工做自己的第一步。

```mermaid
flowchart LR
    Vue[Vue 联调页] -->|HTTP /api/v2| API[FastAPI]
    API --> Catalog[WeaponManager 与 Arms_v1.xlsx]
    API --> Players[玩家账号与库存 data/state.json]
    API --> Mock[已有模拟预测]
    API --> Algorithms[B 的音频函数与 C 的预测函数]
```

## 项目目录

需要查某个文件具体负责什么时，看 [05 项目文件说明](doc/05-项目文件说明.md)。

| 路径 | 内容 |
| --- | --- |
| `frontend/` | Vue 3、TypeScript、Vite、Element Plus，以及 ECharts 波形和频谱组件 |
| `backend/` | FastAPI 入口、音频与目录路由、玩家路由及共享业务逻辑 |
| `doc/` | 按阅读顺序编号的入门指南与对接规范 |
| `algorithms/` | B 的音频特征、批量提取和绘图，C 的模型训练和预测 |
| `scripts/` | 演示预检和模型交接验收 |
| `config/label_map.json`、`data/` | 标签映射、课程 Excel、两份课程 CSV；原始录音目录本地保留、不入库 |
| `models/`、`outputs/formal/` | 本地模型部署目录、交付的正式模型对与评估结果 |
| `tests/`、`TODO.md` | 原有接口检查、V2 HTTP 联调检查和项目待办 |

## 日常启动

依赖装好后，在两个 PowerShell 终端分别启动 FastAPI 和 Vue。

**后端终端（项目根目录）**

```powershell
conda activate pubg-team
npm start
```

`npm start` 使用当前终端的 Python。已激活装好项目依赖的 Conda 环境时，直接运行 `npm start` 即可。若 PowerShell 拦截 `npm.ps1`，可运行 `npm.cmd start`。停止后端时，在启动它的终端按 `Ctrl+C`。

**前端终端（`frontend/`）**

```powershell
npm.cmd run dev
```

打开前端终端显示的地址，通常是 `http://localhost:5173`。先登录或创建玩家，再进入音频识别工作台。顶栏还可切换武器目录、玩家档案和模型评估。浏览器由 Vite 代理连接后端，接口文档位于 `http://127.0.0.1:8000/docs`。

## 演示账号与库存

目录仅从 `data/Arms_v1.xlsx` 初始化，已有目录优先从存档恢复。`data/Arms.xlsx` 只作原始资料保留。首次运行 FastAPI 后，使用下面的课堂演示账号登录。预配账号覆盖课程目录的三个武器类别，每类一把。

| 玩家账号 | 演示密码 | 初始库存 | 右上角头像 |
| --- | --- | --- | --- |
| `20260001` | `666666` | M249（轻机枪）50 发、M416（突击步枪）30 发、98K（栓动狙击步枪）5 发 | 橄榄色头盔士兵 |
| `20260002` | `666666` | 空库存 | 蓝灰色巡逻帽士兵 |

演示头像按玩家编号匹配，其他账号显示昵称首字。头像为 128 × 128 的 WebP，每张约 2.5 KB。横幅、头像和武器图鉴截图集中存放，目录结构见 [项目文件说明](doc/05-项目文件说明.md#frontend-浏览器页面)。

1. 登录 `20260001`，从头像打开「玩家档案 → 我的库存」，检查三个类别和总弹药 85 发。返回「音频识别」运行模拟识别，M416 应显示持有且剩余 30 发。
2. 在玩家档案退出后登录 `20260002`。先运行模拟识别，检查 M416 显示未持有。再到「我的库存」选择 M416，填写弹药数量并添加。
3. 重启 FastAPI 后重新登录 `20260002`，查看保存的弹药数，再移除 M416。切回 `20260001` 核对它的库存。

玩家可通过页面创建新账号，创建时由系统分配玩家编号，新账号初始库存为空。运行状态保存在 `data/state.json`，后续启动读取保存的库存。两个固定密码仅用于本地课堂演示。

## 首次安装

首次使用时，在项目根目录执行以下命令。`environment.yml` 指定 Python 3.12.7，并通过 `requirements.txt` 安装正式模型的核心依赖。前端支持 Node.js 20.19 及以上的 20.x、22.13 及以上的 22.x，或 24 及以上版本。

```powershell
conda env create -f environment.yml
conda activate pubg-team
npm.cmd --prefix frontend ci
```

已有 `pubg-team` 环境时，依赖变更后执行 `conda env update -f environment.yml`，然后重新激活环境。

### 换一台电脑复现

1. 取得包含最新提交的完整仓库。Vue 构建需要仓库根目录 `outputs/formal/` 中已提交的指标与图片。
2. 课程表和两份课程 CSV 随仓库下载；原始录音按组内约定取得，放在 `data/gun_sound_v2/`。模型交接检查使用 `data/gun_sound_v2/gun_sound_test/m4_0m_center_0366.mp3`。网页可从任意本地路径上传课程 MP3。两份原始课程 CSV 用于重跑基线训练。
3. 按上文安装依赖，按下文成对复制模型。激活 `pubg-team` 后，在项目根目录运行 `npm.cmd run preflight`。预检会逐项检查课程表和演示 MP3 是否存在且非空，并验证正式模型能否配对和加载。失败时按输出路径处理，通过后再按[日常启动](#日常启动)运行。首次运行由本机生成演示玩家和库存，已有 `data/state.json` 可直接沿用。
4. 在项目根目录运行 `python -m scripts.verify_handoff`，再打开 Vue，验证同一 MP3 的图表、特征、正式预测与本人历史。[完整检查命令](#联调验证)

## 部署正式模型

安装环境后，在项目根目录将武器识别模型复制到 `models/`，将距离分类模型独立复制到 `models/distance/`，防止互相覆盖。

```powershell
Copy-Item -LiteralPath 'outputs/formal/models/best_model.joblib', 'outputs/formal/models/feature_columns.json' -Destination 'models/'
New-Item -ItemType Directory -Path 'models/distance' -Force | Out-Null
Copy-Item -LiteralPath 'outputs/distance/models/best_model.joblib', 'outputs/distance/models/feature_columns.json' -Destination 'models/distance/'
```

启动服务后，`GET /api/v2/status` 中的 `capabilities.prediction` 与 `capabilities.distance_prediction` 应为 `available`。正式预测会返回武器和档位距离；例如显示「50m 左右」。缺少距离模型时武器识别仍可用。[距离模型指标、混淆矩阵和适用限制](outputs/distance/交接结果.md)

在正式音频特征表已准备好时，使用 `python -m algorithms.train --target distance_label` 重新训练六档距离分类器，模型与测试结果写入独立的 `outputs/distance/`。

### 页面查看正式评估

「模型评估」分别展示武器与距离分类的独立测试集指标和混淆矩阵。距离评估为六个课程标注档，详见[模型报告](outputs/distance/交接结果.md)。

## 对接文档与阅读顺序

| 阅读顺序 | 用来解决什么问题 |
| --- | --- |
| [01 入门指南](doc/01-入门指南.md) | 从启动到第一次联调，按角色说明学什么、改哪个文件、怎么验证 |
| [02 三人协作接口](doc/02-INTERFACE.md) | 三人职责、Python 签名、音频与模型交接、联调验收 |
| [03 前后端 HTTP 接口](doc/03-API.md) | `/api/v2` 路由、授权、错误及目录、库存和历史的联动 |
| [04 统一数据结构](doc/04-DATA_SCHEMA.md) | 武器编号、原始标签、玩家与历史编号、库存与绘图数据结构 |
| [05 项目文件说明](doc/05-项目文件说明.md) | 按目录查每个文件放什么、负责什么、由谁生成 |
| [A 部分验收报告](doc/A部分_最终验收报告.md) | 课堂演示步骤、联调结果和验收截图 |
| [B 音频模块说明](doc/音频模块说明.md) | 音频特征、批量提取和绘图 |
| [C 正式模型交接结果](doc/正式模型交接结果.md) | 正式产物、实验结果和复现命令 |

### V2.0 接口变更

- A 负责 Vue、FastAPI、信息管理和联调。上传 MP3 后，在「分析结果 → 波形与频谱」点击「查看波形与频谱」，Vue 显示两张 ECharts 图。
- 玩家可创建账号、登录、退出并切换账号，在自己的库存中添加武器、更新弹药数、移除和查看持有列表。零发弹药表示仍持有该武器。
- 正式预测使用本地部署的模型对。成功匹配目录时，页面显示名称、类别、伤害、已录入的射速和当前玩家持有情况，有对应素材时也显示照片。成功的正式预测会刷新「玩家档案 → 识别历史」。目录可按编号、名称、伤害和射速排序，增删改需由部署者显式授权。[HTTP 契约](doc/03-API.md)
- 上传文件位于 FastAPI 单进程的临时目录。正常停服会清理该批文件，重启后需重新上传。模拟结果不会写入库存或历史。

## 课程数据与交接产物

仓库的 `data/` 包含 `Arms_v1.xlsx`、`train_selected_features.csv` 和 `test_selected_features.csv`。原始录音不纳入仓库，需按组内约定取得后放在 `data/gun_sound_v2/` 的 `gun_sound_train/` 和 `gun_sound_test/` 子目录；该目录已加入 `.gitignore`。

课程演示可以先把少量老师提供的测试 MP3 集中到本地文件夹，在现有页面点“选择 MP3 文件”上传。[音频演示方案](doc/02-INTERFACE.md#课程演示的音频选择)

正式模型对位于 `outputs/formal/models/`，评估插图位于 `outputs/formal/figures/`。`data/state.json` 保存本地玩家、库存、密码摘要、武器目录和识别历史。

## 联调验证

```powershell
python -m pip install ruff
python -m unittest discover -s tests -p '*_checks.py' -v
python -m scripts.verify_handoff
$pythonFiles = git ls-files '*.py'
python -m ruff check $pythonFiles
python -m ruff format --check $pythonFiles
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run format:check
npm.cmd --prefix frontend run build
```

| 检查 | 本阶段结果 |
| --- | --- |
| Python 接口回归 | 覆盖账号、库存、目录、历史、模拟与正式预测、音频上传、特征和图表坐标。测试总数见命令输出。 |
| FastAPI | OpenAPI 列出 21 项 HTTP 操作。本人库存和历史受当前会话约束，未登录返回 `401`，跨账号访问返回 `403`。 |
| 前端检查 | ESLint、Prettier、TypeScript 和 Vite 构建均通过。 |
| Vue 浏览器联调 | Playwright CLI 验证账号与库存、真实 MP3 的识别历史、换号后丢弃旧响应，以及目录排序、授权写入和库存冲突。 |

部署正式模型后，使用课程测试集 `m4_0m_center_0366.mp3` 验证上传、两张图、10 维基础特征、36 维含 MFCC 特征、正式识别和本人历史。两种特征可在界面切换查看，正式预测始终按模型元数据选取特征。[本轮联调记录](doc/A_TODO.md#正式模型最终联调)
