# A部分_最新项目教学导读

**阅读对象**　负责管理系统、前端与整体联调的成员 A（潘大人），以及接手逐步教学和答辩辅导的 GPT。  
**核对日期**　2026-12-08。业务源码基准为本地 `main` 的 `5a353c8`（补齐武器历史持久化与查询）。本文的功能进度和实测数据对应当时的快照，源码路径和复现命令按现行目录列出。文件路径均相对于 `PUBG_Weapon_System/`。数据示例注明来自课程文件、本轮实测或单独构造的测试。

**课程场景**　使用 PUBG 游戏录音做声音分类，并将预测标签与虚拟武器目录、当前玩家的虚拟库存关联。

| 想先回答的问题 | 对应章节 |
| --- | --- |
| 项目怎么搭、老师要求哪些功能、实际做到哪里？ | 第 1–3 节 |
| 数据有哪些字段，A 的后端和 Vue 如何组织？ | 第 4–6 节 |
| 接口如何交接，每个操作实际调用哪些文件和函数？ | 第 7–8 节 |
| 如何照着运行、验证并准备答辩？ | 第 9–10 节 |

**先记住课堂演示的边界**　玩家账号、自己的库存、上传和分析、正式模型推理及识别查库均已接通。模拟预测固定返回 `m4`。最新提交补齐识别历史管理层，正式预测写入、本人历史 HTTP 查询和网页历史面板仍待接入。教师要求的证据见第 2 节，实测和既有验收的范围见第 9 节。

## 1. 项目整体架构

项目处理 PUBG 课程游戏录音与虚拟玩家、虚拟装备库存。课堂演示通过 Vue 页面完成，浏览器向同一个 `/api/v2` 命名空间发请求。在开发和本地预览中，Vite 把这些请求转发至 `http://127.0.0.1:8000`。FastAPI 调用 A 的管理模块、B 的音频模块和 C 的预测模块，把结构化 JSON 返回浏览器。

```mermaid
flowchart LR
    Browser[浏览器中的 Vue 页面] -->|相对路径 /api/v2| Proxy[Vite 代理]
    Proxy --> API[FastAPI]
    API --> Manager[A 的 WeaponManager]
    Manager --> Excel[课程 Arms.xlsx]
    Manager --> Labels[config/label_map.json]
    Manager --> State[data/state.json]
    API --> Upload[进程内会话与临时 MP3 目录]
    API --> B[B 的音频处理]
    API --> C[C 的正式预测或固定模拟]
    C -->|正式预测调用同一提取器| B
    C --> Pair[models 下的交付模型与元数据]
    API -.图表坐标.-> Browser
```

| 层次 | 当前技术与数据 |
| --- | --- |
| 前端 | Vue 3、TypeScript、Vite 7、Element Plus、ECharts 6。依赖以 `frontend/package-lock.json` 为准，源码通过 `vue-tsc`、ESLint 和 Prettier 检查。当前是单页直接挂载，页面状态由 Vue 响应式能力与 `useRequestState.ts` 管理。 |
| HTTP | 项目 API 版本 `2.0`，FastAPI 包版本由 `requirements.txt` 约束为 `>=0.115.12,<1`。Uvicorn 提供 ASGI 服务，Pydantic v2 校验请求和响应模型，`python-multipart` 处理音频表单。 |
| 管理和存储 | Python 3.12.7 的 `pubg-team` Conda 环境。`openpyxl` 读取课程 Excel，JSON 文件保存玩家、库存、凭据及历史数据。会话和上传的临时文件随服务进程管理。浏览器通过 Cookie 标识会话。 |
| 音频 | SoundFile 读取游戏录音，NumPy 计算基础数字特征及波形、频谱数据，librosa 计算 MFCC，Matplotlib 提供离线绘图。网页把坐标交给 ECharts 渲染。 |
| 模型 | pandas 处理表数据，scikit-learn 训练 KNN 与随机森林，joblib 存取模型。演示正式模型为 `KNN_basic_mfcc`，元数据规定特征模式和输入列顺序。 |
| 验证 | Python `unittest`、FastAPI `TestClient`（httpx），前端配置提供 lint、格式检查、类型检查和构建。课堂浏览器手工验收和仓库已有的浏览器验证记录另见第 9 节。 |

### 1.1 A、B、C 的职责与交接

| 成员 | 负责范围 | 给其他成员的交付 |
| --- | --- | --- |
| A（潘大人） | `frontend/`、`backend/`、`config/label_map.json`。负责目录和库存、玩家注册登录与会话、后端路由、网页交互、标签到虚拟装备目录的映射、历史及整体验收。 | 把上传的 MP3 转成本进程可读路径交给 B、C。把算法返回的坐标、特征或原始标签转换为网页所需的 HTTP 响应，并按当前玩家上下文显示库存。 |
| B | `algorithms/audio_features.py`、`algorithms/batch_extract.py`、`algorithms/plot_feature_distributions.py` 所代表的音频读取、图表、单条与批量特征工作。 | A 使用波形和频谱坐标、特征字典。C 使用同一 `extract_features()`、训练／测试特征表和提取清单。 |
| C | `algorithms/train.py`、`algorithms/predict.py` 及正式模型核验、评估产物。 | A 调用 `predict_mp3(path)` 做真实分类，可调用 `mock_prediction()` 调试界面。部署时成对复制模型与特征元数据。C 保留课程原始标签，A 负责标签与目录展示的关联。 |

### 1.2 当前目录与逐文件职责

下图按现行目录归档位置展示快照涉及的文件，文件职责按当时的快照说明。树中省略逐条录音、依赖包和缓存，评估目录中同构的报表按文件名模式合并。

```text
PUBG_Weapon_System/
├── .gitattributes                     保留重提特征 CSV 原始字节，前端文本统一 LF
├── .gitignore                         忽略本地课程数据、内部指引、运行存档与工具生成内容
├── README.md                          项目入口、安装启动、演示账号、测试与交接索引
├── TODO.md                            小组任务状态，历史父项尚未完成
├── environment.yml                    pubg-team、Python 3.12.7 与 pip 依赖入口
├── requirements.txt                   音频、模型、Excel、HTTP 和回归依赖
├── algorithms/
│   ├── audio_features.py              单段音频解码、图表、基础特征和 MFCC
│   ├── batch_extract.py               从训练／测试 MP3 批量导出特征、错误 CSV 和提取清单
│   ├── plot_feature_distributions.py   读训练特征表，绘制比较类别的箱线图
│   ├── train.py                       校验数据来源、交叉验证、训练、导出评估和模型
│   └── predict.py                     加载并校验模型对、单 MP3 预测、固定模拟
├── scripts/
│   └── verify_handoff.py              临时部署模型，对照批量特征、单条特征和推理结果
├── backend/
│   ├── __init__.py                    Python 包标记
│   ├── main.py                        应用工厂、生命周期、路由装配、状态能力
│   ├── audio.py                       上传、图表、特征、模拟与正式预测路由
│   ├── players.py                     注册登录、会话鉴权、本人库存、历史路由占位
│   ├── weapons.py                     目录列表／详情，创建／修改／删除占位
│   ├── weapon_manager.py              业务实体、Excel／标签读取、玩家、库存、JSON、历史
│   ├── schemas.py                     Pydantic 请求／响应和统一字段约束
│   └── errors.py                      ApiError 和框架异常转换
├── frontend/
│   ├── index.html                     Vue 挂载容器及模块入口
│   ├── package.json                   npm 脚本、依赖、Node 支持范围
│   ├── package-lock.json              npm 锁定版本
│   ├── vite.config.ts                 Vue 插件与开发／预览的 API 代理
│   ├── tsconfig.json                  TypeScript 类型检查设置
│   ├── eslint.config.mjs              脚本、TypeScript 和 Vue lint 配置
│   ├── .prettierrc.json               格式化配置
│   ├── .prettierignore                格式化忽略项
│   └── src/
│       ├── main.ts                    Vue 挂载、样式与调试日志接线
│       ├── App.vue                    页面布局、会话和库存代次、预测汇总、系统状态与目录
│       ├── PlayerAccess.vue           注册、登录、退出动作及演示账号提示
│       ├── PlayerInventory.vue        本人库存、弹药总数、添加／更新／移除
│       ├── AudioWorkspace.vue         文件选择、上传、特征、图表和预测请求
│       ├── PredictionSummary.vue      模拟／正式结果、标签、虚拟武器详情与库存匹配
│       ├── AudioChart.vue             把坐标挂接到 ECharts，处理图表生命周期
│       ├── api.ts                     Fetch 封装、API 方法和 HTTP 错误
│       ├── types.ts                   玩家、库存、武器、音频、预测等 TypeScript 类型
│       ├── useRequestState.ts         加载、失败、结果和过期响应保护
│       ├── debug.ts                   pubg:api-debug 开发环境请求事件及控制台监听
│       └── style.css                  全局样式、布局、表格与窄屏显示
├── config/
│   └── label_map.json                 原始模型标签到整数目录编号的映射
├── data/
│   ├── .gitkeep                       保留目录
│   ├── Arms.xlsx                      本地课程虚拟武器目录源表
│   ├── train_selected_features.csv    本地教师训练特征与标签
│   ├── test_selected_features.csv     本地教师测试特征与标签
│   ├── state.json                     本地运行状态
│   └── gun_sound_v2/
│       ├── gun_sound_train/           实测目录含 1,317 条课程 MP3
│       └── gun_sound_test/            实测目录含 878 条课程 MP3
├── models/
│   ├── .gitkeep                       保留目录
│   ├── best_model.joblib              本机部署的正式模型
│   └── feature_columns.json           对应模型的特征顺序、签名和来源
├── doc/
│   ├── 01-入门指南.md                 启动、角色上手、演示和排错
│   ├── 02-INTERFACE.md               A/B/C 分工、Python 接口、课程要求转述和验收
│   ├── 03-API.md                     HTTP 路由、状态、请求响应和异常
│   ├── 04-DATA_SCHEMA.md             课程标签和管理、HTTP 数据结构
│   ├── 05-项目文件说明.md             组内文件导航
│   ├── A_TODO.md                      A 验收和后续计划
│   ├── C_HANDOFF.md                   基线与正式模型的训练、部署及预测契约
│   ├── 正式模型交接结果.md             固定训练快照、指标、样本结果及复核方法
│   └── 音频模块说明.md                 B 的特征、批量表和图表说明
├── tests/
│   ├── api_checks.py                  HTTP、会话、库存、目录快照及历史管理层回归
│   ├── batch_checks.py                提取器指纹、清单与失败重跑检查
│   ├── c_model_checks.py              预测、模型配对、输入验证和错误处理
│   ├── interface_checks.py            模拟契约、B 特征／绘图／坐标、查库映射
│   └── training_checks.py             训练数据划分、清单摘要和标签校验
└── outputs/
    ├── audio_audit.json                课程音频数据审计
    ├── environment.txt                交付时实际依赖版本
    ├── extraction.log                 批量提取的交付日志
    ├── formal_training.log            正式训练记录
    ├── handoff_verification.log       交接复核记录
    ├── regression.log                 原交付批次的测试记录
    ├── features/
    │   ├── feature_config.json        本批特征组、提取器及两份表的摘要
    │   └── {train,test}_basic_mfcc{,.errors}.csv  训练／测试特征表与失败表
    ├── figures/.gitkeep               通用报告图目录的占位文件
    ├── course_baseline/               教师 CSV 基线，KNN_basic 与 RandomForest_basic
    └── formal/                        自提特征的正式评估，KNN／RandomForest × basic／basic_mfcc
```

