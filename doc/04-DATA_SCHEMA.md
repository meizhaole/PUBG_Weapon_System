# 统一数据结构 V2.0

V2.0 统一 Python、HTTP JSON 和前端 TypeScript 的字段结构。课程数据的编号、武器名称、原始标签与状态文件沿用原项目 ID 与标签规范 V1.0。HTTP 路由见 [03-API.md](03-API.md)。

## 1. 武器与标签

### Weapon

| 字段 | Python | JSON | 含义 |
| --- | --- | --- | --- |
| `weapon_id` | `int` | 整数 | 课程 `data/Arms.xlsx` 的 `Number`，用于查库和关联库存。 |
| `weapon_name` | `str` | 字符串 | 展示 Excel `Name` 原文。 |
| `damage` | `int \| None` | 整数或 `null` | Excel `Damage`。 |
| `category` | `str \| None` | 字符串或 `null` | 武器类别，未录入时为空。 |
| `fire_rate` | `float \| None` | 数字或 `null` | 射速，未录入时为空。 |

Excel 缺失的属性保留空值，界面显示“未录入”。

| `weapon_id` | `weapon_name` | 原始标签 |
| --- | --- | --- |
| 1 | M249 | `m249` |
| 2 | M416 | `m4` |
| 3 | M16A4 | `m16` |
| 4 | AUG | `aug` |
| 5 | AKM | `ak` |
| 6 | 98K | `kar` |

`config/label_map.json` 中的 `label_map` 是原始标签到整数武器编号的映射，由 A 维护、B 和 C 一起核对。例如 `"m4": 2`；`kar` 使用编号 `6`，展示名称为 `98K`。

### 课程标签

`data/train_selected_features.csv` 有 1,317 条，`data/test_selected_features.csv` 有 878 条，两份 `weapon` 列均包含同样的 38 类。课程文件名复用这些原始标签。

~~~text
ak, aug, awm, dbs, deagle, dp, g36c, gro, k2, kar, m16, m24, m249,
m4, mini, mk, nogun, p18c, p1911, p90, p92, pp, pump, qbu, qbz, r1895,
r45, s12k, scar, sks, slr, tomy, ump, uzi, vec, verl, vss, win
~~~

B 提取特征、C 训练与预测时保留全 38 类，包括 `nogun`。C 通过 `PredictionResult.label` 返回原始标签，A 写历史时使用 `dataset_label`。

| 预测标签 | 展示 | 正式识别成功时的历史 `weapon_id` |
| --- | --- | --- |
| `m4` | M416，可查询当前玩家的库存。 | `2` |
| `kar` | 98K，可查询当前玩家的库存。 | `6` |
| `dbs` 等库外标签 | 武器库暂无资料。 | `null` |
| `nogun` | 未识别到枪声。 | `null` |

### PredictionResult

| 字段 | Python | JSON | 成功 | 失败 |
| --- | --- | --- | --- | --- |
| `ok` | `bool` | 布尔 | `true` | `false` |
| `label` | `str \| None` | 字符串或 `null` | 非空原始标签，例如 `m4` 或 `nogun` | `null` |
| `confidence` | `float \| None` | 数字或 `null` | 模型明确提供概率时，取预测类别对应的值，范围 [0, 1]；其余为空 | `null` |
| `model_name` | `str \| None` | 字符串或 `null` | 已选模型名，模拟为 `mock` | `null` |
| `error` | `str \| None` | 字符串或 `null` | `null` | 简短可读的失败信息 |

模拟结果固定为 `m4`、模型名 `mock` 和空置信度。HTTP 预测成功时在 `data.prediction` 嵌入这一结构，并在 `data.weapon` 返回可选的武器详情。

## 2. 玩家与库存

### Player

| 字段 | Python | JSON | 含义 |
| --- | --- | --- | --- |
| `player_id` | `str` | 字符串 | 系统创建玩家时分配，`2026` 加四位递增序号，如 `"20260001"`。 |
| `nickname` | `str` | 字符串 | 玩家昵称。 |
| `inventory` | `dict[int, int]` | `Inventory` 对象 | 按武器编号记录当前弹药数，初始为空对象。 |

