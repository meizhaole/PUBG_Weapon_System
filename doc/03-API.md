# 前后端 HTTP 接口 V2.0

Vue 通过同源路径 `/api/v2` 请求 FastAPI。开发时由 Vite 将该路径转发到 `http://127.0.0.1:8000`，启动方式见 [README.md](../README.md)。FastAPI 提供 `/docs`、`/redoc` 和 `/openapi.json`，这里同时记录尚未实现的接口契约。字段定义见 [04-DATA_SCHEMA.md](04-DATA_SCHEMA.md)。

## 1. 请求与响应

上传使用 `multipart/form-data`。有请求体的其他接口使用 `application/json`。下文路径均相对于 `/api/v2`。

玩家详情和库存接口需要登录。浏览器使用同源请求，由浏览器携带会话 Cookie。其余已接入的上传、模拟识别和武器目录接口也可在访客模式下使用。

成功响应以 `data` 包装结果。路由表中的类型指 `data` 内部的值。失败响应以 `error` 包装错误，`code` 用于程序判断，`message` 用于页面提示。参数校验错误另有 `details` 数组，每项含 `location`（字符串或整数数组）、`message` 和 `type`。

~~~json
{
  "error": {
    "code": "NOT_IMPLEMENTED",
    "message": "功能尚未接入。"
  }
}
~~~

## 2. 路由与当前状态

| 方法与路径 | 请求参数 | 成功结果 | 当前状态 |
| --- | --- | --- | --- |
| `GET /status` | 无 | `200`，`{api_version, capabilities}` | 可联调 |
| `POST /audio` | Multipart 字段 `file` | `201`，`{audio_id, filename, size_bytes}` | 可联调 |
| `POST /predictions/mock` | 无 | `200`，`{prediction, weapon}` | 可联调，固定模拟 |
| `POST /predictions` | JSON `{audio_id}` | `200`，`{prediction, weapon}` | 已接入，缺少任一模型文件时返回 `501` |
| `POST /audio/{audio_id}/features` | 可省略 JSON 请求体，或传 `{feature_set}` | `200`，`{feature_set, features}` | 已接入，支持 `basic` 和 `basic_mfcc` |
| `GET /audio/{audio_id}/charts` | 路径参数 `audio_id` | `200`，`{waveform, spectrum}` | 已接入，提供 ECharts 坐标 |
| `GET /weapons` | 无 | `200`，`Weapon[]` | 可联调，读取课程 Excel |
| `GET /weapons/{weapon_id}` | 整数路径参数 `weapon_id` | `200`，`Weapon` | 可联调，编号查不到返回 `404` |
| `POST /weapons` | 计划传完整 `Weapon` | `201`，`Weapon` | 预留，当前 `501` |
| `PATCH /weapons/{weapon_id}` | 计划传要更新的 `weapon_name`、`damage`、`category`、`fire_rate` | `200`，`Weapon` | 预留，当前 `501` |
| `DELETE /weapons/{weapon_id}` | 整数路径参数 `weapon_id` | `200`，`data` 为 `null` | 预留，当前 `501` |
| `POST /auth/login` | JSON `{player_id, password}`，密码长度为 1 至 128 个字符 | `200`，`Player`，设置会话 Cookie | 已接入 |
| `GET /auth/me` | 当前会话 | `200`，`Player` | 已接入 |
| `POST /auth/logout` | 当前会话 | `200`，`data` 为 `null`，清除会话 Cookie | 已接入 |
| `GET /players` | 无 | `200`，`Player[]` | 预留，当前 `501` |
| `POST /players` | JSON `{nickname, password}`，昵称去掉首尾空白后为 1 至 64 个字符，密码长度为 1 至 128 个字符 | `201`，`Player`，编号由系统分配 | 已接入，创建后可用新编号登录 |
| `GET /players/{player_id}` | 当前玩家编号 | `200`，`Player` | 已接入 |
| `GET /players/{player_id}/inventory` | 当前玩家编号 | `200`，`Inventory` | 已接入 |
| `PUT /players/{player_id}/inventory/{weapon_id}` | JSON `{ammo}`，`0` 至 `9007199254740991` 的整数 | `200`，更新后的完整 `Inventory` | 已接入，添加武器或设置弹药数 |
| `DELETE /players/{player_id}/inventory/{weapon_id}` | 当前玩家编号和待移除武器编号 | `200`，更新后的完整 `Inventory` | 已接入 |
| `GET /players/{player_id}/history` | 字符串路径参数 `player_id` | `200`，`HistoryRecord[]` | 预留，当前 `501` |

