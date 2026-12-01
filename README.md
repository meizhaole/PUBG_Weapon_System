# PUBG 武器库存与音频识别联调 V2.0

Vue 页面通过 FastAPI 提供玩家登录、自己的武器库存管理、MP3 上传和模拟识别。`app.py` 仍可独立启动 Streamlit。模拟识别固定返回标签 `m4`，并从课程武器表查到 M416，置信度为 `null`。

第一次接触这个项目，从 [01 入门指南](doc/01-入门指南.md) 开始。先跑通一次模拟，再按 A、B、C 的分工做自己的第一步。

```mermaid
flowchart LR
    Vue[Vue 联调页] -->|HTTP /api/v2| API[FastAPI]
    API --> Catalog[WeaponManager 与 Arms.xlsx]
    API --> Players[玩家账号与库存 data/state.json]
    API --> Mock[已有模拟预测]
    Streamlit[Streamlit 联调入口] --> Catalog
    Streamlit --> Mock
    Streamlit -. 待接入 .-> Algorithms[B 的音频函数与 C 的预测函数]
    API -. 待接入 .-> Algorithms
```

## 项目目录

需要查某个文件具体负责什么时，看 [05 项目文件说明](doc/05-项目文件说明.md)。

| 路径 | 内容 |
| --- | --- |
| `frontend/` | Vue 3、TypeScript、Vite、Element Plus，以及 ECharts 波形和频谱组件 |
| `backend/` | FastAPI 入口、HTTP 数据模型和错误响应 |
| `doc/` | 按阅读顺序编号的入门指南与对接规范 |
| `app.py`、`weapon_manager.py` | Streamlit 联调入口、武器目录及玩家、库存、历史的 Python 接口 |
| `audio_features.py`、`train.py`、`predict.py` | B 的绘图和特征接口、C 的训练和预测接口 |
| `config/label_map.json`、`data/` | 标签映射、课程 Excel、两份课程 CSV 和原始录音目录 |
| `models/`、`outputs/figures/` | 正式模型及元数据、评估插图 |
| `tests/`、`TODO.md` | 原有接口检查、V2 HTTP 联调检查和项目待办 |

## 日常启动

依赖装好后，打开两个 PowerShell 终端，分别进入对应目录。后端终端使用已装依赖的 Conda 环境，本机为 `audio_env`。

**后端终端（`backend/`）**

```powershell
python -m uvicorn backend.main:app --app-dir ..
```

**前端终端（`frontend/`）**

```powershell
npm.cmd run dev
```

打开前端终端显示的地址，通常是 `http://localhost:5173`。浏览器由 Vite 代理连接后端，后端的接口文档位于 `http://127.0.0.1:8000/docs`。

## 演示账号与库存

首次运行 FastAPI 前，将课程 `Arms.xlsx` 放到 `data/`。使用下面的课堂演示账号登录。预配账号覆盖课程目录的三个武器类别，每类一把。

| 玩家账号 | 演示密码 | 初始库存 |
| --- | --- | --- |
| `20260001` | `666666` | M249（轻机枪）50 发、M416（突击步枪）30 发、98K（栓动狙击步枪）5 发 |
| `20260002` | `666666` | 空库存 |

1. 登录 `20260001`，检查三个类别和总弹药 85 发。运行模拟识别，M416 应显示持有且剩余 30 发。
2. 退出后登录 `20260002`。先运行模拟识别，检查 M416 显示未持有。再从目录选 M416 加入自己的库存，填写弹药数量。
3. 重启 FastAPI 后重新登录 `20260002`，查看保存的弹药数，再移除 M416。切回 `20260001` 核对它的库存。

玩家可通过页面创建新账号，创建时由系统分配玩家编号，新账号初始库存为空。运行状态保存在 `data/state.json`，后续启动读取保存的库存。两个固定密码仅用于本地课堂演示。

## 首次安装