`player_id` 分配后固定，重启后沿用状态文件中的下一序号。四位序号从 `0001` 开始，分配完 `9999` 后提示已用完。

待接入的课堂登录页沿用这个编号作为查询输入。后端查到玩家后，页面使用返回的 `player_id` 和 `nickname` 来标记当前玩家。库存对象和历史记录按同一个编号关联。[玩家登录流程](03-API.md#玩家登录)

### Inventory

`Inventory` 的 JSON 键为整型武器编号的字符串形式，值为非负整数弹药数。例如 `{"2": 120}` 表示玩家持有 2 号武器并剩余 120 发弹药。持有的武器耗尽时仍保留对应键并将值记为 0，键缺失表示未持有。Python 载入状态时将 JSON 键还原为整数。

## 3. 历史与状态文件

### HistoryRecord

| 字段 | Python | JSON | 含义 |
| --- | --- | --- | --- |
| `history_id` | `int` | 整数 | 系统自增编号，从 1 开始，跨玩家、跨重启继续递增。 |
| `player_id` | `str` | 字符串 | 关联玩家的固定编号。 |
| `audio_file` | `str` | 字符串 | 上传时的原始文件名。 |
| `dataset_label` | `str` | 字符串 | C 返回的原始预测标签。 |
| `weapon_id` | `int \| None` | 整数或 `null` | 已查到的武器编号，库外或 `nogun` 为空。 |
| `recognized_at` | `str` | 字符串 | 服务端本地时间，格式 `YYYY-MM-DD HH:MM:SS`。 |

成功的正式预测在关联玩家后保存原始标签。重复识别同一个 MP3，每次成功各分配一个 `history_id`。模拟、文件读取失败和预测失败均不产生历史记录。

### data/state.json

原状态文件格式按下例保留。本阶段状态读写待接入。接入时将玩家和历史与各自的下一编号一起保存。原约定示例中的武器记录可以只存编号和名称，缺失属性按空值处理。

~~~json
{
  "next_player_seq": 2,
  "next_history_id": 2,
  "weapons": {
    "2": {"weapon_id": 2, "weapon_name": "M416"},
    "5": {"weapon_id": 5, "weapon_name": "AKM"}
  },
  "players": {
    "20260001": {
      "player_id": "20260001",
      "nickname": "Player1",
      "inventory": {"2": 120, "5": 90}
    }
  },
  "history": [
    {
      "history_id": 1,
      "player_id": "20260001",
      "audio_file": "m4_10m_front_001.mp3",
      "dataset_label": "m4",
      "weapon_id": 2,
      "recognized_at": "2026-11-30 10:00:00"
    }
  ]
}
~~~

## 4. HTTP 音频字段

### AudioUpload

| 字段 | JSON | 含义 |
| --- | --- | --- |
| `audio_id` | UUID 字符串 | V2.0 新增的临时上传标识，由 FastAPI 生成，限当前进程内使用。 |
| `filename` | 字符串 | 上传文件名，用于显示及后续的 `audio_file`。 |
| `size_bytes` | 整数 | 实际写入的字节数。 |

上传字段只用于 HTTP 临时文件交接。历史的音频字段继续保存 `audio_file`。

### AudioFeatures

| 字段 | Python | TypeScript | 含义 |
| --- | --- | --- | --- |
| `feature_set` | `FeatureSet` | `'basic' \| 'basic_mfcc'` | 本次分析选择的特征集合。 |
| `features` | `dict[str, float]` | `Record<string, number>` | 特征名到有限数字的对象，键沿用 B 的接口列名。 |

列名及统计含义见 [02-INTERFACE.md](02-INTERFACE.md#特征提取)。

### AudioCharts

| 字段 | Python | TypeScript | 含义 |
| --- | --- | --- | --- |
| `waveform` | `list[tuple[float, float]]` | `[number, number][]` | 二元点由秒和时域幅度组成，按时间升序排列。 |
| `spectrum` | `list[tuple[float, float]]` | `[number, number][]` | 二元点由赫兹和单边频谱幅值组成，按频率升序排列。 |

JSON 以二元素数组表示每个点。坐标均为有限数字，可直接交给 ECharts 折线序列。特征与图表字段均为预留的成功数据，接入状态见 [03-API.md](03-API.md)。