表中待接入和预留项的成功结果为计划契约。`player_id` 由 `2026` 和紧随其后的四个 ASCII 数字组成。

### 系统状态

`api_version` 为字符串 `"2.0"`。`capabilities` 的状态为 `"available"` 或 `"pending"`。

| 状态 | 字段 |
| --- | --- |
| `available` | `upload`、`mock_prediction`、`audio_features`、`audio_charts`、`weapon_catalog`、`players`、`inventory` |
| `pending` | `weapon_management`、`history` |

`prediction` 在已部署模型通过读取、提取器版本和配对校验时为 `available`，其余情况为 `pending`。

### 玩家登录

1. 新玩家用 `POST /players` 提交昵称和密码。后端分配玩家编号，并返回初始库存为空的 `Player`。创建完成后，使用新编号和创建时设置的密码登录。
2. `POST /auth/login` 核对编号和密码，成功后返回 `Player`，并设置会话 Cookie `pubg_session`，属性为 `HttpOnly`、`SameSite=Strict`、`Path=/api/v2`。前端用 `GET /auth/me` 恢复当前玩家，随后使用该玩家的编号读写库存。
3. 切换玩家时退出当前账号，再登录另一账号。`POST /auth/logout` 清除会话。FastAPI 重启后需要重新登录，已保存的账号和库存仍从状态文件恢复。

