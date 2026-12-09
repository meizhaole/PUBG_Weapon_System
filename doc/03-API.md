# 前后端 HTTP 接口 V2.0

Vue 通过同源路径 `/api/v2` 请求 FastAPI。开发时由 Vite 将该路径转发到 `http://127.0.0.1:8000`，启动方式见 [README.md](../README.md)。FastAPI 提供 `/docs`、`/redoc` 和 `/openapi.json`，这里同时记录尚未实现的接口契约。字段定义见 [04-DATA_SCHEMA.md](04-DATA_SCHEMA.md)。

## 1. 请求与响应

上传使用 `multipart/form-data`。有请求体的其他接口使用 `application/json`。下文路径均相对于 `/api/v2`。

玩家详情、库存和历史只对本人开放。浏览器使用同源请求并携带会话 Cookie。Vue 登录后开放工作台。HTTP 接口允许匿名读取武器目录、上传音频、提取特征、获取图表及执行模拟或正式识别。目录写入仍需要已获授权的登录账号。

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
| `GET /weapons` | 可选查询参数 `sort_by`、`descending` | `200`，`Weapon[]` | 已接入，从当前目录读取并排序 |
| `GET /weapons/{weapon_id}` | 整数路径参数 `weapon_id` | `200`，`Weapon` | 可联调，编号查不到返回 `404` |
| `POST /weapons` | JSON `{weapon_id, weapon_name, damage?, category?, fire_rate?}` | `201`，`Weapon` | 已接入，需要目录写权限 |
| `PATCH /weapons/{weapon_id}` | JSON，至少传一项 `weapon_name`、`damage`、`category`、`fire_rate` | `200`，更新后的完整 `Weapon` | 已接入，需要目录写权限 |
| `DELETE /weapons/{weapon_id}` | 整数路径参数 `weapon_id` | `200`，`data` 为 `null` | 已接入，需要目录写权限 |
| `POST /auth/login` | JSON `{player_id, password}`，密码长度为 1 至 128 个字符 | `200`，`Player`，设置会话 Cookie | 已接入 |
| `GET /auth/me` | 当前会话 | `200`，`Player` | 已接入 |
| `POST /auth/logout` | 当前会话 | `200`，`data` 为 `null`，清除会话 Cookie | 已接入 |
| `GET /players` | 无 | `200`，`Player[]` | 预留，当前 `501` |
| `POST /players` | JSON `{nickname, password}`，昵称去掉首尾空白后为 1 至 64 个字符，密码长度为 1 至 128 个字符 | `201`，`Player`，编号由系统分配 | 已接入，创建后可用新编号登录 |
| `GET /players/{player_id}` | 当前玩家编号 | `200`，`Player` | 已接入 |
| `GET /players/{player_id}/inventory` | 当前玩家编号 | `200`，`Inventory` | 已接入 |
| `PUT /players/{player_id}/inventory/{weapon_id}` | JSON `{ammo}`，`0` 至 `9007199254740991` 的整数 | `200`，更新后的完整 `Inventory` | 已接入，添加武器或设置弹药数 |
| `DELETE /players/{player_id}/inventory/{weapon_id}` | 当前玩家编号和待移除武器编号 | `200`，更新后的完整 `Inventory` | 已接入 |
| `GET /players/{player_id}/history` | 当前登录玩家编号 | `200`，`HistoryRecord[]`，无历史时为空数组 | 已接入，按历史编号降序 |

表中待接入和预留项的成功结果为计划契约。`player_id` 由 `2026` 和紧随其后的四个 ASCII 数字组成。

### 系统状态

`api_version` 为字符串 `"2.0"`。`capabilities` 的状态为 `"available"` 或 `"pending"`。

| 状态 | 字段 |
| --- | --- |
| `available` | `upload`、`mock_prediction`、`audio_features`、`audio_charts`、`weapon_catalog`、`weapon_management`、`players`、`inventory`、`history` |

`prediction` 在已部署模型通过读取、提取器版本和配对校验时为 `available`，其余情况为 `pending`。能力状态描述后端实现情况。目录写入和本人历史仍按每次请求的会话鉴权。

### 玩家登录

1. 新玩家用 `POST /players` 提交昵称和密码。后端分配玩家编号，并返回初始库存为空的 `Player`。创建完成后，使用新编号和创建时设置的密码登录。
2. `POST /auth/login` 核对编号和密码，成功后返回 `Player`，并设置会话 Cookie `pubg_session`，属性为 `HttpOnly`、`SameSite=Strict`、`Path=/api/v2`。前端用 `GET /auth/me` 恢复当前玩家，随后使用该玩家的编号读写库存。
3. 切换玩家时退出当前账号，再登录另一账号。`POST /auth/logout` 清除会话。FastAPI 重启后需要重新登录，已保存的账号和库存仍从状态文件恢复。