`outputs/course_baseline/` 和 `outputs/formal/` 均有 `metrics.csv`（实验指标）、`cv_folds.csv`（验证折）、`data_audit.json`（数据审计），以及每种实验的 `*_cv.csv`（网格验证）、`*_per_class.csv`（逐类指标）、`*_predictions.csv`（逐条测试预测）、`*_confusion.csv`（原始混淆计数）、`*_top_confusions.json`（主要混淆）。各有 `figures/*_confusion.png` 和 `models/{best_model.joblib,feature_columns.json}`。正式目录另有 `handoff_verification.json`。两组已交付评估和模型产物，以及 `outputs/features/` 本批指定产物，实际已被 Git 跟踪。

本机另有 `.git/`、`.ruff_cache/`、Python `__pycache__/` 目录，以及 `frontend/node_modules/` 和 `frontend/dist/`。课程 Excel、教师 CSV、课程录音、`data/state.json` 和根 `models/` 中的实际部署文件通过 `.gitignore` 排除。克隆 Git 之后仍需准备本地课程数据和正式模型部署。

## 2. 教师原始要求

仓库和 Git 可达历史中可以核实课程数据及组内转述。本次在仓库内未找到作业原文 PDF、Word、幻灯片或独立评分表。下面的页码来自 `doc/02-INTERFACE.md`，初始提交的 `INTERFACE.md` 提供历史字段的另一处转述，具体分值和完整高分清单待核对教师原件。

### 2.1 教师材料与项目用途

| 材料 | 原始用途与当前用法 |
| --- | --- |
| `data/Arms.xlsx` | 课程虚拟武器目录，本机表有 `Sheet1` 和 6 条记录。现有后端读取活动工作表的前三列 `Number`、`Name`、`Damage`。A 用 `Number` 查目录、维护库存关联和连接 C 的标签。附加列 `FiringMode`、`弹夹容量`、`弹夹数量`、`枪内剩余子弹数量` 均未读入。当前 `fire_rate` 为空，玩家弹药来自其库存状态。 |
| `data/train_selected_features.csv` | 老师给的训练特征和 `weapon` 分类标签。现场文件为 1,317 条，含 10 个声学特征、`weapon`、`distance_m`、`distance_label`、`direction`。C 用它复现课程基线。 |
| `data/test_selected_features.csv` | 老师给的测试特征和标签，878 条，列结构同训练表。C 完成模型选择之后，使用该测试表报告课程基线。 |
| 课程 MP3 数据（本机解压为 `data/gun_sound_v2/`） | B 按课程训练／测试划分重新提取特征，C 用同批特征训练可处理网页上传 MP3 的正式模型。A 从测试录音中选择演示文件并在浏览器上传。 |
| 历史版本中标注的教师依赖清单 | Git 初始提交 `3cb8b89:requirements.txt` 将 `numpy`、`pandas`、`scikit-learn`、`librosa`、`tqdm`、`soundfile`、`matplotlib`、`seaborn` 标为教师依赖。当前同名文件是小组扩展并固定正式交付版本后的依赖清单。 |
| 作业说明及评分表 | `doc/02-INTERFACE.md` 引用了作业第 2、4 页。原文件及确切文件名本次无法核实。 |

### 2.2 A 的课程功能与演示

| 证据 | 要求及目前如何答辩 |
| --- | --- |
| 作业第 2 页，见 `doc/02-INTERFACE.md` 第 5 节 | 创建、选择和切换玩家，从目录给本人添加和移除持有项，记录剩余弹药，服务重启后恢复。现有实现用注册、登录、退出后登录另一账号演示切换，库存与账号隔离。 |
| 作业第 4 页，见同节 | 识别结果与**当前玩家**库存匹配。使用同一 `m4` 识别结果对比有库存和无库存的账号，说明识别结果、目录数据和玩家库存如何在界面组合。零弹药时仍持有。 |
| 初始提交 `3cb8b89:INTERFACE.md` 历史规范的课程要求转述 | 历史保留账号、音频文件名、预测类别和识别时间。当前管理层可记录这些字段，课堂 Vue→HTTP→历史端到端仍待接。`history_id` 和 `weapon_id` 是项目数据契约中的关联字段。 |

武器总目录的增改删、排序与重启恢复列在小组 TODO。`doc/A_TODO.md` 明确把排序字段和方向、编辑身份、删除对库存的影响、是否要全体玩家列表列为待核对教师原文事项。答辩时可以说明管理需求和设计备选，教师未确认的规则避免表述成硬性评分项。

### 2.3 可以展示的拓展与评分证据

| 类型 | 可展示或可讨论的内容 |
| --- | --- |
| 已有的 A 工程实现 | Cookie 会话和本人访问控制、双账号演示、库存原子持久化、错误响应、浏览器换号时作废旧响应，以及同一段 MP3 的波形、频谱、特征和正式预测联动。可逐项用源码和演示证明，具体加分依据待核对。 |
| 已有的 B/C 技术扩展 | `basic_mfcc` 的 36 列特征、与 10 列 `basic` 的比较、KNN 与随机森林四组对照、训练集内选参、正式交付配对和同文件核验。A 可以讲清接入和结果展示，算法实现与训练评估由 B、C 讲解。 |
| 仅存在于讨论或任务中的项目 | 本人历史页面、目录写入和排序、网页直接选样例。`doc/02-INTERFACE.md` 写的是老师要求或有共同演示需求时再加网页样例列表。当前演示从本机选 MP3。 |

## 3. 当前开发进度

| 进度 | 功能 | 现状和课堂验证方式 |
| --- | --- | --- |
| 已实现，真实业务动作 | 玩家注册、登录、恢复会话、退出、切换账号 | API 自动分配玩家编号，登录生成会话 Cookie。退出再登录另一个账号可查看该账号资料和库存。服务重启时会话失效，保存的账号和库存可以用重新登录验证。 |
| 已实现，真实业务动作 | 本人库存列表、添加、更新弹药、移除和恢复 | `PUT` 设置绝对弹药数，`DELETE` 移除持有项，JSON 写盘。成员身份约束校验访问者，未登录 `401`，有效会话访问别人的玩家资源 `403`。 |
| 已实现，真实数据读取 | 虚拟武器目录列表和详情 | `WeaponManager` 读取 Excel，`GET /weapons` 和 `GET /weapons/{weapon_id}` 可读。列表当前沿装载顺序返回，尚无明确排序策略。 |
| 已实现，真实音频分析 | 上传、波形、频谱、基础及 MFCC 特征 | 上传后的文件经 UUID 找回。B 从真实 MP3 解码计算，ECharts 渲染坐标。上传接受成功和解码成功是两个阶段。 |
| 已实现，明确模拟 | `POST /predictions/mock` | 无需音频输入，恒定返回 `m4`、`mock`、空置信度。按真实标签配置查虚拟目录，前端可以依据真实账号和库存演示是否持有。 |
| 已实现，真实分类 | `POST /predictions` | 按上传 UUID 找 MP3，C 校验部署模型和元数据并调用 B 提取特征。正式模型已交付，使用匹配环境和文件可实际返回预测。缺模型 `501`，校验或预测失败 `422`。 |
| 部分实现，管理层已完成 | 识别历史 | `WeaponManager.add_history()` 和 `get_history()` 已实现六字段记录、全局编号、持久化、按玩家筛选倒序返回和回归测试。上传路由尚未保存 UUID 到原文件名索引，正式预测路由尚未调用 `add_history()`，本人查询路由仍返回 `501`，Vue 只有历史类型和能力状态。 |
| 尚未实现，HTTP 占位 | 武器目录新建、修改、删除、排序与目录编辑结果恢复 | 三条写操作 API 返回 `501`，网页只有目录表和库存选择，没有目录管理表单。`state.json` 可出现 `weapons` 快照，启动时实际目录来自 Excel。 |
| 尚未实现，HTTP 占位 | 全体玩家列表 | `GET /players` 返回 `501`。玩家创建、当前会话查询、本人详情和库存独立可用。 |
| 尚待验收 | 课堂全流程与组内文档同步 | 既有仓库记录覆盖选定样本和若干浏览器场景。历史与目录管理的全闭环仍列待办。 |

### 3.1 文档与源码出入

| 文档位置 | 核对后的口径 |
| --- | --- |
| `doc/A_TODO.md` 第 2 步及 `doc/02-INTERFACE.md` 第 5 节 | 旧文把 `WeaponManager.add_history()`、`get_history()` 当作待接占位。`5a353c8` 已实现这两个管理层方法，并在 `TODO.md` 勾选子项和新增回归。 |
| `README.md`、`doc/01-入门指南.md`、`doc/02-INTERFACE.md`、`doc/03-API.md` | 这些文档中“历史待接”用于 HTTP 和 Vue 时仍成立。至今 `history: pending`；`GET /players/{player_id}/history` 返回 `501`。正式预测后自动写入仍属计划。 |
| `doc/04-DATA_SCHEMA.md` 历史规则 | “成功正式预测在关联玩家后保存原始标签”“同一 MP3 每次识别分别获得编号”是期望工作流。当前仅直接调用管理层方法才触发历史记录和编号，网页实际识别不触发写入。 |
| `doc/04-DATA_SCHEMA.md` 标签配置 | 文档描述 `config/label_map.json` 中的 `label_map`。源码直接将整个 JSON 对象作为映射读取，其根对象直接出现 `"m4": 2` 等键值。 |
| `doc/05-项目文件说明.md` | `state.json` 的历史状态已用于 `WeaponManager` 业务层；继续将其理解为 HTTP 尚未接入即可。该文档的目录导航未列全五个测试文件和最新产物，完整路径见第 1 节。 |
| `doc/音频模块说明.md` 环境和脚本示例 | `D:\PUBG\...\.venv`、Python 3.11.9、旧依赖版本和旧测试数来自早期 B 工作机。现行环境为 `pubg-team`、Python 3.12.7；批量脚本接收 `--audio-root`、`--output`、`--feature-set`。当前仓库交付的是 `*_basic_mfcc.csv`；旧文还引用未随本次源码快照提供的 `*_basic.csv`、特征分布 PNG。 |
| 初始提交 README、老任务记录 | Streamlit 属历史版本，`9296e7d` 已移除入口和依赖。现行启动从 `backend/main.py` 和 `frontend/src/main.ts` 进入。 |

