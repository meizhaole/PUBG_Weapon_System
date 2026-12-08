# A 的剩余工作与逐步验收

审查日期 2026-12-08。以本地 `main` 的实现和验收结果为准。课堂演示通过 Vue 页面和 FastAPI 完成。各节的提示词可单独复制给 Codex，按完成条件更新 [项目 TODO](TODO.md)。

## B 交付复核

| 已交付并复核 | A 后续使用 |
| --- | --- |
| 本机有课程 Excel、原始 MP3，以及 [正式特征表与提取清单](outputs/features/feature_config.json)。训练集 1317 条，测试集 878 条，各覆盖 38 类，失败均为 0。两份 CSV 摘要已核对。 | 沿用课程划分和文件名。使用同一条录音复验两种特征和两张图。课堂报告需要特征分布图时，可用 [绘图脚本](plot_feature_distributions.py)。 |
| [音频处理](audio_features.py) 已接入 FastAPI 与页面。基础特征 10 项，含 MFCC 共 36 项。 | 课堂现场核对 Vue 的两张 ECharts 图都来自刚上传的文件。`plot_audio()` 可独立生成 Matplotlib 图。 |

## C 交付复核

| 已交付并复核 | A 后续使用 |
| --- | --- |
| [PR #3](https://github.com/meizhaole/PUBG_Weapon_System/pull/3) 已交付正式模型对、训练审计和四组评估。本机根目录 `models/` 已部署 `KNN_basic_mfcc`。 | 其他电脑按 [部署说明](README.md#部署正式模型)成对复制模型和元数据，按 [交接结果](正式模型交接结果.md)运行核验。 |
| 实际加载交付模型后，878 条测试预测与 C 的记录逐条一致。正式模型测试准确率为 85.42%，Macro F1 为 82.80%。[课程 CSV 基线](outputs/course_baseline/metrics.csv)单独保留。 | 汇报使用 [正式指标](outputs/formal/metrics.csv)，同时说明原始录音来源组尚未确认、置信度未校准。 |

## 2026-12-06 验证记录

- `pubg-team` 使用 Python 3.12.7。移除 Streamlit 后，依赖检查、35 项回归和 Vue 构建均通过。FastAPI 用 `m4_0m_center_0366.mp3` 验证了上传、36 项特征、波形与频谱和正式预测，返回 `m4`（M416），置信度为 1.0。
- 浏览器已验证换号和重新登录后丢弃旧预测，目录刷新失败时保留上次结果。目录读取和库存写入已返回独立快照。

## 2026-12-08 验证记录

- 后端 63 项回归通过。前端 lint、格式检查、类型检查和构建均通过。
- Playwright CLI 连接独立状态的 FastAPI 与 Vue。真实 `m4_0m_center_0366.mp3` 可显示特征、波形与频谱，重复识别产生两条历史。真实 `nogun_None_None_0394.mp3` 返回空武器并刷新历史。延迟放行旧账号的预测和历史响应，切换后仍只展示新账号的数据。
- 目录实测覆盖三种字段排序、授权维护、普通玩家写入 `403` 和库存关联 `409`。重启后目录保留，重新登录可读回历史。联调使用独立状态文件。

## 正式模型最终联调

2026-12-08 在本机 `pubg-team`（Python 3.12.7）使用独立状态文件验收。原项目 `data/state.json` 的 SHA-256 校验一致。复现命令见 [README](README.md#联调验证)。

| 场景 | 实测结果 |
| --- | --- |
| `m4_0m_center_0366.mp3` | 上传 215,275 字节。波形和频谱各 4,062 点，末端约为 4.049 秒、22,050 Hz。特征 `basic` 为 10 维，`basic_mfcc` 为 36 维，按对应模式与 B 单条输出逐项一致。正式模型返回 `m4`、M416（编号 2），预配玩家剩余 30 发，空库存玩家未持有。 |
| 模型配对 | 本机和交付件的模型文件及元数据逐字节相同。B 的有序列与模型 `feature_names_in_` 及元数据的 36 列一致。`verify_handoff.py` 的批量、单条和部署预测均为 `m4`，本次最大特征绝对误差 `9.5367431640625e-07`，通过脚本逐列容差校验。 |
| `nogun_None_None_0394.mp3`、`awm_0m_center_0477.mp3` | 正式模型分别返回 `nogun`、库外标签 `awm`，`weapon` 均为 `null`。历史保留两个原始标签、原文件名和空武器编号。 |
| 模拟、访客与异常 | 模拟和访客的成功结果不新增个人历史。损坏 MP3 的特征、图表及预测均返回 `422`。隔离部署只保留元数据时状态为 `pending`，正式预测返回 `501`。在隔离副本中颠倒元数据列顺序，预测返回 `422`。失败时已保存历史保持一致。 |
| 历史与身份 | 正式重复预测逐次产生不同编号，访客查询历史为 `401`，跨账号为 `403`。重启后重新登录可读回历史，旧 `audio_id` 返回 `404`。 |
| 正式评估 | 使用交付的逐条预测重新计算四组 Accuracy、Macro Precision、Macro Recall 和 Macro F1，与 `metrics.csv` 一致。四份原始混淆矩阵的计数逐格一致，每份为 38×38，并计入 878 条测试样本。Vue 展示测试集指标及交付的行归一化图片。 |

后端回归 63 项通过。前端 lint、格式检查、类型检查和构建均通过，构建内四张矩阵与交付件逐字节一致。Playwright CLI 核对两张图已渲染、四组指标及四张矩阵均可查看，并验证 390 px 宽度下表格在各自面板内滚动。延迟放行旧账号的真实预测和历史响应后，新账号仍只显示本人数据。用生产构建接入仅有元数据的隔离后端时，Vue 给出成对部署提示，已有历史和正式评估区仍可查看。

本轮闭环已覆盖玩家切换、库存重启恢复和识别后的本人库存匹配。后续取得的教师原件还明确要求射速排序及预测属性展示，均已补齐并实测。现场演示、小组交付和原始录音分组核实继续保留在 [TODO](TODO.md)。模型概率未做校准。[要求来源](doc/02-INTERFACE.md#5-a-的-python-接口) · [C 的评估记录](正式模型交接结果.md)

## A 的执行顺序

第 4、5 步的 Vue 目录和本人历史已接通。下次课堂演示按第 7、8 步复查运行环境和小组交付。目录写权限由部署者显式授权。第 1 和第 6 步已通过本机验收，换电脑或更换模型时再复核。

```mermaid
flowchart LR
    P["2 历史持久化"] --> R["3 预测与本人历史 API"] --> V["4 Vue 历史与账号切换"]
    C["5 武器目录管理与排序"] --> E["7 Vue 与 FastAPI 课堂演示"]
    V --> E
    M["1、6 交接与模型部署已验收"] --> E
    E --> D["8 文档与小组交付"]
```

| 范围 | 当前口径 |
| --- | --- |
| 已实现的历史规则 | 访客可分析和预览正式预测。只有已登录玩家的成功正式预测写入本人历史。 |
| 课程与项目规则 | [课程要求转述](doc/02-INTERFACE.md#5-a-的-python-接口)确认创建、切换玩家和库存恢复，以及识别结果匹配当前玩家库存。目录的排序、授权和删除约束见[当前 HTTP 契约](doc/03-API.md)。 |
| 全体玩家列表 | 教师要求按编号创建、选择和切换玩家，现由登录流程覆盖。原件未规定全体账号列表及可见范围，`GET /api/v2/players` 仍返回 `501`。 |

### 1. 课程录音与 B/C 交接已完成

- 本机可用 `data/Arms.xlsx`、`data/gun_sound_v2/gun_sound_train/` 和 `gun_sound_test/`。用 `m4_0m_center_0366.mp3` 作为共同验收样本。
- 模型、特征表、清单和评估来自同一批交付。换电脑时把 Excel 和指定 MP3 放在仓库约定的位置，使用 Git 中的 [正式评估产物](正式模型交接结果.md#一次性交付清单)。

### 2. `WeaponManager` 历史读取和持久化已完成

**涉及文件**　[weapon_manager.py](backend/weapon_manager.py)、`tests/`、[数据结构](doc/04-DATA_SCHEMA.md#3-历史与状态文件)。

1. `add_history()` 和 `get_history()` 沿用 `HistoryRecord` 的六个字段。将服务器本地时间写入 `recognized_at`，格式为 `YYYY-MM-DD HH:MM:SS`。保留原始文件名和模型标签。用 `get_weapon_by_label()` 查询当前目录中的武器编号，库外标签和 `nogun` 的 `weapon_id` 为 `null`。
2. 在单进程的现有 `_lock` 内分配跨玩家自增编号，按 `max(next_history_id, 已用最大编号 + 1)` 处理旧数据。历史和计数放入同一份新状态，复用 `_write_state()`。写盘成功后再替换内存状态。旧文件缺历史字段时按空记录处理，保留库存、凭据、目录及其余字段。
3. 只返回指定玩家的记录，按 `history_id` 从新到旧，返回副本。

**完成条件**　同名录音两次成功写入得到两个编号，跨账号编号连续、记录隔离。重启后能继续编号。包含并发写入、旧计数落后及写盘失败的回归，失败前后的历史、计数和库存一致。

> **提示词**　先为 `WeaponManager` 补测试，覆盖重复识别、玩家隔离、并发编号、重启及写盘失败。实现历史写入和本人查询，复用现有的 JSON 原子保存流程并验证旧状态。

### 3. 正式预测写入和本人历史 API 已完成

**涉及文件**　[backend/audio.py](backend/audio.py)、[backend/players.py](backend/players.py)、`backend/schemas.py`、`tests/api_checks.py` 和 [HTTP 契约](doc/03-API.md)。

1. 上传成功后保存 `audio_id → filename`，与临时音频在同一进程内管理。复用上传响应中的清理后名称。进程重启后旧编号失效，已写入历史的名称仍可读取。
2. 正式预测在开始本次请求时确认 Cookie 对应的玩家，并绑定此次写入身份。预测成功且有标签时，只有有效会话才写历史。保留 `{prediction, weapon}` 结构及访客预览。模拟、无效编号、缺模型和预测失败均不写入。历史写盘失败由统一错误处理返回 `500`。
3. `GET /api/v2/players/{player_id}/history` 复用 `OwnedPlayer` 并返回六字段记录。未登录返回 `401`，访问其他玩家返回 `403`，本人无记录返回 `{"data": []}`。`capabilities.history` 为 `available`。

**完成条件**　同一 `audio_id` 的两次成功请求写入两条历史，名称与上传响应相同。覆盖 `m4`、`nogun`、库外标签、访客、写盘失败和预测错误。已有成功响应及错误码保持兼容。

> **复验**　用隔离状态测试重复预测、本人访问、失败零写入和重启恢复。

### 4. Vue 本人历史与账号切换已完成

**涉及文件**　[App.vue](frontend/src/App.vue)、[AudioWorkspace.vue](frontend/src/AudioWorkspace.vue)、[api.ts](frontend/src/api.ts)、[HistoryPanel.vue](frontend/src/HistoryPanel.vue) 和 `types.ts`。

1. 登录或恢复会话时查询本人历史，显示时间、文件名、原始标签和可查到的武器信息，处理加载、空列表和失败状态。复用现有的 `HistoryRecord` 类型。历史中仍可展示已下架武器的原编号。
2. 当前账号的正式预测成功后刷新历史，`nogun` 和库外标签也要刷新。复用 `App.vue` 的会话代次及 [useRequestState.ts](frontend/src/useRequestState.ts) 的请求守护，换号、退出或登录失效时清空历史并丢弃过期响应。预测与库存沿用现有联动。
3. 沿用 [PredictionSummary.vue](frontend/src/PredictionSummary.vue) 对 `nogun`、库外标签、已持有、未持有和零弹药的展示。

**完成条件**　用 Playwright CLI 验证登录、预测后刷新、账号切换、退出和重载。人为延迟旧账号的预测或历史请求，确认新账号仅显示自己的结果。模拟和错误分支不增加历史。

> **提示词**　接入本人历史 API，复用已有类型、请求封装和调试总线。通过 Playwright CLI 校验两个账号和旧请求晚到场景，保留正式和模拟预测原有行为。

### 5. 武器目录新增、修改、删除和排序已完成

**涉及文件**　[weapon_manager.py](backend/weapon_manager.py)、[目录回归](tests/catalog_checks.py)、`backend/weapons.py`、`backend/schemas.py`、[WeaponCatalog.vue](frontend/src/WeaponCatalog.vue) 和 `tests/api_checks.py`。

1. 目录公开读取，写入依赖有效登录和部署者设置的 `PUBG_CATALOG_ADMIN_IDS`。服务启动时只接受已存在的编号，默认名单为空。库存仍引用的条目（含零弹药）返回 `409`。[HTTP 契约](doc/03-API.md)
2. **管理层已完成。** 合法目录从 `data/state.json` 恢复，旧空目录或非法目录回读 `Arms.xlsx`。`weapons_initialized` 标记明确保存过的空目录。目录写入复用库存写入的锁和原子保存，库存含该编号时禁止删除，零弹药也算持有。删除后保留历史和标签映射，映射找不到已删除条目时返回 `None`。编号 `1–6` 保留，新编号不能与现有目录或标签、库存和历史引用冲突。
3. **HTTP 已接通。** `POST /weapons`、`PATCH /weapons/{weapon_id}` 和 `DELETE /weapons/{weapon_id}` 复用管理层。`GET /weapons` 支持编号、名称和伤害升降序，伤害空值始终在末尾，并列按编号升序。
4. Vue 实现目录新增、编辑、删除及结果反馈，成功后刷新目录和库存可选项。正式预测仍用原始标签查当前目录。

**完成条件**　新增、编辑、删除、排序经重启后结果一致。重复或不存在的编号、空名称、越界值和关联库存按约定处理。旧状态、既有历史和标签查库仍可使用。

> **提示词**　按 HTTP 契约接入 Vue 目录表单和排序，验证授权账号、库存约束和重启恢复。

### 6. C 的模型部署与同文件核验已完成

换电脑、更新模型或调整提取器版本时，按 [部署说明](README.md#部署正式模型)复验。当前正式模型已经配套，本轮 A 的任务可直接使用。

```powershell
conda run -n pubg-team python --version
conda run -n pubg-team python verify_handoff.py
```

核对版本为 Python 3.12.7，核验输出三条预测路径均为 `m4`。同一录音上传后，`/api/v2/status` 的 `prediction` 应为 `available`，正式预测应返回同一原始标签、模型名和置信度。缺半套产物返回 `501`，摘要或提取器不匹配时返回 `422`。需要重提或重训时，走 [C 的复现流程](正式模型交接结果.md#复现命令)。

### 7. 跑全量回归和课堂演示

```powershell
conda run -n pubg-team python -m unittest discover -s tests -p '*_checks.py' -v
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run format:check
npm.cmd --prefix frontend run build
```

按 [README](README.md#日常启动)启动 FastAPI 和 Vue，用独立测试状态演示，避免本机旧库存和历史影响预期。用 Playwright CLI 在 Vue 上传同一段录音，核对两张图和正式预测结果。

| 场景 | 验收标准 |
| --- | --- |
| 两个账号与库存 | 新测试状态中，`20260001` 有三类、共 85 发，M416 余 30 发。`20260002` 初始为空。验证新增、设为零、重启、移除和换号。 |
| 同一 MP3 的完整流程 | 上传、波形、频谱、特征、正式预测、库存和历史都对应同一文件。已验收样本返回 `m4` 和 M416。 |
| 历史与重启 | 同一账号重复识别新增两条历史。另一个账号读不到这些记录，重启后重新登录能读回历史，旧 `audio_id` 已失效。 |
| 异常与目录 | 模拟、损坏音频和缺模型不增加历史。`nogun` 和库外标签保留原始值，武器编号为 `null`。目录增删改和排序在重启后符合约定。 |

**完成条件**　记录实际的测试总数、浏览器操作、预测结果和异常结果。替身分支和真实录音分别记录。

> **提示词**　启动 Vue 和 FastAPI，用 Playwright CLI 验收双账号、真实 MP3 分析与正式预测、历史权限和重启、目录写入排序与异常。记录结果并保护原有本地演示状态。

### 8. 更新文档并完成小组交付

1. 按实际实现同步 [接口契约](doc/03-API.md)、[数据结构](doc/04-DATA_SCHEMA.md)、README 和入门指南中的历史、目录和课堂验收说明。
2. 写清其他组员的启动、模型取用、异常提示和课堂演示顺序。Git 交付已提交的评估与正式模型对，本地玩家状态和课程原始录音按组内约定交接。
3. 在 [项目 TODO](TODO.md) 勾选通过验收的功能，保留未完成项，每个功能分开提交。

**完成条件**　另一位组员能按文档启动项目，从登录到真实录音识别、历史与目录验收完整走一遍。

> **提示词**　按真实通过的回归和演示证据更新启动、协作、HTTP 和数据结构说明，纠正旧占位状态，检查链接并更新项目 TODO。