后端对玩家详情、库存读写和历史查询均核对会话所属的玩家编号。[玩家字段](04-DATA_SCHEMA.md#player)

### 演示账号与库存

首次初始化课堂演示数据前，将完整的课程表放到 `data/Arms.xlsx`。FastAPI 在没有本地状态文件时准备以下两个账号。库存账号从课程目录的每个武器类别选一把，供添加、移除和切换验收。

| 账号 | 演示密码 | 初始库存 | 查看 M416 时 |
| --- | --- | --- | --- |
| `20260001` | `666666` | M249（轻机枪）50 发、M416（突击步枪）30 发、98K（栓动狙击步枪）5 发 | 已持有，剩余 30 发 |
| `20260002` | `666666` | `{}` | 未持有 |

登录 `20260002` 后，可以从武器目录添加 M416。请求 `PUT /players/20260002/inventory/2` 并传入 `{"ammo": 30}`，初始为空时响应为 `{"data": {"2": 30}}`。再次提交会把它的弹药数设置为传入值。传入 `0` 表示仍持有该武器，弹药为零。用 `DELETE /players/20260002/inventory/2` 移除持有记录。目录缺失的旧库存项也可按编号移除，重复移除时返回当前库存。切换到 `20260001` 后，可以独立查看该玩家的库存。库存变更会保存到 `data/state.json`。

启动时课程表缺少预配条目，后端只在内存准备能从目录查到的预配项。建议补齐课程表后再创建玩家或改动库存。已有状态文件以保存的数据为准。

### 武器目录管理

列表和详情支持访客访问。`GET /weapons` 的 `sort_by` 可取 `weapon_id`、`weapon_name`、`damage`、`fire_rate`，默认 `weapon_id`。传 `descending=true` 可降序，默认 `false`。名称以 `casefold()` 排序，名称、伤害或射速并列时按编号升序。伤害和射速的空值在两种方向中均排最后。

新增需要正整数 `weapon_id` 和去掉首尾空白后非空的 `weapon_name`。`damage` 接受非负整数，`category` 接受字符串，`fire_rate` 接受非负有限数值。这三个字段可省略或传 `null`。编号 1 至 6 为课程保留编号，现有目录、库存、标签映射或历史中已被引用的编号均不能用于新增。

修改时只传要更新的属性。`damage`、`category`、`fire_rate` 传 `null` 可清空，`weapon_name` 必须是非空字符串。空对象、`weapon_id` 和未知字段返回 `422 VALIDATION_ERROR`。删除前检查所有玩家的库存，保留零弹药的库存项也会阻止删除。删除成功后，现有识别历史与标签映射继续保留。当映射对应的目录项缺失时，预测的 `weapon` 为空。目录变更保存在 `data/state.json`，重新启动后恢复。

#### 写入权限

`POST`、`PATCH`、`DELETE` 使用同一个会话 Cookie，只允许启动时已授权的玩家账号。FastAPI 进程读取环境变量 `PUBG_CATALOG_ADMIN_IDS`，接受用逗号分隔的玩家编号。默认名单为空，只有启动时已存在的账号才能纳入名单。未登录或会话失效时返回 `401 UNAUTHENTICATED`，已登录但没有全局目录写权限时返回 `403 FORBIDDEN`。

登录后可在 Vue 的「武器目录」浏览、排序和打开「维护目录」，每次写入由 FastAPI 鉴权。收到 `403` 后，页面提示当前账号无写入权限，本次登录仍可查询和排序。删除需要二次确认。收到 `409 WEAPON_IN_INVENTORY` 时保留条目并提示库存冲突。写入成功后重新读取当前排序的目录，库存选项和历史中的武器名称随目录更新。页面可维护的编号上限为 JavaScript 安全整数上限 `9007199254740991`。

部署者先创建专用账号，再在启动 FastAPI 的 PowerShell 中设置变量并重启服务。下面的编号仅为示例，实际使用专用账号的编号。课堂演示密码公开，演示账号适合验证本人库存流程。

~~~powershell
$env:PUBG_CATALOG_ADMIN_IDS = '20260003,20260004'
~~~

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

`audio_id` 是服务端生成的 UUID v4，后续请求通过它引用临时文件。FastAPI 正常关闭时清理临时文件和原名索引，重启后需重新上传。`filename` 取原始文件名的最后一段，供页面展示与写入历史。

### 模拟与正式预测

`prediction` 保留 Python `PredictionResult` 的字段名与类型。`weapon` 是通过识别标签和标签映射查到的 `Weapon`。库外标签、`nogun` 或映射对应的目录项已删除时，`weapon` 为 `null`。模拟接口调用 `mock_prediction()`，系统存在课程 M416 记录时得到以下响应。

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

前端匹配到 `weapon` 后显示名称、编号、类别、伤害和已录入的射速，有对应素材时也显示照片。类别和伤害为空时显示「未录入」。前端用 `weapon_id` 匹配当前玩家库存，显示持有情况和剩余弹药。模拟识别只查询库存。

正式接口接收 `{audio_id}`，查找上传文件并调用 `predict_mp3()`。安装共享环境并 [成对部署](../README.md#部署正式模型) 后，预测成功时返回 `200`。缺少任一模型文件时返回 `501`，模型校验或预测失败时返回 `422`。

### 本人识别历史

正式预测开始时，后端从请求会话绑定玩家身份。预测成功后，后端用该身份、上传索引中的文件名及模型原始标签写入历史，再返回原有的 `{prediction, weapon}`。同一个 `audio_id` 重复执行，每次成功各保存一条。库外标签、`nogun` 和映射对应目录项已删除时，历史保留原标签，`weapon_id` 为 `null`。访客或会话失效仍可正式预测。访客、模拟识别及失败请求均无个人历史写入。历史保存失败时，当前正式请求返回 `500 INTERNAL_ERROR`。

`GET /players/{player_id}/history` 只返回登录玩家本人的六字段记录，按 `history_id` 降序。无历史时响应为 `{"data":[]}`。FastAPI 重启后需重新登录，已保存的历史可继续查询。旧记录缺失的 `audio_file`、`dataset_label`、`recognized_at` 返回空字符串，缺失的 `weapon_id` 返回 `null`。[历史字段](04-DATA_SCHEMA.md#historyrecord)

Vue 在登录、恢复会话和本人正式预测成功后查询历史。预测结果的 `weapon` 为 `null` 时也会刷新。页面用记录中的 `weapon_id` 从当前目录补充名称，目录缺少该条目时仍显示原武器编号。识别时间按服务器保存的文本展示。退出或切换账号会清除旧历史和预测结果，会话变化前发起的旧请求也无法覆盖新账号页面。

### 音频特征与 ECharts 序列

特征提取可以省略请求体或传 `{}`，此时选择 `basic`。传入 `feature_set` 时可选 `"basic"` 或 `"basic_mfcc"`。成功响应见 [AudioFeatures](04-DATA_SCHEMA.md#audiofeatures)。

Vue 的特征下拉框只传给特征提取接口，分别返回 10 维和 36 维。正式预测请求继续只传 `audio_id`，由 C 按部署的模型元数据决定模式和有序列。

图表接口返回时域波形和单边幅度频谱，每组最多 4096 点。超出上限时保留首尾和各区间的极值，幅值沿用音频模块的计算口径。坐标定义见 [AudioCharts](04-DATA_SCHEMA.md#audiocharts)。

## 3. 异常处理

| HTTP 状态 | `error.code` | 场景 |
| --- | --- | --- |
| `400`、`404`、`405` 等 | `HTTP_ERROR` | 框架报告的 HTTP 错误，例如 Multipart 边界无效、路径未注册或请求方法不匹配。 |
| `401` | `INVALID_CREDENTIALS` | 编号或登录密码错误。 |
| `401` | `UNAUTHENTICATED` | 当前会话缺失或已经失效。 |
| `403` | `FORBIDDEN` | 试图访问其他玩家的详情、库存或历史，或无全局目录写权限。 |
| `404` | `AUDIO_NOT_FOUND` | `audio_id` 格式有效但无对应上传，或临时上传已失效。 |
| `404` | `WEAPON_NOT_FOUND` | 查询、修改或删除目录条目，或添加、更新库存时，指定武器编号在目录中不存在。 |
| `409` | `PLAYER_ID_EXHAUSTED` | 可分配的玩家编号已经用完。 |
| `409` | `WEAPON_ID_CONFLICT` | 新增使用了保留或已占用的武器编号。 |
| `409` | `WEAPON_IN_INVENTORY` | 至少一个玩家的库存仍持有待删除的武器。 |
| `413` | `AUDIO_TOO_LARGE` | 文件超过 20 MiB。 |
| `415` | `UNSUPPORTED_AUDIO_FORMAT` | 文件扩展名不符合上传约定。 |
| `422` | `VALIDATION_ERROR` | JSON、Multipart 字段或查询、路径参数缺失，或类型、格式不符。 |
| `422` | `EMPTY_AUDIO` | 上传内容为空。 |
| `422` | `AUDIO_READ_FAILED`、`INVALID_AUDIO` | B 的音频处理报告读文件失败或音频无效。 |
| `422` | `PREDICTION_FAILED` | C 的函数返回可预期的正式预测失败。 |
| `500` | `INTERNAL_ERROR` | 服务发生非预期异常，例如目录或历史保存失败。 |
| `501` | `NOT_IMPLEMENTED` | 正式模型或元数据文件缺失，或请求了尚未接入的功能，例如全体玩家列表。 |

调用方根据 HTTP 状态处理失败，显示 `error.message`，可按 `error.code` 给出针对性提示。正式预测接口不会用模拟响应代替实际预测。
