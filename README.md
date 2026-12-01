# PUBG 音频识别联调骨架 V2.0

Vue 页面通过 FastAPI 完成系统状态查询、MP3 上传、武器查库和模拟识别。`app.py` 仍可独立启动 Streamlit。模拟识别固定返回标签 `m4`，并从课程武器表查到 M416，置信度为 `null`。

```mermaid
flowchart LR
    Vue[Vue 联调页] -->|HTTP /api/v2| API[FastAPI]
    API --> Catalog[WeaponManager 与 Arms.xlsx]
    API --> Mock[已有模拟预测]
    Streamlit[Streamlit 联调入口] --> Catalog
    Streamlit --> Mock
    Streamlit -. 待接入 .-> Algorithms[B 的音频函数与 C 的预测函数]
    API -. 待接入 .-> Algorithms
```

## 项目目录

| 路径 | 内容 |
| --- | --- |
| `frontend/` | Vue 3、TypeScript、Vite、Element Plus，以及 ECharts 波形和频谱组件 |
| `backend/` | FastAPI 入口、HTTP 数据模型和错误响应 |
| `app.py`、`weapon_manager.py` | Streamlit 联调入口、武器目录及玩家、库存、历史的 Python 接口 |
| `audio_features.py`、`train.py`、`predict.py` | B 的绘图和特征接口、C 的训练和预测接口 |
| `config/label_map.json`、`data/` | 标签映射、课程 Excel、两份课程 CSV 和原始录音目录 |
| `models/`、`outputs/figures/` | 正式模型及元数据、评估插图 |
| `tests/`、`TODO.md` | 原有接口检查、V2 HTTP 联调检查和项目待办 |

## 安装与启动

在 Windows PowerShell 中进入项目根目录。使用已有的 Conda Python 3.11 环境，本机验证使用 `audio_env`。前端支持 Node.js 20.19 及以上的 20.x、22.13 及以上的 22.x，或 24 及以上版本。

```powershell
conda activate audio_env
python -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
```

启动 FastAPI，默认在 `127.0.0.1:8000` 提供 `/api/v2` 和 `/docs`。

```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

另开一个 PowerShell 在项目根目录启动 Vue，打开 `http://127.0.0.1:5173`。Vite 将 `/api/v2` 请求转发到 FastAPI。点击“运行模拟识别”即可联调，上传 MP3 后可检查正式接口的待接入响应。

```powershell
npm.cmd --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

单独运行 Streamlit 时，从其页面选择“模拟联调”。

```powershell
python -m streamlit run app.py
```

## 接口变更清单

| 文档 | V2.0 内容 |
| --- | --- |
| [INTERFACE.md](INTERFACE.md) | 三人职责、Python 签名、模型与特征交接、接口变更流程 |
| [API.md](API.md) | `/api/v2` 路由、请求与响应、HTTP 错误、当前可用状态及预留接口 |
| [DATA_SCHEMA.md](DATA_SCHEMA.md) | 武器编号、原始标签、玩家与历史编号、库存、模型和绘图数据结构 |

- A 负责 Vue、FastAPI、信息管理和联调。已有 `plot_audio()` 继续给 Streamlit 返回 Matplotlib 图，ECharts 预留独立的波形和单边幅度频谱数据接口。
- B 的绘图与特征提取、C 的训练与正式预测仍按原约定交接。当前正式预测、特征、图表数据、武器写入、玩家、库存和历史的预留能力均有明确的待接入提示。
- 上传文件位于 FastAPI 单进程的临时目录。正常停服会清理该批文件，重启后需重新上传。模拟结果不会写入库存或历史。

## 课程数据与交接产物

`data/` 使用原有的 `Arms.xlsx`、`train_selected_features.csv` 和 `test_selected_features.csv`。原始录音放在 `data/gun_sound_v2/`，保留 `gun_sound_train/` 和 `gun_sound_test/`。克隆仓库后，按组内约定另行取得课程数据。

C 将 `best_model.joblib` 与 `feature_columns.json` 一同放入 `models/`，评估插图放入 `outputs/figures/`。后续由 A 按数据规范接入 `data/state.json`。

## 联调验证

```powershell
python -m pip install httpx ruff
python -m unittest discover -s tests -p '*_checks.py' -v
python -m ruff check backend tests/api_checks.py
python -m ruff format --check backend tests/api_checks.py
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run format:check
npm.cmd --prefix frontend run build
```

| 检查 | 本阶段结果 |
| --- | --- |
| Python 接口回归 | 8 项通过，覆盖原有 Python 约定、V2 模拟结果、上传校验和上传引用。 |
| FastAPI | OpenAPI 列出 17 项 HTTP 操作。验证了 20 MiB 边界、正常停服清理和旧上传编号失效。 |
| 前端检查 | ESLint、Prettier、TypeScript 和 Vite 构建均通过。 |
| Vue 浏览器联调 | Playwright 验证 Vite 代理、六条武器记录、`m4` → M416、MP3 上传、调试事件和三条 `501` 待接入提示。 |
| Streamlit 浏览器联调 | 独立启动后，模拟识别显示 `m4` 和 M416。 |

上传联调用一段静音 MP3 验证传输。正式识别、声学特征和频谱数值留待 B、C 交付后验收。