答辩时先说明 A 已完成玩家、库存、音频和正式预测的接口与页面联调，然后交代识别历史做到管理层持久化，后续还要把预测、本人 HTTP 查询和历史展示连起来。

## 4. 核心数据结构

### 游戏目录、玩家与库存

`backend/weapon_manager.py` 定义领域对象和内部历史类型。`backend/schemas.py` 用 Pydantic 的 `WeaponData`、`PlayerData` 输出 JSON，二者都用 `ConfigDict(from_attributes=True)` 从数据类实例的属性读取字段。

~~~python
@dataclass
class Weapon:
    weapon_id: int
    weapon_name: str
    damage: int | None
    category: str | None = None
    fire_rate: float | None = None


@dataclass
class Player:
    player_id: str
    nickname: str
    inventory: dict[int, int] = field(default_factory=dict)


class HistoryRecord(TypedDict):
    history_id: int
    player_id: str
    audio_file: str
    dataset_label: str
    weapon_id: int | None
    recognized_at: str
~~~

- `weapon_id` 是 Excel 的整数 `Number`。武器目录、玩家库存和识别结果使用这一编号关联。
- `player_id` 是字符串，格式校验为 `^2026[0-9]{4}$`，真实分配用 `f"2026{self._next_player_seq:04d}"`。序号从 1 开始，后端加载状态时比较 JSON 计数与已分配编号末四位的最大值加一。分配在锁内完成，超过 9999 触发 `OverflowError`，HTTP 返回 `409 PLAYER_ID_EXHAUSTED`。
- `inventory` 的键在 Python 是整数，在 JSON 和 TypeScript 对象里是字符串。Python `{2: 30}` 等价于 JSON `{"2": 30}`。值为 0 表示仍持有，删除键才表示未持有。PUT 设置绝对数量。前端和 Pydantic 限制为非负安全整数，最大 `9007199254740991`。管理器内部另查真实 `int` 和非负性。
- `field(default_factory=dict)` 为每位新玩家创建独立字典。`get_player()` 返回 `replace(player, inventory=player.inventory.copy())`，修改获取的快照不会改动管理器。
- `player_credentials` 单独按玩家编号保存凭据。`token_hex(16)` 生成每位玩家独立的盐，`pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), 600_000)` 计算摘要，`compare_digest` 校验。公开 Player JSON 只含编号、昵称和库存。

### Excel 与模型标签

本机 `data/Arms.xlsx` 的活动工作表是 `Sheet1`，有效范围 `A1:G7`。表头顺序为 `Number`、`Name`、`Damage`、`FiringMode`、`弹夹容量`、`弹夹数量`、`枪内剩余子弹数量`。`_load_catalog()` 用 openpyxl 从第 2 行取前三列，其余列交给 `*_` 忽略。`category` 由 `COURSE_CATEGORIES[(编号, 名称)]` 补齐，`fire_rate` 默认为 `None`。下表的伤害是游戏课程表中的属性。

| 原始标签 | 武器 ID | Excel 名称 | Excel Damage | 代码补充类别 |
| --- | ---: | --- | ---: | --- |
| `m249` | 1 | M249 | 40 | 轻机枪 |
| `m4` | 2 | M416 | 40 | 突击步枪 |
| `m16` | 3 | M16A4 | 40 | 突击步枪 |
| `aug` | 4 | AUG | 41 | 突击步枪 |
| `ak` | 5 | AKM | 47 | 突击步枪 |
| `kar` | 6 | 98K | 79 | 栓动狙击步枪 |

`config/label_map.json` 的根是扁平 JSON 对象。真实内容如下。

~~~json
{
  "m249": 1,
  "m4": 2,
  "m16": 3,
  "aug": 4,
  "ak": 5,
  "kar": 6
}
~~~

`get_weapon_by_label(label)` 先查整数映射，再查当前目录。`dbs` 等库外预测仍是有效原始标签，其 `weapon` 为 `null`。`nogun` 也是有效类别，Vue 会提示“未识别到枪声”。没有 Excel 时，已有标签映射也可能查不到对应条目。

正式训练的 `algorithms/train.py:COURSE_LABELS` 要求训练集和测试集均包含下列 38 类。六个目录标签只是 A 的界面查库映射；其余类别仍参与训练和评估。

~~~text
ak, aug, awm, dbs, deagle, dp, g36c, gro, k2, kar, m16, m24, m249,
m4, mini, mk, nogun, p18c, p1911, p90, p92, pp, pump, qbu, qbz, r1895,
r45, s12k, scar, sks, slr, tomy, ump, uzi, vec, verl, vss, win
~~~

### 状态 JSON、历史和临时编号

以下节选自本机 `data/state.json`，省略凭据和其余武器条目。两个原始演示账号的演示密码均为 `666666`。

~~~json
{
  "next_player_seq": 3,
  "players": {
    "20260001": {
      "player_id": "20260001",
      "nickname": "配备库存玩家",
      "inventory": {"1": 50, "2": 30, "6": 5}
    },
    "20260002": {
      "player_id": "20260002",
      "nickname": "空库存玩家",
      "inventory": {}
    }
  },
  "next_history_id": 1,
  "history": [],
  "weapons": {
    "2": {
      "weapon_id": 2,
      "weapon_name": "M416",
      "damage": 40,
      "category": "突击步枪",
      "fire_rate": null
    }
  }
}
~~~

`players` 以玩家 ID 为外层对象键。反序列化用这个键创建 `Player`，并执行 `int(key)` 恢复库存键。`player_credentials` 以玩家 ID 映射 `{"salt": "...", "digest": "..."}`。`weapons` 为首次 `_commit_players()` 写入的目录快照，已有字段会保留。运行时目录从 Excel 加载。已有状态优先于演示预配。首次启动缺少预配所需的目录条目时，只在内存准备有条件载入的初始库存。之后若创建账号或修改库存，仍可能将当前状态写盘。

历史 ID 跨玩家全局递增。`add_history()` 取 `max(next_history_id, 已有最大 ID + 1)`，同名音频多次写入每次都有编号。`get_history(player_id)` 按玩家筛选并按编号降序返回记录副本。时间来自服务进程本地时间，格式为 `%Y-%m-%d %H:%M:%S`。下例取自 `tests/api_checks.py` 中 `add_history("20260001", "same.mp3", "m4")` 的字段与取值，时间为示例。本机实际历史为空。

~~~json
{
  "history_id": 1,
  "player_id": "20260001",
  "audio_file": "same.mp3",
  "dataset_label": "m4",
  "weapon_id": 2,
  "recognized_at": "2026-12-08 10:00:00"
}
~~~

`audio_id` 是每次上传分配的 UUID v4，用于命名进程临时目录内的文件。返回的 `filename` 是清理过的原始文件名。服务端当前没有保存 `audio_id → filename` 的映射。

## 5. 后端实现

### 应用装配和生命周期

`backend/main.py` 的 `app = create_app()` 是 Uvicorn 导入的 ASGI 对象。工厂显式接收 `project_dir: Path = PROJECT_DIR`，方便测试使用临时数据目录。应用把 `backend/audio.py`、`backend/weapons.py`、`backend/players.py` 装到 `/api/v2` 主路由，并注册 `backend/errors.py` 的统一错误处理器。测试另行替换 `predict.ROOT`，因为 C 通过自己的模块根路径定位模型。

~~~python
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    manager = WeaponManager(app.state.project_dir)
    manager.initialize_data()
    app.state.weapon_manager = manager
    app.state.sessions = {}
    with TemporaryDirectory(prefix="pubg-audio-") as upload_dir:
        app.state.upload_dir = Path(upload_dir)
        yield
~~~

`state.weapon_manager` 是当前运行进程的管理器，`state.sessions` 是会话令牌到玩家 ID 的内存字典，`state.upload_dir` 是正常退出时清理的音频临时目录。会话与上传 ID 在进程重启后失效，账号和库存仍从文件恢复。`system_status()` 每次调用 C 的 `is_prediction_available()` 检查正式模型，`weapon_management` 和 `history` 固定为 `pending`。

| 函数 | 参数 / 返回值 | 职责 |
| --- | --- | --- |
| `WeaponManager(project_dir)`、`_load_catalog(path)` | 根目录或 Excel 路径 / 实例或 `None` | 读取标签，建立内存目录和锁。 |
| `initialize_data()`、`load_data()`、`save_data()` | 无 / `None` | 首启预配或加载已有状态。显式保存复用玩家状态提交。 |
| `list_weapons()`、`get_weapon(weapon_id)`、`get_weapon_by_label(label)` | 无、整数编号或原始标签 / `list[Weapon]` 或可空 `Weapon` | 目录按插入顺序返回快照，按编号或标签查找单个快照。 |
| `register_player(nickname, password)`、`add_player(nickname)` | 昵称和密码，或仅昵称 / `Player` | 都调用 `_create_player()`。前者用于 HTTP 注册并生成凭据，后者是无凭据的 Python 入口。 |
| `authenticate_player(player_id, password)`、`get_player(player_id)` | 玩家编号，登录时附密码 / 可空 `Player` | 验证凭据或读取玩家快照。 |
| `get_inventory(player_id)`、`set_inventory(player_id, weapon_id, ammo)`、`remove_inventory(player_id, weapon_id)` | 玩家编号、武器编号、新数量 / `dict[int, int]` | 读库存，或返回本次提交后的库存副本。 |
| `add_history(player_id, audio_file, dataset_label)`、`get_history(player_id)` | 玩家、原始文件名、标签，或仅玩家 / `HistoryRecord` 或列表 | 在 Python 层实现历史写盘和查询，HTTP 尚无调用者。 |
| `backend/players.py` 的 `current_player(request)`、`owned_player(player_id, player)`、`known_weapon(request, weapon_id)` | Cookie、路径参数 / `Player` 或整数 | 通过 FastAPI `Depends` 校验登录、本人资源和已知武器编号。 |
| `backend/audio.py` 的 `locate_audio(request, audio_id)`、`prediction_response(result, manager)` | UUID 或 C 的结果与管理器 / `Path` 或 `Success[PredictionResponse]` | 定位临时音频，或按原始标签补目录对象并组装结果。 |
| `backend/errors.py` 的 `error_response()`、`register_error_handlers(app)` | HTTP 状态、错误信息或 FastAPI 实例 / `JSONResponse` 或 `None` | 处理框架 HTTP 异常、请求参数异常和非预期异常。 |

### 会话与本人权限

`backend/players.py` 以下两个依赖从进程会话确定玩家，再约束访问路径。`CurrentPlayer` 用 `Depends(current_player)` 注入，`OwnedPlayer` 用 `Depends(owned_player)` 注入。创建玩家不会设置 Cookie；`login()` 登录成功后替换当前 Cookie 对应的旧令牌，再用 `token_urlsafe(32)` 分配令牌，写入 `app.state.sessions`。