后端对玩家详情和库存读写均核对会话所属的玩家编号。[玩家字段](04-DATA_SCHEMA.md#player)

### 演示账号与库存

首次初始化课堂演示数据前，将完整的课程表放到 `data/Arms.xlsx`。FastAPI 在没有本地状态文件时准备以下两个账号。库存账号从课程目录的每个武器类别选一把，供添加、移除和切换验收。

| 账号 | 演示密码 | 初始库存 | 查看 M416 时 |
| --- | --- | --- | --- |
| `20260001` | `666666` | M249（轻机枪）50 发、M416（突击步枪）30 发、98K（栓动狙击步枪）5 发 | 已持有，剩余 30 发 |
| `20260002` | `666666` | `{}` | 未持有 |

登录 `20260002` 后，可以从武器目录添加 M416。请求 `PUT /players/20260002/inventory/2` 并传入 `{"ammo": 30}`，初始为空时响应为 `{"data": {"2": 30}}`。再次提交会把它的弹药数设置为传入值。传入 `0` 表示仍持有该武器，弹药为零。用 `DELETE /players/20260002/inventory/2` 移除持有记录。目录缺失的旧库存项也可按编号移除，重复移除时返回当前库存。切换到 `20260001` 后，可以独立查看该玩家的库存。库存变更会保存到 `data/state.json`。

启动时课程表缺少预配条目，后端只在内存准备能从目录查到的预配项。建议补齐课程表后再创建玩家或改动库存。已有状态文件以保存的数据为准。

### 音频上传

`file` 的扩展名须为 `.mp3`，大小写不敏感。要求文件非空，大小最多 20 MiB（20,971,520 字节）。这些检查在上传时执行，解码由后续音频处理接口负责。

成功返回示例

~~~json
{
  "data": {
    "audio_id": "19acc2c6-8dd9-4d4a-9e4b-8fbaa58cb21e",
    "filename": "example.mp3",
    "size_bytes": 1024
  }
}
~~~

`audio_id` 是服务端生成的 UUID v4，后续请求通过它引用临时文件。FastAPI 正常关闭时清理临时文件，重启后需重新上传。`filename` 取原始文件名的最后一段，供页面展示和后续历史记录使用。

### 模拟与正式预测

`prediction` 保留 Python `PredictionResult` 的字段名与类型。`weapon` 是通过识别标签和 `label_map` 查到的 `Weapon`，库外标签或 `nogun` 返回 `null`。模拟接口调用 `mock_prediction()`，课程表已放在 `data/` 目录时得到以下响应。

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

前端在登录后用返回的 `weapon_id` 匹配当前玩家库存，显示持有情况和剩余弹药。模拟识别只查询库存。

正式接口接收 `{audio_id}`，查找上传文件并调用 `predict_mp3()`。安装共享环境并 [成对部署](../README.md#部署正式模型) 后，预测成功时返回 `200`。缺少任一模型文件时返回 `501`，模型校验或预测失败时返回 `422`。

历史写入仍待接入。接入后，后端将在正式预测成功并核对当前玩家后保存玩家编号、上传原始文件名和模型返回的原始标签。[历史字段](04-DATA_SCHEMA.md#historyrecord)

### 音频特征与 ECharts 序列

特征提取可以省略请求体或传 `{}`，此时选择 `basic`。传入 `feature_set` 时可选 `"basic"` 或 `"basic_mfcc"`。成功响应见 [AudioFeatures](04-DATA_SCHEMA.md#audiofeatures)。

图表接口返回时域波形和单边幅度频谱，每组最多 4096 点。超出上限时保留首尾和各区间的极值，幅值沿用音频模块的计算口径。坐标定义见 [AudioCharts](04-DATA_SCHEMA.md#audiocharts)。

## 3. 异常处理

| HTTP 状态 | `error.code` | 场景 |
| --- | --- | --- |
| `400`、`404`、`405` 等 | `HTTP_ERROR` | 框架报告的 HTTP 错误，例如 Multipart 边界无效、路径未注册或请求方法不匹配。 |
| `401` | `INVALID_CREDENTIALS` | 编号或登录密码错误。 |
| `401` | `UNAUTHENTICATED` | 当前会话缺失或已经失效。 |
| `403` | `FORBIDDEN` | 试图访问其他玩家的详情或库存。 |
| `404` | `AUDIO_NOT_FOUND` | `audio_id` 格式有效但无对应上传，或临时上传已失效。 |
| `404` | `WEAPON_NOT_FOUND` | 查询武器详情或添加、更新库存时，指定武器编号在目录中不存在。 |
| `409` | `PLAYER_ID_EXHAUSTED` | 可分配的玩家编号已经用完。 |
| `413` | `AUDIO_TOO_LARGE` | 文件超过 20 MiB。 |
| `415` | `UNSUPPORTED_AUDIO_FORMAT` | 文件扩展名不符合上传约定。 |
| `422` | `VALIDATION_ERROR` | JSON、Multipart 字段或路径参数缺失或类型、格式不符。 |
| `422` | `EMPTY_AUDIO` | 上传内容为空。 |
| `422` | `AUDIO_READ_FAILED`、`INVALID_AUDIO` | B 的音频处理报告读文件失败或音频无效。 |
| `422` | `PREDICTION_FAILED` | C 的函数返回可预期的正式预测失败。 |
| `500` | `INTERNAL_ERROR` | 服务发生非预期异常。 |
| `501` | `NOT_IMPLEMENTED` | 正式模型或元数据文件缺失，或请求了尚未接入的功能。 |

调用方根据 HTTP 状态处理失败，显示 `error.message`，可按 `error.code` 给出针对性提示。正式预测接口不会用模拟响应代替实际预测。
