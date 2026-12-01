# 前后端 HTTP 接口 V2.0

Vue 通过同源路径 `/api/v2` 请求 FastAPI。开发时由 Vite 将该路径转发到 `http://127.0.0.1:8000`，启动方式见 [README.md](README.md)。FastAPI 提供 `/docs`、`/redoc` 和 `/openapi.json`，这里同时记录尚未实现的接口契约。字段定义见 [DATA_SCHEMA.md](DATA_SCHEMA.md)。

## 1. 请求与响应

上传使用 `multipart/form-data`。有请求体的其他接口使用 `application/json`。下文路径均相对于 `/api/v2`。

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
| `POST /predictions` | JSON `{audio_id}` | `200`，`{prediction, weapon}` | 待 C 正式预测，当前 `501` |
| `POST /audio/{audio_id}/features` | 可省略 JSON 请求体，或传 `{feature_set}` | `200`，`{feature_set, features}` | 待 B 特征提取，当前 `501` |
| `GET /audio/{audio_id}/charts` | 路径参数 `audio_id` | `200`，`{waveform, spectrum}` | 待图表数据接入，当前 `501` |
| `GET /weapons` | 无 | `200`，`Weapon[]` | 可联调，读取课程 Excel |
| `GET /weapons/{weapon_id}` | 整数路径参数 `weapon_id` | `200`，`Weapon` | 可联调，编号查不到返回 `404` |
| `POST /weapons` | 计划传完整 `Weapon` | `201`，`Weapon` | 预留，当前 `501` |
| `PATCH /weapons/{weapon_id}` | 计划传要更新的 `weapon_name`、`damage`、`category`、`fire_rate` | `200`，`Weapon` | 预留，当前 `501` |
| `DELETE /weapons/{weapon_id}` | 整数路径参数 `weapon_id` | `200`，`data` 为 `null` | 预留，当前 `501` |
| `GET /players` | 无 | `200`，`Player[]` | 预留，当前 `501` |
| `POST /players` | 计划传 JSON `{nickname}` | `201`，`Player`，编号由系统分配 | 预留，当前 `501` |
| `GET /players/{player_id}` | 字符串路径参数 `player_id` | `200`，`Player` | 预留，当前 `501` |
| `GET /players/{player_id}/inventory` | 字符串路径参数 `player_id` | `200`，`Inventory` | 预留，当前 `501` |
| `PUT /players/{player_id}/inventory/{weapon_id}` | 计划传 JSON `{ammo}`，整数且大于等于 0 | `200`，更新后的 `Inventory` | 预留，当前 `501` |
| `GET /players/{player_id}/history` | 字符串路径参数 `player_id` | `200`，`HistoryRecord[]` | 预留，当前 `501` |

表中待接入和预留项的成功结果为计划契约。预留管理路由目前会校验路径参数格式，`player_id` 由 `2026` 和紧随其后的四个 ASCII 数字组成。请求体的业务校验随功能接入。

### 系统状态

`api_version` 为字符串 `"2.0"`。`capabilities` 的状态为 `"available"` 或 `"pending"`。

| 状态 | 字段 |
| --- | --- |
| `available` | `upload`、`mock_prediction`、`weapon_catalog` |
| `pending` | `prediction`、`audio_features`、`audio_charts`、`weapon_management`、`players`、`inventory`、`history` |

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
      "category": null,
      "fire_rate": null
    }
  }
}
~~~

正式接口按上传编号查找文件并调用 `predict_mp3()`。本阶段正式预测和历史写入均待接入。接入玩家关联后，A 在正式预测成功且已核对 `player_id` 时写入历史。模拟结果与预测失败均不写入历史。

### 音频特征与 ECharts 序列

特征提取可以省略请求体或传 `{}`，此时选择 `basic`。传入 `feature_set` 时可选 `"basic"` 或 `"basic_mfcc"`。成功响应见 [AudioFeatures](DATA_SCHEMA.md#audiofeatures)。

图表接口为 ECharts 预留时域波形和单边幅度频谱的坐标序列。图表接入需与 B 确认取样和幅值口径。独立 Streamlit 工具继续使用 `plot_audio()` 返回的两张 Matplotlib 图。坐标定义见 [AudioCharts](DATA_SCHEMA.md#audiocharts)。

## 3. 异常处理

| HTTP 状态 | `error.code` | 场景 |
| --- | --- | --- |
| `400`、`404`、`405` 等 | `HTTP_ERROR` | 框架报告的 HTTP 错误，例如 Multipart 边界无效、路径未注册或请求方法不匹配。 |
| `404` | `AUDIO_NOT_FOUND` | `audio_id` 格式有效但无对应上传，或临时上传已失效。 |
| `404` | `WEAPON_NOT_FOUND` | 指定武器编号在目录中不存在。 |
| `413` | `AUDIO_TOO_LARGE` | 文件超过 20 MiB。 |
| `415` | `UNSUPPORTED_AUDIO_FORMAT` | 文件扩展名不符合上传约定。 |
| `422` | `VALIDATION_ERROR` | JSON、Multipart 字段或路径参数缺失或类型、格式不符。 |
| `422` | `EMPTY_AUDIO` | 上传内容为空。 |
| `422` | `AUDIO_READ_FAILED`、`INVALID_AUDIO` | B 的音频处理报告读文件失败或音频无效。 |
| `422` | `PREDICTION_FAILED` | C 的函数返回可预期的正式预测失败。 |
| `500` | `INTERNAL_ERROR` | 服务发生非预期异常。 |
| `501` | `NOT_IMPLEMENTED` | 当前功能待接入。 |

调用方根据 HTTP 状态处理失败，显示 `error.message`，可按 `error.code` 给出针对性提示。正式预测接口不会用模拟响应代替实际预测。