~~~python
def current_player(request: Request) -> Player:
    session_id = request.cookies.get(SESSION_COOKIE)
    player_id = request.app.state.sessions.get(session_id)
    if player_id is not None:
        player = request.app.state.weapon_manager.get_player(player_id)
        if player is not None:
            return player
    raise ApiError(401, "UNAUTHENTICATED", "请先登录玩家账号。")


CurrentPlayer = Annotated[Player, Depends(current_player)]


def owned_player(player_id: PlayerId, player: CurrentPlayer) -> Player:
    if player.player_id != player_id:
        raise ApiError(403, "FORBIDDEN", "只能访问当前登录玩家的数据。")
    return player


OwnedPlayer = Annotated[Player, Depends(owned_player)]
~~~

### 库存、原子替换和历史实现

`WeaponManager.set_inventory()` 先构造新库存，`_save_inventory()` 再以 `replace(player, inventory=inventory)` 生成玩家的新快照。`_commit_players()` 用 `**self._state` 保留已有顶层字段，先 `_write_state()` 写盘，再替换内存变量。返回值是当前修改的提交快照，可以避开下一次写入改变本次响应的问题。

~~~python
def set_inventory(
    self, player_id: str, weapon_id: int, ammo: int
) -> dict[int, int]:
    if type(ammo) is not int or ammo < 0:
        raise ValueError("弹药数必须是非负整数。")
    with self._lock:
        if weapon_id not in self._weapons:
            raise KeyError(weapon_id)
        player = self._players[player_id]
        inventory = {**player.inventory, weapon_id: ammo}
        self._save_inventory(player, inventory)
        return inventory.copy()