首次使用或依赖变更时，在项目根目录执行以下命令。使用已有的 Python 3.11 Conda 环境。前端支持 Node.js 20.19 及以上的 20.x、22.13 及以上的 22.x，或 24 及以上版本。

```powershell
conda activate audio_env
python -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
```

## Streamlit 独立联调

在项目根目录运行以下命令，然后在页面选择“模拟联调”。

```powershell
python -m streamlit run app.py
```

## 对接文档与阅读顺序

| 阅读顺序 | 用来解决什么问题 |
| --- | --- |
| [01 入门指南](doc/01-入门指南.md) | 从启动到第一次联调，按角色说明学什么、改哪个文件、怎么验证 |
| [02 三人协作接口](doc/02-INTERFACE.md) | 三人职责、Python 签名、音频与模型交接、联调验收 |
| [03 前后端 HTTP 接口](doc/03-API.md) | `/api/v2` 路由、响应和错误、玩家登录和库存接口 |
| [04 统一数据结构](doc/04-DATA_SCHEMA.md) | 武器编号、原始标签、玩家与历史编号、库存与绘图数据结构 |
| [05 项目文件说明](doc/05-项目文件说明.md) | 按目录查每个文件放什么、负责什么、由谁生成 |

### V2.0 接口变更

- A 负责 Vue、FastAPI、信息管理和联调。已有 `plot_audio()` 继续给 Streamlit 返回 Matplotlib 图，ECharts 预留独立的波形和单边幅度频谱数据接口。
- 玩家可创建账号、登录、退出并切换账号，在自己的库存中添加武器、更新弹药数、移除和查看持有列表。零发弹药表示仍持有该武器。
- B 的绘图与特征提取、C 的训练与正式预测仍按原约定交接。正式预测、特征、图表数据、武器目录写入与历史接口显示待接入提示。
- 上传文件位于 FastAPI 单进程的临时目录。正常停服会清理该批文件，重启后需重新上传。模拟结果不会写入库存或历史。

## 课程数据与交接产物

`data/` 使用原有的 `Arms.xlsx`、`train_selected_features.csv` 和 `test_selected_features.csv`。原始录音放在 `data/gun_sound_v2/`，保留 `gun_sound_train/` 和 `gun_sound_test/`。克隆仓库后，按组内约定另行取得课程数据。

课程演示可以先把少量老师提供的测试 MP3 集中到本地文件夹，在现有页面点“选择 MP3 文件”上传。[音频演示方案](doc/02-INTERFACE.md#课程演示的音频选择)

C 将 `best_model.joblib` 与 `feature_columns.json` 一同放入 `models/`，评估插图放入 `outputs/figures/`。`data/state.json` 保存本地玩家、库存和密码摘要。

## 联调验证

```powershell
python -m pip install httpx ruff
python -m unittest discover -s tests -p '*_checks.py' -v
python -m ruff check backend weapon_manager.py tests/api_checks.py
python -m ruff format --check backend weapon_manager.py tests/api_checks.py
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run format:check
npm.cmd --prefix frontend run build
```

| 检查 | 本阶段结果 |
| --- | --- |
| Python 接口回归 | 12 项通过，覆盖登录与账号隔离、库存持久化、保存失败回滚、旧存档读取、模拟及上传。 |
| FastAPI | OpenAPI 列出 21 项 HTTP 操作。库存访问受当前会话约束，未登录返回 `401`，跨账号访问返回 `403`。 |
| 前端检查 | ESLint、Prettier、TypeScript 和 Vite 构建均通过。 |
| Vue 浏览器联调 | Playwright 验证演示账号登录、新建玩家、切换隔离、库存添加/修改/移除、FastAPI 重启后恢复和模拟识别查库存。 |
| Streamlit 独立联调 | 模拟识别仍显示 `m4` 和 M416。 |

上传联调用一段静音 MP3 验证传输。正式识别、声学特征和频谱数值留待 B、C 交付后验收。