def _write_state(self, state: dict) -> None:
    self.state_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=self.state_path.parent, delete=False
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            json.dump(state, temporary_file, ensure_ascii=False, indent=2)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        temporary_path.replace(self.state_path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
~~~

历史沿用同一把 `RLock` 和写文件流程。`RLock` 允许 `add_history()` 已持锁时经 `get_weapon_by_label()` 再次进入 `get_weapon()` 里的锁。`add_history()` 接受调用方给出的玩家 ID，调用方需负责身份校验。

~~~python
def add_history(
    self, player_id: str, audio_file: str, dataset_label: str
) -> HistoryRecord:
    """由系统分配记录 ID、记录时间并查询可选的武器 ID。"""
    with self._lock:
        history = self._state.get("history", [])
        next_history_id = self._state.get("next_history_id", 1)
        latest_history_id = max(
            (record.get("history_id", 0) for record in history), default=0
        )
        history_id = max(next_history_id, latest_history_id + 1)
        weapon = (
            self.get_weapon_by_label(dataset_label)
            if dataset_label != "nogun"
            else None
        )
        record: HistoryRecord = {
            "history_id": history_id,
            "player_id": player_id,
            "audio_file": audio_file,
            "dataset_label": dataset_label,
            "weapon_id": weapon.weapon_id if weapon is not None else None,
            "recognized_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        state = {
            **self._state,
            "history": [*history, record],
            "next_history_id": history_id + 1,
        }
        self._write_state(state)
        self._state = state
        return record.copy()

def get_history(self, player_id: str) -> list[HistoryRecord]:
    with self._lock:
        history = self._state.get("history", [])
        records = (record for record in history if record["player_id"] == player_id)
        return [
            record.copy()
            for record in sorted(
                records, key=lambda record: record["history_id"], reverse=True
            )
        ]
~~~

`tests/api_checks.py` 在一个管理器实例上验证并发写入 24 条历史、落盘失败前后状态一致、跨重启编号、旧状态缺历史字段、重复文件名、玩家隔离及拷贝。单独的 HTTP 测试仍断言历史路由返回 `501`。

## 6. 前端实现

### 6.1 页面入口、组件和路由

前端是一个 Vue 3 单页工作台。浏览器加载 `frontend/index.html`，入口脚本为 `/src/main.ts`。项目没有 Vue Router、Pinia 或 Vuex，登录、注册、库存和识别随组件状态切换。后端的 `/docs` 是 FastAPI 的交互文档地址。页面使用 Element Plus 按钮、提示框、状态标签和下拉选择，HTML 表单与表格则使用原生元素。全局布局、间距、窄屏断点、表格滚动及图表容器高度在 `frontend/src/style.css`。

入口 `frontend/src/main.ts` 的完整源码为：

```ts
import { createApp } from 'vue';
import App from './App.vue';
import { startDebugBus } from './debug';
import './style.css';

startDebugBus();
createApp(App).mount('#app');
```

```mermaid
flowchart TD
  H["index.html 的 #app"] --> M["main.ts"]
  M --> D["debug.ts 注册开发日志"]
  M --> A["App.vue"]
  A --> P["PlayerAccess.vue 登录 / 注册"]
  A --> I["PlayerInventory.vue 本人库存"]
  A --> S["模拟识别、系统状态、课程目录"]
  A --> W["AudioWorkspace.vue 上传与分析"]
  S --> R["PredictionSummary.vue"]
  W --> R
  W --> C["AudioChart.vue × 2"]
  A --> F["api.ts / useRequestState.ts"]
  P --> F
  I --> F
  W --> F
  F --> V["Vite 代理 /api/v2"]
  V --> B["FastAPI"]
```

| 组件或文件 | 运行入口和实际作用 |
| --- | --- |
| `App.vue` | `onMounted()` 发起状态与武器目录请求。管理当前玩家、会话代次及模拟识别结果，组合玩家区、库存区、模拟识别、音频、系统状态和课程武器目录。目录仅显示及刷新，缺省参数显示“未录入”。 |
| `PlayerAccess.vue` | 初次挂载调用 `api.currentPlayer()` 恢复登录。用 `mode` 切换登录和注册。演示账号按钮只填写账号密码，仍须点击登录。 |
| `PlayerInventory.vue` | 有 `player` 才挂载。从目录选条目，显示库存数量及合计，通过同一表单添入武器或修改弹药，提供移除功能。 |
| `AudioWorkspace.vue` | 选择文件、上传、正式预测、基础特征/基础加 MFCC、查看波形与频谱。只有得到上传响应后才可调用依赖 `audio_id` 的三种分析。 |
| `PredictionSummary.vue` | 模拟和正式识别共享。按原始标签及已查到的目录项展示结果、可用的置信度、命中的武器编号与当前玩家库存。 |
| `AudioChart.vue` | 异步引入。按 B 输出的坐标渲染两张 ECharts 折线图，波形横轴为时间秒、纵轴振幅，单边幅度频谱横轴为频率赫兹、纵轴幅度。 |
| `api.ts` / `types.ts` | 统一请求、解包、错误、TypeScript 契约。通过 `fetch` 和相对地址访问后端。 |
| `useRequestState.ts` / `debug.ts` | 管理请求数据、错误、加载状态及旧响应，开发模式打印 HTTP 请求元信息。 |

### 6.2 登录、库存和状态管理

- `PlayerAccess.vue` 用 `defineModel<Player | null>({ required: true })` 双向同步玩家。父组件显式传入 `:model-value="player"`，用 `@update:model-value="setPlayer"` 接收更新。登录成功设置玩家对象，退出成功设为 `null`。挂载恢复时，`GET /auth/me` 的 401 当作访客，其他错误显示出来。
- `PlayerAccess.vue::submit()` 根据 `mode` 分支。注册时把昵称和密码交给 `api.createPlayer()`，随后 `changeMode('login')`、填入后端分配的编号、提示用原密码登录。创建完成时仍处于访客，密码输入已清理。登录时 `api.login()` 发送 `player_id`、`password`。会话由后端 Cookie 维持，浏览器随同源请求携带，前端无需读取 Cookie。
- `PlayerInventory.vue` 把 `Object.entries(player.inventory)` 转为行，以 `Number(id)` 匹配目录参数，合计先将每项转为 `BigInt` 再求和，最后转字符串显示。选条目时回填现有弹药，没有对应键时默认填 0。`updating` 以值是否为 `undefined` 区分添加与修改，因此 0 发仍算持有。保存前检查目录项存在、弹药为安全非负整数。保存/移除之后使用服务端返回的整个库存对象，组件发出 `updated(playerId, inventory)` 替换父状态。401 发出 `expired(playerId)`，父组件清空会话并提示重登，其他错误保留在库存面板。
- `App.vue::setPlayer()` 在切换玩家状态时推进 `sessionId` 并清理模拟结果。`PlayerInventory` 使用 `sessionId` 作为 `:key`，会话切换将重建其局部表单。`AudioWorkspace` 用同步 `watch(() => props.session, resetPrediction, { flush: 'sync' })` 清掉正式预测，已上传音频及与账号无关的特征、图表可继续使用。
- `App.vue::refreshPlayerInventory()` 捕获请求发出时的玩家对象，响应到达时同时检查会话和对象身份。这样切换会话或并行库存写入后，先发出的库存读取不会覆盖后来状态。刷新失败时，401 触发登出提示，其他错误保留上次读到的库存。

`App.vue` 中与预测相关的真实会话保护代码：

```ts
const predictionSession = computed(() => {
  const id = sessionId.value;
  const isCurrent = () => sessionId.value === id;
  return {
    isCurrent,
    async predict(action: () => Promise<PredictionResponse>) {
      const result = await action();
      if (result.weapon && isCurrent()) void refreshPlayerInventory(isCurrent);
      return result;
    },
    applyInventory(playerId: string, inventory: Inventory) {
      if (isCurrent()) updateInventory(playerId, inventory);
    },
    expire(playerId: string) {
      if (isCurrent()) expirePlayer(playerId);
    },
  };
});
```

`useRequestState.ts` 供系统状态、目录和音频分析等组件复用。核心实现如下，`requestId` 约束某个控件当前请求，`isCurrent` 可额外约束玩家会话。忽略过时结果属于页面状态控制，网络请求仍可完成。目录开启 `preserveData: true`，刷新失败后仍保留上次的列表。

```ts
async function run(action: () => Promise<T>, isCurrent = () => true) {
  if (!isCurrent()) return;
  const id = ++requestId;
  const canUpdate = () => id === requestId && isCurrent();
  if (!preserveData) state.data = null;
  state.error = '';
  state.loading = true;
  try {
    const data = await action();
    if (canUpdate()) state.data = data;
  } catch (cause) {
    if (canUpdate()) {
      state.error = cause instanceof Error ? cause.message : '请求失败。';
    }
  } finally {
    if (canUpdate()) state.loading = false;
  }
}
```

另一个公开方法 `reset()` 会递增 `requestId` 并清空 `data`、`error`、`loading`，让此前开启的请求失去更新资格。答辩时可用“旧账号的正式预测响应晚于新账号登录后到达”解释会话检查，再用“同一目录连续刷新”解释请求编号检查。

### 6.3 音频、识别与展示的交互

1. 文件控件触发 `selectFile(event)`，把浏览器 `File` 存入 `shallowRef`，重置上一轮上传和分析状态。输入控件的 `accept=".mp3,audio/mpeg"` 引导选择 MP3，扩展名、空文件、大小和实际解码由后端各阶段处理。
2. `uploadAudio()` 先清理分析结果，调用 `runUpload(() => api.upload(selectedFile))`。`api.upload()` 创建 `FormData`，字段名为 `file`，由浏览器生成 multipart 边界。成功后展示原文件名与字节数，后续直接使用响应 `audio_id`。
3. `predictAudio()` 捕获本次的 `session`，调用 `runPrediction(() => session.predict(() => api.prediction({ audio_id: audioId })), session.isCurrent)`。客户端只提交上传编号，正式预测不依赖特征选择框当前值。成功且响应含 `weapon` 时，有玩家才向其库存接口发起一次异步刷新。模拟流程由 `App.vue::predictMock()` 触发，无需上传，使用固定的后端标签 `m4`，查库匹配 M416。两种预测都只读取当前库存。
4. `analyzeFeatures()` 使用选项 `basic` 或 `basic_mfcc` 调用 `api.features(audioId, { feature_set: featureSet.value })`，把返回的 `features` 键值逐项列出。`loadCharts()` 调用 `api.charts(audioId)`，把响应的 `waveform` 和 `spectrum` 传给两个 `AudioChart`。
5. `AudioChart.vue` 在挂载时 `init(container.value)`，注册 `ResizeObserver`，用 `render()` 调用 `setOption()`。监听 `props.points` 后重绘，卸载时 `disconnect()` 和 `dispose()`。图表为 Canvas，使用数值坐标轴和折线。后端返回坐标，前端负责显示，前端未执行 FFT 或 MFCC 计算。
6. `PredictionSummary.vue` 对 `model_name === 'mock'` 显示模拟标记，对 `label === 'nogun'` 显示“未识别到枪声。”，其他未查到目录的标签显示“武器库暂无资料。”并保留原始标签。展示条件为结果有武器且有玩家库存才列出持有信息。未命中库存键显示“未持有”，命中值为 0 显示“剩余 0 发”。`confidence === null` 时省略置信度。

`PredictionSummary.vue` 中关联武器与库存的真实片段：

```ts
const ownedAmmo = computed(() => {
  const weaponId = props.result.weapon?.weapon_id;
  return weaponId === undefined ? undefined : props.inventory?.[weaponId];
});
```

```vue
<div v-if="inventory && result.weapon">
  <dt>当前玩家库存</dt>
  <dd>
    {{ ownedAmmo === undefined ? '未持有' : `剩余 ${ownedAmmo} 发` }}
  </dd>
</div>
```

### 6.4 API 请求封装、开发代理与错误

`frontend/vite.config.ts` 在开发和预览模式使用同一代理：

```ts
import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';

const proxy = { '/api/v2': 'http://127.0.0.1:8000' };

export default defineConfig({
  plugins: [vue()],
  server: { proxy },
  preview: { proxy },
});
```

`api.ts::request<T>(path, options = {})` 使用 ``fetch(`${apiBase}${path}`, options)``，其中 `apiBase = '/api/v2'`。成功条件是 HTTP 成功并且解析出的响应含 `data`，随后只返回 `payload.data`。HTTP 错误使用 `error.message` 生成 `ApiError`，界面通常显示 `HTTP <状态码> · <消息>`，程序可用 `ApiError.status` 判断 401。网络请求异常显示“无法连接 API，请检查后端是否正在运行。”。错误体类型定义了 `details`，当前 `request<T>()` 没有逐字段渲染它。响应缺少预期结构时提示“API 未返回预期的数据。”。

| 前端函数 | 同源请求路径（均带 `/api/v2` 前缀） |
| --- | --- |
| `status()`、`weapons()` | `GET /status`、`GET /weapons` |
| `currentPlayer()`、`login(body)`、`logout()` | `GET /auth/me`、`POST /auth/login`、`POST /auth/logout` |
| `createPlayer(body)` | `POST /players` |
| `inventory(playerId)` | `GET /players/{player_id}/inventory` |
| `saveInventory(playerId, weaponId, body)`、`removeInventory(playerId, weaponId)` | `PUT`、`DELETE /players/{player_id}/inventory/{weapon_id}` |
| `upload(file)` | `POST /audio`，multipart 字段 `file` |
| `mockPrediction()`、`prediction(body)` | `POST /predictions/mock`、`POST /predictions` |
| `features(audioId, body)`、`charts(audioId)` | `POST /audio/{audio_id}/features`、`GET /audio/{audio_id}/charts` |

`debug.ts` 通过 `pubg:api-debug` 事件传递 `method`、`path`、`status`，仅在 `import.meta.env.DEV` 启用。开发者工具中可看到类似 `[PUBG API] POST /predictions/mock 200` 的日志，网络异常时状态为 `null` 并打印“请求失败”。日志字段里没有请求体和密码。后端 HTTP 路由详情、请求 JSON 与异常状态以接口章节为准。

### 6.5 当前界面的功能边界

- `types.ts` 已声明六字段的 `HistoryRecord` 与 `WeaponPatch`，可作为后续实现参照。当前 `api.ts` 没有历史查询或目录写入方法，页面没有历史组件、玩家列表或目录增改删/排序控件。状态栏将能力值 `pending` 显示为“待接入”。
- 历史查询页的设计见 `doc/A_TODO.md` 第 4 步。那是未完成方案，最新 `WeaponManager` 已能读写识别历史，但当前正式预测路由尚未调用历史写入，历史 HTTP 路由仍为 501。调用链到该路由即结束。
- 页面允许访客上传、分析和正式预测。系统状态中正式预测能力为 `pending` 时，按钮依旧依据上传状态和忙碌状态启用，调用之后显示后端返回的缺模型提示。一个显示“可用”的状态也只体现能力检查结论，正式分析还会受到指定音频和模型校验的影响。
- README 所记载的 Playwright 浏览器验收为既有记录。本次前端静态与构建验证见运行章节。

## 7. 接口规范

### 7.1 浏览器与 FastAPI 的 HTTP 接口

以下路径均相对于 `/api/v2`。成功响应使用 `{"data": ...}`。带请求体的普通接口用 JSON，文件上传用 `multipart/form-data`。登录成功设置 `pubg_session`，属性为 `HttpOnly`、`SameSite=Strict`、`Path=/api/v2`。访问本人资源时，服务端从 Cookie 取身份。

| 方法与路径 | 参数 | 当前返回 |
| --- | --- | --- |
| `GET /status` | 无 | `200`，`{api_version, capabilities}`。 |
| `POST /audio` | Multipart 字段 `file` | `201`，`{audio_id, filename, size_bytes}`。 |
| `POST /predictions/mock` | 无 | `200`，`{prediction, weapon}`；固定模拟 `m4`。 |
| `POST /predictions` | `{"audio_id": "<UUID>"}` | 模型和音频有效时 `200`，`{prediction, weapon}`。 |
| `POST /audio/{audio_id}/features` | UUID；可省略请求体，或传 `{"feature_set":"basic_mfcc"}` | `200`，`{feature_set, features}`，特征集合默认 `basic`。 |
| `GET /audio/{audio_id}/charts` | UUID | `200`，`{waveform, spectrum}`，各最多 4096 点。 |
| `GET /weapons`、`GET /weapons/{weapon_id}` | 列表无参数，详情传整数编号 | `200`，分别为 `Weapon[]` 和 `Weapon`。 |
| `POST /weapons`、`PATCH /weapons/{weapon_id}`、`DELETE /weapons/{weapon_id}` | PATCH/DELETE 的编号为整数 | `501 NOT_IMPLEMENTED`；源码无写入请求模型。 |
| `POST /auth/login` | `{player_id, password}`，密码 1–128 字符 | `200`，`Player` 和 Cookie。 |
| `GET /auth/me` | Cookie | `200`，当前 `Player`。 |
| `POST /auth/logout` | Cookie 可缺省 | `200`，`{"data": null}`，清理登录状态。 |
| `GET /players` | 无 | `501 NOT_IMPLEMENTED`。 |
| `POST /players` | `{nickname, password}`，昵称截去两端空白后 1–64 字符，密码 1–128 字符 | `201`，初始库存为空的 `Player`。 |
| `GET /players/{player_id}` | 本人 ID、Cookie | `200`，`Player`。 |
| `GET /players/{player_id}/inventory` | 本人 ID、Cookie | `200`，`Inventory`。 |
| `PUT /players/{player_id}/inventory/{weapon_id}` | 本人 ID、Cookie、库内整数编号、`{"ammo": 30}` | `200`，完整库存，例如 `{"data":{"2":30}}`。 |
| `DELETE /players/{player_id}/inventory/{weapon_id}` | 本人 ID、Cookie、整数编号 | `200`，完整库存；待删键不存在时返回当前库存。 |
| `GET /players/{player_id}/history` | 校验玩家 ID 格式 | `501 NOT_IMPLEMENTED`；占位路由未声明本人访问依赖。 |

有目录时，实际模拟预测成功体如下。正式成功沿用相同结构，`PredictionData` 的五个字段与 C 的 `PredictionResult` 对齐。库外标签、`nogun` 或目录缺失时 `weapon` 可为 `null`。

~~~json
{
  "data": {
    "prediction": {
      "ok": true,
      "label": "m4",
      "confidence": null,
      "model_name": "mock",
      "error": null
    },
    "weapon": {
      "weapon_id": 2,
      "weapon_name": "M416",
      "damage": 40,
      "category": "突击步枪",
      "fire_rate": null
    }
  }
}
~~~

失败统一为 `{"error":{"code":"...","message":"..."}}`。校验错误额外附 `details` 数组，其中每项包含 `location`、`message`、`type`，库存数量无效时位置为 `["body","ammo"]`。

| HTTP 码 | 错误码 | 触发情况 |
| ---: | --- | --- |
| 401 | `INVALID_CREDENTIALS` / `UNAUTHENTICATED` | 编号或密码不匹配 / 缺少有效会话。 |
| 403 | `FORBIDDEN` | 玩家详情或库存路径的 ID 与当前会话玩家不一致。 |
| 404 | `WEAPON_NOT_FOUND` / `AUDIO_NOT_FOUND` | 查详情或 PUT 库存时武器不存在 / UUID 合法但临时文件不存在。 |
| 409 | `PLAYER_ID_EXHAUSTED` | 玩家编号用完。 |
| 413 / 415 | `AUDIO_TOO_LARGE` / `UNSUPPORTED_AUDIO_FORMAT` | 文件超过 20 MiB / 扩展名不是 MP3。 |
| 422 | `VALIDATION_ERROR` / `EMPTY_AUDIO` | 参数不合模式 / 上传为空。 |
| 422 | `AUDIO_READ_FAILED` / `INVALID_AUDIO` | B 的特征或图表函数抛 `OSError` / `ValueError`。 |
| 422 | `PREDICTION_FAILED` | 正式模型校验或预测失败。 |
| 501 | `NOT_IMPLEMENTED` | 历史、目录写入、玩家列表占位；正式模型对文件缺失；特征函数抛 `NotImplementedError` 的兼容分支。 |
| 500 | `INTERNAL_ERROR` | 非预期服务异常。 |
| 框架状态 | `HTTP_ERROR` | 普通 Starlette HTTP 异常，含未知路由和方法错误。 |

### 7.2 A、B、C 的 Python 交接

A 用 HTTP 对接浏览器，同时用普通 Python 函数调用 B 和 C。浏览器拿到的是上传 UUID，B 和 C 拿到的是后端可以打开的本地路径。部署时，页面的特征选项服务于分析，正式预测自己按照模型元数据选特征组。

~~~mermaid
flowchart LR
    Web[Vue 上传 MP3] -->|multipart file| Upload[FastAPI upload_audio]
    Upload -->|保存 UUID.mp3| Tmp[进程临时目录]
    Upload -->|audio_id| Web
    Web -->|同一 audio_id| Ops[图表 / 特征 / 正式预测]
    Ops -->|locate_audio| Tmp
    Ops -->|本地路径| B[音频特征与绘图坐标 · B]
    Ops -->|本地路径| C[模型推理 · C]
    C -->|模型指定的特征组| B
    C -->|原始课程标签| A[标签查库 · A]
    A -->|prediction 与 weapon| Web
    Web -->|已登录且匹配目录时刷新| Inventory[当前账号库存]
~~~

### A 调用 B

| 真实签名与文件 | 输入 | 输出与调用方 |
| --- | --- | --- |
| `algorithms/audio_features.py: plot_audio(audio_path: str) -> tuple[Figure, Figure]` | 本地 MP3 路径 | Matplotlib 的波形 `Figure` 和单边幅度频谱 `Figure`，供 Python 端绘图或保存。调用方用完关闭图对象。 |
| `algorithms/audio_features.py: get_audio_chart_points(audio_path: str, *, max_points: int \| None = None) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]` | 文件路径及可选的每个序列点数上限，设上限时至少为 4 | 波形为 `(秒, 振幅)`，频谱为 `(赫兹, FFT 幅值)`。`backend/audio.py:audio_charts()` 将每个序列上限设为 4096，HTTP JSON 中元组序列化为数组。 |
| `algorithms/audio_features.py: extract_features(audio_path: str, feature_set: FeatureSet = "basic") -> dict[str, float]` | 文件路径和 `basic` / `basic_mfcc` | 特征名到有限浮点值的字典。`analyze_audio()`、`algorithms/batch_extract.py:extract_directory()` 和 `algorithms/predict.py:predict_mp3()` 都复用此函数。 |
| `algorithms/audio_features.py: feature_extractor_signature() -> str` | 无 | 基础列常量和指定解码/分帧/特征函数的 AST 序列化摘要，供批量清单、训练和预测核对。绘图代码不参与计算。 |

`_load_audio()` 用 SoundFile 读 `float32` 音频，对声道取平均，保留文件采样率。绘图用整段波形的实数 FFT。坐标超过上限时保留首尾及各分段的最小、最大值。提特征另走分帧，帧长 2048、帧移 512，极短样本尾部补零，较长音频尾端不足一帧部分跳过。基础 10 列依次为 `duration`、`rms_mean`、`rms_std`、`zcr_mean`、`zcr_std`、`spectral_centroid_mean`、`spectral_centroid_std`、`spectral_bandwidth_mean`、`spectral_bandwidth_std`、`spectral_rolloff_mean`。`basic_mfcc` 加 13 个 MFCC 系数各自的均值和标准差，共 36 列，名称自 `mfcc_01_mean`、`mfcc_01_std` 排到 `mfcc_13_mean`、`mfcc_13_std`。`01` 对应首个系数 C0。

`algorithms/audio_features.py` 中从采样点计算两组坐标的源码如下。

~~~python
def _audio_chart_axes(
    audio_path: str,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    samples, sample_rate = _load_audio(audio_path)
    time_axis = np.arange(len(samples)) / sample_rate
    frequencies = np.fft.rfftfreq(len(samples), d=1 / sample_rate)
    magnitude = np.abs(np.fft.rfft(samples))
    return time_axis, samples, frequencies, magnitude
~~~

`algorithms/audio_features.py` 中 `extract_features()` 的 MFCC 分支原文如下。

~~~python
    if feature_set == "basic_mfcc":
        mfcc_samples = audio_samples
        if len(audio_samples) < frame_length:
            mfcc_samples = audio_frames[0]

        mfcc = librosa.feature.mfcc(
            y=mfcc_samples,
            sr=audio_rate,
            n_mfcc=13,
            n_fft=frame_length,
            hop_length=hop_length,
            window="hann",
            center=False,
        )
        features.update(_summarize_mfcc(mfcc))
    if not np.isfinite(list(features.values())).all():
        raise ValueError("音频特征中出现了非有限数值。")
    return features
~~~

| B 的失败 | A 的 HTTP 行为 |
| --- | --- |
| 路径不可读，抛 `OSError` | 分析或图表接口返回 `422 AUDIO_READ_FAILED`。 |
| 音频无法解码、为空、出现非有限数值等，抛 `ValueError` | 分析或图表接口返回 `422 INVALID_AUDIO`。 |
| 请求的 `feature_set` 不在枚举 | HTTP 层先由 Pydantic 拒绝为 `422 VALIDATION_ERROR`。直接调用 Python 函数抛 `ValueError`。 |
| 上传 UUID 合法但路径不存在 | A 在调用 B 之前返回 `404 AUDIO_NOT_FOUND`。 |

批量提取先把诸如 `ak_0m_center_0000.mp3` 的文件名拆成标签、距离标记、方向和末尾样本编号。输出 CSV 保留 `filename,weapon,distance_label,direction`，再附声学特征。末尾编号留在文件名中，批量 CSV 无单独编号列。课程基线 CSV 则是 10 个声学列、`weapon,distance_m,distance_label,direction`。两种 CSV 的实际列结构可用下列摘录对照。小数和列均为所示记录的真实数据。

~~~csv
# data/train_selected_features.csv 首条样本节选
duration,rms_mean,weapon,distance_m,distance_label,direction
4.048979591836734,0.04510817676782608,ak,0.0,0m,center

# outputs/features/test_basic_mfcc.csv 首条样本节选
filename,weapon,distance_label,direction,duration,rms_mean,mfcc_01_mean
ak_0m_center_0000.mp3,ak,0m,center,3.944489795918367,0.05639434978365898,-351.9441833496094
~~~

### A 调用 C，B 向 C 交付训练数据

| 真实签名与文件 | 行为 |
| --- | --- |
| `algorithms/predict.py: predict_mp3(audio_path: str) -> PredictionResult` | 基于项目根 `models/` 内配套产物读取本地 MP3，返回 `ok/label/confidence/model_name/error`。标签保留原串，查库交给 A。 |
| `algorithms/predict.py: mock_prediction() -> PredictionResult` | 固定 `ok=True, label="m4", confidence=None, model_name="mock", error=None`。直接用于 UI/查表联调。 |
| `algorithms/predict.py: is_prediction_available() -> bool` | 调用 `_load()` 验证是否可读取并配对，支撑状态接口。当前代码每次调用加载。 |
| `algorithms/train.py: train(feature_set: FeatureSet = "basic") -> None` | 跑指定特征组的课程 CSV 基线。 |
| `algorithms/train.py: run(train_path, test_path, output, source="course_csv", group_column=None, feature_set=None, extractor_config=None)` | 校验数据，训练多个配置，写网格搜索、审计、逐分类指标、混淆矩阵、预测与模型，返回实验指标列表。正式来源为 `audio_reextracted`。 |

`PredictionResult` 是 Python `TypedDict`，正式与模拟共用。`confidence` 是预测类别对应的模型概率，可为 `None`。这个值是单条预测输出，测试集准确率另见评估表。由于置信度未经校准，答辩不要把单例 `1.0` 解释为对所有录音的确定性。

~~~python
# algorithms/predict.py
class PredictionResult(TypedDict):
    ok: bool
    label: str | None
    confidence: float | None
    model_name: str | None
    error: str | None
~~~

`algorithms/predict.py:_load()` 校验元数据结构、正式来源、有序特征列、特征提取器 SHA-256 和模型文件 SHA-256，再用 `joblib.load(BytesIO(model_bytes))` 加载，核对模型的特征数及列名顺序。`predict_mp3()` 用 B 提取指定组后按列名构造一行 Pandas DataFrame。下面是实际推理核心，外层还检查文件、缺列、有限数值、空标签和概率范围。

~~~python
        row = pd.DataFrame(
            [[features[c] for c in meta["feature_columns"]]],
            columns=meta["feature_columns"],
        )
        if not np.isfinite(row.to_numpy()).all():
            raise _PredictionError("特征数值无效")
        label = str(model.predict(row)[0])
        if not label.strip():
            raise _PredictionError("模型返回空标签")
        confidence = (
            float(model.predict_proba(row)[0][list(model.classes_).index(label)])
            if hasattr(model, "predict_proba")
            else None
        )
~~~

A 通过 `prediction_response()` 返回 `{"data":{"prediction":{...},"weapon":...}}`。`m4` 在当前映射查到编号 2 的 M416。`nogun` 和其他未映射标签仍可作为成功的正式模型输出，`weapon=null`，Vue 对二者给出不同提示。缺少模型文件时 `predict_mp3()` 把缺件变为 `ok=False` 和 `PREDICTION_PENDING`，A 转为 `501 NOT_IMPLEMENTED`。其他预测失败，包括解码失败、基线模型、摘要不符和特征异常，转换为 `422 PREDICTION_FAILED`。正式预测按钮不会自动退回模拟。

### 答辩所需的模型训练口径

- `algorithms/batch_extract.py:main()` 输出两份重新提取的特征 CSV、两份失败记录及 `feature_config.json`。其中 `feature_set`、`extractor_sha256`、`train_sha256`、`test_sha256` 绑定同批表和提取器。
- `algorithms/train.py:run()` 对正式数据核对摘要、课程 38 类、每类至少三条训练样本及每折类别覆盖。默认训练内样本级三折分层验证，随机种子 2026；有可靠来源组时另支持 `--group-column`。`X` 按声学列白名单取值，`y` 是 `weapon`。文件名、距离、方向和标签编号不会进入 `X`。
- KNN 将 `StandardScaler` 与分类器放在同一 Pipeline，训练折内拟合缩放。随机森林使用 `RandomForestClassifier`。`GridSearchCV` 按训练内 Macro F1 选参，并选出展示模型，然后在原测试集报告指标。正式样本训练 1317 条、测试 878 条，均覆盖 38 类，B 的批量处理失败记录为空。原始录音来源组未确认，因此不能从这些指标推断跨录音来源泛化水平。
- `outputs/course_baseline/metrics.csv` 记录预制课程 CSV 的基线。选中 `RandomForest_basic` 的测试准确率 68.00%、Macro F1 56.78%。网页正式预测使用重新提取的产物，`_load()` 会拒绝 `source="course_csv"`。

正式评估摘自 `outputs/formal/metrics.csv`。Macro F1 按类等权平均，答辩时可以用它解释类别不均衡时为何还要看准确率以外的指标。

| 实验 | 特征数 | 训练内 CV Macro F1 | 课程测试 Accuracy | 课程测试 Macro F1 |
| --- | ---: | ---: | ---: | ---: |
| KNN_basic | 10 | 51.32% | 68.22% | 54.85% |
| RandomForest_basic | 10 | 56.54% | 69.13% | 57.84% |
| **KNN_basic_mfcc（当前部署）** | **36** | **82.31%** | **85.42%** | **82.80%** |
| RandomForest_basic_mfcc | 36 | 80.24% | 84.85% | 81.90% |

## 8. 完整调用链

~~~mermaid
sequenceDiagram
    participant V as Vue
    participant H as FastAPI
    participant M as WeaponManager
    participant D as 本地状态 JSON
    participant C as 正式预测
    V->>H: POST /players
    H->>M: register_player
    M->>D: 保存玩家与凭据
    V->>H: POST /auth/login
    H->>M: authenticate_player
    H-->>V: Player 与 Cookie
    V->>H: POST /audio
    H-->>V: audio_id 与 filename
    V->>H: POST /predictions
    H->>C: predict_mp3
    C-->>H: PredictionResult
    H->>M: 按原始标签查目录
    H-->>V: prediction 与 weapon
    V->>H: GET 本人 inventory
    H-->>V: Inventory
    Note over H,M: 预测路由尚未调用 add_history
~~~

1. **启动项目**。Uvicorn 导入 `backend/main.py:app` → `create_app()` 注册错误处理和各路由 → `lifespan()` 构建 `WeaponManager`，读 `config/label_map.json` 和可用的 `data/Arms.xlsx` → `initialize_data()` 读取 `data/state.json` 或准备演示玩家 → 建立内存会话字典和音频临时目录。前端从 `frontend/index.html` 进入 `src/main.ts`，调用 `startDebugBus()` 并挂载 `App.vue`。`App.vue` 挂载后拉取状态、目录，`PlayerAccess.vue` 挂载后经 `api.currentPlayer()` 恢复会话。Vite 将 `/api/v2` 转发到 `http://127.0.0.1:8000`。
2. **创建玩家**。`PlayerAccess.vue:submit()` 的注册分支 → `api.ts:api.createPlayer()` → `POST /api/v2/players` → `schemas.py:PlayerCreateRequest` → `players.py:create_player()` → `WeaponManager.register_player()` → `_make_credential()`、`_create_player()` → `_commit_players()` → `_write_state()` → `201` 返回 `PlayerData`。界面切回登录模式，填入创建的玩家编号，用户需要输入密码完成登录。登录由 `players.py:login()` 调用 `authenticate_player()`，然后生成会话令牌并设置 Cookie。
3. **修改库存**。`PlayerInventory.vue:save()` → `api.saveInventory()` → `PUT /api/v2/players/{player_id}/inventory/{weapon_id}` → `current_player()` 从 Cookie 取身份 → `owned_player()` 核对本人 → `known_weapon()` 和 `InventoryRequest` 校验武器和数量 → `players.py:set_inventory()` → `WeaponManager.set_inventory()` → `_save_inventory()` → `_commit_players()` → `_write_state()` → 返回本次写入的完整库存 → 组件经会话检查交给 `App.vue:updateInventory()`。移除沿 `PlayerInventory.vue:remove()`、`api.removeInventory()`、`players.py:remove_inventory()`、`WeaponManager.remove_inventory()`，允许移除目录之外的旧库存项。已有库存用 `GET` 路由从已鉴权的 `Player` 快照取出。
4. **上传音频**。`AudioWorkspace.vue:selectFile()` 清理旧上传和分析结果 → `uploadAudio()` → `api.upload()` 把 `file` 放入 `FormData` → `POST /api/v2/audio` → `backend/audio.py:upload_audio()` 用 `PureWindowsPath(...).name` 取文件名末段并检查扩展名、大小 → `uuid4()` → `copyfileobj()` 写到 `<upload_dir>/<UUID>.mp3` → `201` 返回上传描述。上传阶段校验扩展名和大小，后续音频处理负责解码。特征按钮由 `analyzeFeatures()` 经 `api.features()` 到 `analyze_audio()` 和 B 的 `extract_features()`。图表按钮由 `loadCharts()` 经 `api.charts()` 到 `audio_charts()` 和 `get_audio_chart_points()`，再由网页 ECharts 显示。
5. **执行识别**。模拟从 `App.vue:predictMock()` 经 `api.mockPrediction()`、`backend/audio.py:predict_mock()`、`algorithms.predict.mock_prediction()` 至 `prediction_response()`。正式从 `AudioWorkspace.vue:predictAudio()` → `api.prediction({audio_id})` → `backend/audio.py:predict_audio()` → `locate_audio()` → `algorithms/predict.py:predict_mp3()` → `_load()` 核对模型和元数据 → B 的 `extract_features()` → 按有序特征列建单行 DataFrame → `model.predict()`，可用时取 `predict_proba()` → `prediction_response()` 调用 `WeaponManager.get_weapon_by_label()` 补目录详情 → `PredictionSummary.vue` 展示。结果带目录条目且会话有效时，`App.vue:refreshPlayerInventory()` 刷新本人库存供展示。两条预测链都只读库存，访客也可以正式预测。
6. **查询与写入历史**。网页当前无历史 API 请求。手动访问 `GET /api/v2/players/20260001/history` 时，FastAPI 校验玩家编号 → `backend/players.py:get_history()` → 抛 `ApiError(501, "NOT_IMPLEMENTED", "历史记录尚未接入。")` → `backend/errors.py` 包装错误。测试可直接走 `WeaponManager.add_history(...)` → 按原始标签查表（`nogun` 跳过）→ `_write_state()`，然后 `WeaponManager.get_history(player_id)` 读取、筛选和排序。历史 HTTP 接线还需要关联原始文件名和有效会话，前端已有 `HistoryRecord` 类型。

正式识别的当前路由包含如下成功和失败分支。

~~~python
@router.post("/predictions", responses={**MISSING_AUDIO, **NOT_IMPLEMENTED})
def predict_audio(
    request: Request, body: PredictionRequest
) -> Success[PredictionResponse]:
    path = locate_audio(request, body.audio_id)
    result = predict_mp3(str(path))

    if not result["ok"]:
        if result["error"] == PREDICTION_PENDING:
            raise ApiError(501, "NOT_IMPLEMENTED", PREDICTION_PENDING)
        raise ApiError(422, "PREDICTION_FAILED", result["error"] or "正式预测失败。")
    return prediction_response(result, request.app.state.weapon_manager)
~~~

`doc/04-DATA_SCHEMA.md` 写到成功正式预测在关联玩家后保存原始标签，属于待接入流程。现行识别路由如上，未调用历史。`doc/03-API.md` 标注历史 HTTP 待接入，`TODO.md` 勾选管理器子项并保留整体任务，均与当前源码一致。

## 9. 运行与测试

### 9.1 Windows 11 启动

已有 `pubg-team` 环境时，在项目根目录的两个 PowerShell 终端分别执行：

~~~powershell
conda activate pubg-team
python --version
npm start
~~~

~~~powershell
npm.cmd --prefix frontend run dev
~~~

第一次安装时按 `environment.yml` 准备 `pubg-team`（Python 3.12.7），其 pip 依赖来自 `requirements.txt`。已有环境需要同步依赖时运行 `conda env update -f environment.yml`。前端尚无依赖时在根目录运行 `npm.cmd --prefix frontend ci`。`frontend/package.json` 允许 Node `^20.19.0 || ^22.13.0 || >=24`，本次使用 Node v24.13.1、npm 11.8.0。留在 Conda `base` 时，本机 `python` 实际为 3.13.5，所以运行前应核对解释器路径和版本。

- 在浏览器打开前端终端给出的地址，默认 [Vue](http://localhost:5173)。可独立打开 [Swagger UI](http://127.0.0.1:8000/docs) 查看 21 项操作，含占位路由。[系统状态](http://127.0.0.1:8000/api/v2/status)
- 后端默认端口与 `frontend/vite.config.ts` 的代理目标一致。`npm start` 从仓库根目录调用 Uvicorn。
- `data/Arms.xlsx` 缺失时启动仍可继续，运行时目录可能为空。将课程表放到该路径，再重启。如果只是使用既有模型，部署所需的是模型配套文件和有效的上传 MP3。课程 CSV 和整套训练录音供复现训练与核验脚本使用。
- 正式预测前确认 `models/best_model.joblib` 和 `models/feature_columns.json` 这两份配套文件存在。若尚未部署，在根目录执行下列复制命令。需要重训时按 [模型交接与核验](C_HANDOFF.md) 准备特征与评估，并部署新的一对产物。

~~~powershell
Copy-Item -LiteralPath 'outputs/formal/models/best_model.joblib', 'outputs/formal/models/feature_columns.json' -Destination 'models/'
~~~

### 9.2 检查命令与覆盖范围

以项目根目录为工作目录，先激活 `pubg-team`。

~~~powershell
python -m pip check
python -m unittest discover -s tests -p '*_checks.py' -v
python -m scripts.verify_handoff
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run format:check
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run build
~~~

| 测试文件 | 测什么 |
| --- | --- |
| `tests/api_checks.py` | 用临时工程目录和 `TestClient` 验证状态、模拟、音频、权限、双账号、库存重启与保存失败、管理层历史逻辑、历史 HTTP 占位。部分模型可用性场景使用替身。 |
| `tests/interface_checks.py` | 模拟结果形状、预测失败、用构造采样值验证图形、坐标和基础特征、图形与坐标一致性、标签映射。 |
| `tests/c_model_checks.py` | 以模型/特征替身覆盖原始标签、预测类概率、缺列、非有限值、代际打包、基线来源及提取器指纹校验。 |
| `tests/training_checks.py` | 拒绝相同训练/测试表、与提取清单不符及正式类别不全的输入。 |
| `tests/batch_checks.py` | 批量结果摘要和失败重跑规则，以及绘图或换行变化与提取器签名的关系。 |

`scripts/verify_handoff.py` 核对正式文件、两份 CSV 摘要和共同样本的批量特征、单条特征及模型推理。脚本打印的 `git_commit` 是交接基准常量 `9a4dcb6…`，本文审阅的是管理层历史已更新的版本 `5a353c8`。

### 9.3 本轮实际结果

| 检查 | 实测结果 |
| --- | --- |
| 项目解释器与依赖 | Python 3.12.7，`pip check` 通过。 |
| Python 回归 | 40 项通过。自动化用例包括生成的有效 MP3、替身和隔离状态，实录预测另见下一行。 |
| 正式模型交接脚本 | 运行成功。同一文件的批量、单条及 `predict_mp3()` 均为 `m4`。本轮特征最大绝对差约 `9.54e-7`，在脚本约定容差内。交接记录中的 `0.0` 是记录当时的结果。 |
| 真实 MP3 的 FastAPI 验证 | 在临时项目目录使用 `TestClient(create_app(...))`。上传、图表、特征、正式预测、读取演示库存和重启后的上传失效均经本轮实测。 |
| 前端质量检查 | ESLint、Prettier 检查、`vue-tsc --noEmit` 和 Vite 7.3.8 构建通过。以临时输出目录执行构建，AudioChart 形成独立块。 |
| 浏览器交互 | README、`doc/A_TODO.md` 有前期 Playwright 验收记载。本轮复核范围为源码、前端检查和构建、真实 API 与自动化测试，浏览器操作仍沿用既有记录。 |

真实 MP3 场景使用 `data/gun_sound_v2/gun_sound_test/m4_0m_center_0366.mp3`，文件上传响应大小为 `215275` 字节。两张图各有 4062 个坐标点，基础/扩展特征分别为 10/36 项。核对了 `duration=4.048979591836734`、`rms_mean=0.0325315035879612`、`mfcc_01_mean=-400.5120544433594`。正式预测结果如下。

~~~json
{
  "data": {
    "prediction": {
      "ok": true,
      "label": "m4",
      "confidence": 1.0,
      "model_name": "KNN_basic_mfcc",
      "error": null
    },
    "weapon": {
      "weapon_id": 2,
      "weapon_name": "M416",
      "damage": 40,
      "category": "突击步枪",
      "fire_rate": null
    }
  }
}
~~~

已登录的 `20260001` 的库存响应为 `{"data":{"1":50,"2":30,"6":5}}`。同次预测后管理层历史仍是空列表，HTTP 查询返回 `501 NOT_IMPLEMENTED`。重建应用后，用旧 `audio_id` 预测返回 `404 AUDIO_NOT_FOUND`。使用临时状态前后比对了原 `data/state.json` 的 SHA-256，保持一致。

### 9.4 课堂演示顺序与当前边界

1. 打开系统状态与目录，先以访客做一次模拟，指出固定 `m4`、`mock`、空置信度。
2. 使用演示账号 `20260001` 和课程演示密码 `666666` 登录，验证三类共 85 发，模拟 M416 命中 30 发。退出后切换同密码的 `20260002`，验证初始为空。新建账号时，记下后端分配的编号，再手动登录。
3. 在隔离测试状态中给第二个账号添加 M416，修改为 0 发，验证“剩余 0 发”。重启后重新登录确认库存还在，移除后验证“未持有”。
4. 上传共同 MP3 样本，依次看波形、频谱、两种特征和正式预测，对照网络请求的同一个 `audio_id`。切换账号观察预测面板重置，音频分析可继续查看。
5. 说明历史实现进度。在测试里演示 `WeaponManager.add_history()` / `get_history()`；HTTP 演示记录当前 `501`，网页演示范围截至库存匹配。如老师要求目录写入、排序或历史查询，将其标为待交付。

| 当前问题 | 定位 |
| --- | --- |
| 预测、历史路由、历史面板尚未闭环 | `backend/audio.py` 没有调用 `add_history()`，没有服务端音频原名索引；`backend/players.py` 历史路由仍是占位；`frontend/src/api.ts` 未接历史。 |
| 目录写入、目录排序与全体玩家列表待做 | `backend/weapons.py` 的三个写入路由，以及 `backend/players.py` 的列表路由为 `501`。 |
| 进程重启会结束登录、清理上传 | `backend/main.py:lifespan()` 的会话字典与临时目录都绑定单个应用实例。并发保存由同进程锁保护，课堂使用默认单实例。 |
| 箱线图脚本的输入表 | 快照中的脚本读取 `outputs/features/train_basic.csv`。现行 `python -m algorithms.plot_feature_distributions` 读取仓库提供的 `outputs/features/train_basic_mfcc.csv`。 |
| 音频模块自测的样本路径 | 快照中的自测依赖固定盘符。现行 `python -m algorithms.audio_features` 读取仓库内的课程样本，也可运行 `python -m scripts.verify_handoff` 或 `python -m algorithms.predict <音频路径>` 复验。 |
| 本轮 TestClient 存在依赖弃用提示 | Starlette 对当前 `httpx` 方式发出 `StarletteDeprecationWarning`。功能核验结果见上表。 |

## 10. A 的逐步学习路线与答辩

### 10.1 学习阶段

| 阶段 | 先读的源码与本导读章节 | 学完应当可以亲手验收 |
| --- | --- | --- |
| 1. 画出系统边界 | `frontend/src/main.ts`、`frontend/vite.config.ts`、`backend/main.py`，第 1、6、8 节 | 不看稿，画出浏览器 → Vite 代理 → FastAPI → 管理器 / B / C。说明页面挂载、后端生命周期和模型文件各在何处。 |
| 2. 从 Excel 到玩家库存 | `Weapon`、`Player`、`WeaponManager.initialize_data()`、`_load_catalog()`、`load_data()`，第 4、5 节 | 写出 Excel 的列、Python 字典和 JSON 字符串键的变化，解释 `m4`、编号 `2`、账号 `20260001` 为什么是三种不同的识别符。 |
| 3. 理解注册、登录、权限 | `PlayerAccess.vue:submit()`、`players.py:create_player()/login()/current_player()/owned_player()`，第 6、7、8 节 | 画出注册之后手动登录的时序。解释 Cookie 保存的是什么，以及 `401`、`403`、`422` 分别在哪一层产生。 |
| 4. 跟一次库存修改与持久化 | `PlayerInventory.vue`、`api.saveInventory()`、`players.py:set_inventory()`、`WeaponManager.set_inventory()` 和 `_write_state()` | 在临时测试中验证保存 0、移除、重启。解释快照复制、锁、同目录临时文件、替换成功后更新内存；用并发案例解释“每次提交返回自己的库存快照”。 |
| 5. 从上传到 B 的图与数 | `AudioWorkspace.vue`、`upload_audio()/locate_audio()/analyze_audio()/audio_charts()`、`algorithms/audio_features.py`、`AudioChart.vue` | 从 Network 找到同一上传 UUID，说明为何扩展名检查可以先成功而解码后失败，能解释波形、单边幅度谱、基础与 MFCC 组各是什么。 |
| 6. 区分两条预测链 | `algorithms/predict.py` 的 `mock_prediction()`、`predict_mp3()`、`_load()`；`backend/audio.py:prediction_response()`、`PredictionSummary.vue` | 用一个真实 MP3 对比固定模拟结果和正式置信度。解释为什么模型输出 38 类、Excel 只有 6 项时依旧可以正确给出库外标签。说明模型命中、当前账号持有、剩余弹药三个字段的来源。 |
| 7. 追踪会话切换和异步回包 | `App.vue` 的 `setPlayer()`、`predictionSession`、`refreshPlayerInventory()`，`useRequestState.ts` 和 `AudioWorkspace.vue` | 用“旧账号的请求在新账号登录后才返回”模拟时序，说清 `sessionId` 和 `requestId` 各自防什么，并指出这些是前端状态保护。 |
| 8. 公开说明当前进度 | `add_history()/get_history()`、`backend/audio.py`、`backend/players.py`、`system_status()` 和 `doc/A_TODO.md` | 用一条时间线指出管理层可实现的现有记录、HTTP 的断点和缺少的 Vue 面板。能列出本轮实测、既有记录和课程尚未证实的拓展项。 |

建议安排三轮。第一轮只追启动、登录与库存。第二轮拿共同录音走完上传与 B/C 交接。第三轮用下面的问题检验自己，并现场解释失败分支。每轮都让我先复述调用链，再纠正遗漏的文件、参数或返回值。

### 10.2 答辩常问与回答要点

| 可能会被问到 | 可以回答 |
| --- | --- |
| A 的核心工作是什么？ | 我负责 Vue 页面、FastAPI 应用、武器目录和玩家库存、标签映射、接口与联调。B 提供音频图表和同流程特征，C 提供训练、评估和单文件推理。 |
| 为什么用三个编号？ | 武器编号连接 Excel 和库存，课程标签由模型原样输出并查映射；玩家编号标识账号。上传 UUID 标识本次临时文件，历史 ID 用于跨账号记录编号。 |
| 账号切换如何避免旧结果覆盖？ | 服务端 Cookie 查到当前账号，库存接口检查路径账号。Vue 用会话代次和请求编号拦截晚到的结果，库存读取再检查开始请求时的玩家对象。 |
| 怎么证明网页真正调用了模型？ | 正式路由拿真实的 `audio_id` 查临时文件，校验模型对，提取 36 列，返回 `model_name="KNN_basic_mfcc"` 与置信度。本轮实际样本经测试为 `m4`。模拟模型名是 `mock`，始终固定输出。 |
| 预测为何不改库存？ | 当前做的是把识别标签查成目录武器，再读取自己的库存用于显示。添加、设弹药、移除由独立库存请求完成。 |
| 什么时候武器项是 `null`？ | `nogun`、无映射标签或映射指向目录中缺失编号时，预测仍可成功，A 返回 `weapon=null` 并保留原始标签。 |
| 历史为什么不能演示网页查询？ | 已实现管理器内的编号、写盘、重启恢复和按玩家读回；预测路由尚未调用写入，查询路由仍 `501`，前端还没有面板。 |
| 如何评价当前模型？ | 正式 KNN + MFCC 测试准确率 85.42%、Macro F1 82.80%，按训练内 CV Macro F1 选中。录音来源组未确认，单例置信度也未经校准。 |

### 10.3 可一并发给辅导 GPT 的指令

> 我是成员 A。请以本文为项目快照，按第 10.1 节逐阶段辅导，每次只讲一条可验证的调用链。先让我口头预测输入和输出，再结合本文的真实代码讲解，并让我在不看稿的情况下复述。涉及历史、武器目录写入、玩家列表时沿用本文的实际实现状态和教师要求证据边界。结尾模拟答辩追问，要求我分别从 Vue、FastAPI、管理层、B 和 C 说明自己的工作与交接关系。
