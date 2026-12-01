# 三人协作接口文档

版本 0.6 · 含项目 ID 与标签规范 V1.0

这个项目以课程 MP3 录音为输入，完成音频展示、分类预测、武器查询、玩家库存和历史记录。组员按下面的归属编辑文件。接口的签名、字段和错误约定变更时，由 A 更新本文档，B、C 同步修改并重跑联调用例。

## 1. 分工和调用关系

| 负责人 | 负责文件 | 交接内容 |
| --- | --- | --- |
| A · 界面与集成 | `app.py`、`weapon_manager.py`、`config/label_map.json` | 调用 B 显示音频图，调用 C 取得预测。管理武器、玩家、库存与历史。 |
| B · 音频和特征 | `audio_features.py` | 交给 A 两张图，交给 C 声学特征函数、批量特征表和特征配置说明。 |
| C · 模型与评估 | `train.py`、`predict.py` | 训练、评估并保存模型和特征元数据，向 A 提供单文件预测。 |

### 用一次上传 MP3 的过程认识三个接口

**接口就是双方约好的函数名、交进去的东西和拿回来的东西。** 例如，A 把一段录音的路径交给 B 的绘图函数，B 把两张图交还给 A。

下面假设组里已经放好一段名叫 `example.mp3` 的录音，正式流程会按这个顺序走。

1. **A 请 B 画图。** A 把录音路径交给 `plot_audio()`。B 返回波形图和频谱图，A 把它们放到页面上。
2. **A 请 C 识别。** A 把同一个录音路径交给 `predict_mp3()`。
3. **C 请 B 算特征。** C 把录音路径交给 `extract_features()`。B 返回一组数字，例如录音有多长、声音强度大概是多少。
4. **C 把结果交还给 A。** C 把 B 算出的数字送进训练好的模型。如果结果是 `m4`，A 就去武器表查出 M416，再处理当前玩家的库存和历史。

```text
A 的页面 ── 录音路径 ──▶ B 的绘图函数 ── 两张图 ──▶ A 的页面
A 的页面 ── 录音路径 ──▶ C 的预测函数
C 的预测 ── 录音路径 ──▶ B 的特征函数 ── 一组数字 ──▶ C 的预测
C 的预测 ── 识别结果 ──▶ A 的页面 ── m4 查库 ──▶ 显示 M416
```

C 的 `train.py` 在另一阶段运行。它提前用带标签的数据训练模型并保存到 `models/`，正式识别时由 `predict.py` 加载。

**现在可以先试哪一步？** 解压后按 [README](README.md) 启动页面，点击“运行模拟识别”。这一步可以直接看到 `m4` 和 M416，先熟悉第 4 步。前三步涉及的正式函数会由组员补上。下文出现的 `example.mp3` 是示例路径，联调时换成组里实际的录音。

## 2. 目录与环境

```text
PUBG_Weapon_System/
├── INTERFACE.md
├── README.md
├── app.py                    A · Streamlit 入口
├── weapon_manager.py         A · 目录、库存和历史
├── audio_features.py         B · 绘图与特征提取
├── train.py                  C · 训练、评估和保存产物
├── predict.py                C · 单条预测
├── config/
│   └── label_map.json
├── data/                     课程数据、录音与本地运行状态
├── models/                   模型和训练元数据
├── outputs/figures/          评估图与报告插图
├── tests/                    接口骨架测试
├── environment.yml
└── requirements.txt
```

项目以老师提供的 `requirements.txt` 为基础，保留课程的八项依赖，再加入 A 的 Streamlit 1.44.1 和 openpyxl 3.1.5。使用 Python 3.11 和现有 Conda 环境。正式模型交接时，B、C 记录实际使用的依赖版本。启动方法和课程文件放置位置见 [README](README.md)。

### MP3 从哪里来

| 场景 | MP3 放在哪里 | B、C 收到什么 |
| --- | --- | --- |
| A 的页面上传 | 用户从自己的电脑选文件。Streamlit 收到内容后，A 在运行程序的电脑上写一份临时 MP3。 | 同一个临时文件的本地路径。绘图和预测结束后，临时文件会自动清理。 |
| B、C 写脚本或批量处理 | 将课程录音放在项目内的 `data/gun_sound_v2/`，保留训练和测试两个子目录。 | 脚本从项目目录拼出的 MP3 路径。选择的是训练还是测试文件，由调用方决定。 |
| 发给组员 | ZIP 里有 Excel 和 CSV。组员已有原始录音时，每个人按同样的目录解压即可。 | 联调用同一段录音时，约好文件名和项目内的相对位置就够了。 |

A 的上传流程和 B、C 的脚本都可以调用同一个接口。`audio_path` 指的是 **Python 此时能读取的文件路径**。上传按钮负责把文件内容送到 A，A 负责临时落盘。上传的录音无需手动复制到 `data/`。

文档和组内交接用相对路径，例如 `data/gun_sound_v2/gun_sound_test/kar_0m_center_0552.mp3`。它不绑定任何人的盘符。若 B、C 的脚本可能从别的目录启动，可以在根目录的 Python 文件里这样拼路径，并用 `str(audio_path)` 传给接口。

```python
from pathlib import Path

project_dir = Path(__file__).resolve().parent
test_audio_dir = project_dir / "data" / "gun_sound_v2" / "gun_sound_test"
audio_path = test_audio_dir / "kar_0m_center_0552.mp3"
```

上传时的临时路径由 `app.py` 生成，组员写 `plot_audio()` 和 `predict_mp3()` 时直接使用传入的 `audio_path`。接入历史后，A 用上传时的原始文件名 `uploaded.name` 展示记录。

## 3. A 调用 B 绘图

```python
from matplotlib.figure import Figure

def plot_audio(audio_path: str) -> tuple[Figure, Figure]:
    ...
```

这句可以拆成四块。

| 写法 | 看成什么 |
| --- | --- |
| `def plot_audio(...)` | 定义一个叫 `plot_audio` 的函数。它由 B 写，A 调用。 |
| `audio_path: str` | 调用时传入一个文件路径。`str` 是字符串，例如 `"data/gun_sound_v2/gun_sound_test/example.mp3"`。 |
| `-> tuple[Figure, Figure]` | 调用完成后，按顺序拿回两个图对象。第一次出现的 `Figure` 来自上面的导入语句，可以先把它理解成“一张图”。 |
| 函数体里的 `...` | 正式绘图代码留给 B 填写。 |

**先练习怎么接两个返回值。** 下面能直接运行。两句文字只是用来练习，正式函数会返回两张图。

```python
def two_items():
    return "第一项", "第二项"


first, second = two_items()
print(first)   # 第一项
print(second)  # 第二项
```

**正式联调时，A 用同样的方法接图。** 这段展示的是 `app.py` 里调用绘图接口的核心几行，等 B 实现后就可以传入真实录音。

```python
import streamlit as st
from matplotlib import pyplot as plt

from audio_features import plot_audio

waveform, spectrum = plot_audio("data/gun_sound_v2/gun_sound_test/example.mp3")
st.pyplot(waveform)
st.pyplot(spectrum)
plt.close(waveform)
plt.close(spectrum)
```

### 正式交接约定

- `audio_path` 指向一个本地 MP3。返回顺序固定为时域波形图、单边幅度频谱图。横轴分别使用秒和赫兹。
- B 返回 Matplotlib `Figure`，绘图函数内不弹窗。A 用 `st.pyplot` 展示，随后关闭两个图对象。
- B 读取不到文件时抛出 `OSError`，文件为空、损坏或无法解码时抛出 `ValueError`。A 显示错误信息。

## 4. C 调用 B 提取特征

```python
from typing import Literal


def extract_features(
    audio_path: str,
    feature_set: Literal["basic", "basic_mfcc"] = "basic",
) -> dict[str, float]:
    ...
```

**特征是从录音里量出来的数字。** B 可以把每个数字和名字一起交给 C。这种按名字取值的容器在 Python 里叫“字典”。例如 `features["duration"]` 就是按 `duration` 这个名字取录音时长。签名里的 `feature_set` 用来选取基础版或增加 MFCC 的版本，省略时会选 `basic`。

下面只拿两个字段练习。假设 B 给了录音时长 `2.4` 秒和强度统计值 `0.12`。C 按训练时的列顺序取数字，即使字典先写了 `rms_mean`，第一列仍然是 `duration`。正式的基础版有下面表中的 10 个字段。

```python
features = {"rms_mean": 0.12, "duration": 2.4}
columns = ["duration", "rms_mean"]  # 示例中的模型列顺序
row = []
for name in columns:
    row.append(features[name])
print(row)  # [2.4, 0.12]
```

B 实现后，C 用 `extract_features(audio_path, feature_set)` 得到实际的 `features`。`columns` 使用随模型保存的完整列清单，循环会按顺序把每一列取出来。

### 正式交接约定

- 输入为本地 MP3 路径。输出为特征名到有限数值的字典，键名与 B 交付的 CSV 列名一致。批量脚本和单条预测复用此函数。
- `basic` 采用下表列名。`basic_mfcc` 在这些列后增加 13 个 MFCC 系数的均值和标准差，草案命名为 `mfcc_01_mean`、`mfcc_01_std` 至 `mfcc_13_mean`、`mfcc_13_std`，按系数顺序排列，第一项对应 C0。B、C 在开始批量提取前确认具体参数。
- B 记录采样率、单声道转换方式、帧长、帧移、窗口、统计口径和 MFCC 配置，交给 C 随正式模型归档。课程 CSV 可跑基线。用于部署的模型应以 B 的正式提取流程生成训练输入，避免同名列采用不同算法。
- 文件读取和解码错误沿用绘图约定。无法计算有限特征或传入未知特征集合时抛出 `ValueError`。批量任务记录失败文件。

| `basic` 列顺序 | 含义 |
| --- | --- |
| 1. `duration` | 音频时长，秒 |
| 2–3. `rms_mean`、`rms_std` | 分帧 RMS 的均值和标准差 |
| 4–5. `zcr_mean`、`zcr_std` | 分帧过零率的均值和标准差 |
| 6–7. `spectral_centroid_mean`、`spectral_centroid_std` | 分帧频谱质心的均值和标准差，赫兹 |
| 8–9. `spectral_bandwidth_mean`、`spectral_bandwidth_std` | 分帧频谱带宽的均值和标准差，赫兹 |
| 10. `spectral_rolloff_mean` | 分帧频谱滚降频率的均值，赫兹 |

RMS 和基于 FFT 的频谱质心按分工由 B 用 NumPy 实现。课程表的 `weapon` 用作分类标签。文件名、距离（`distance_m`、`distance_label`）、方向（`direction`）及编号只用于数据追溯或评估分析。C 只选已约定的声学列作为模型输入。

## 5. A 调用 C 预测

```python
def predict_mp3(audio_path: str) -> PredictionResult:
    ...
```

`PredictionResult` 是 C 给预测结果取的类型名。你可以先把它理解成一个有固定字段的字典，下面是它的实际样子。

**先用已有的模拟函数看结果长什么样。** 进入解压后的项目目录，在 PowerShell 运行下面这一行。

```powershell
python -c "from predict import mock_prediction; print(mock_prediction())"
```

会得到一个字典，其中 `ok` 为 `True` 表示成功，`label` 给出原始标签，`None` 表示这一项暂时没有值。

```python
{"ok": True, "label": "m4", "confidence": None, "model_name": "mock", "error": None}
```

如果你负责 A，可以这样练习读取结果。等 C 做好正式接口，把导入改成 `from predict import predict_mp3`，再用 `result = predict_mp3(audio_path)` 获取结果。

```python
from predict import mock_prediction

result = mock_prediction()
if result["ok"]:
    print("识别到的原始标签", result["label"])
else:
    print("识别失败", result["error"])
```

例如，正式预测找不到录音时会返回下面的结果。A 看到 `ok` 为 `False`，显示 `error`，并跳过库存查询和历史写入。

```python
{"ok": False, "label": None, "confidence": None, "model_name": None,
 "error": "找不到 MP3 文件。"}
```

### 正式交接约定

A 将上传文件写入临时目录。B 和 C 在各自函数返回前完成读取。C 对可预期的文件、解码、模型和特征错误返回失败结果，A 据此显示提示。成功时 A 用原始标签查库，并在正式流程里保存历史。

| 字段 | 成功 | 失败 |
| --- | --- | --- |
| `ok` | `True` | `False` |
| `label` | 非空原始标签，如 `m4` 或 `nogun` | `None` |
| `confidence` | 模型可提供时填预测类别的概率（0 到 1），或 `None` | `None` |
| `model_name` | 已选模型名称 | `None` |
| `error` | `None` | 简短、可读的错误信息 |

- `confidence` 只有模型提供明确的概率接口时才填，取对应预测类别的值。当前模拟结果的置信度为 `None`。
- `predict_mp3` 对录音做正式预测，缺模型或输入无效时返回失败。`mock_prediction()` 是独立的界面演示入口，固定返回 `m4`，`model_name` 为 `mock`。
- C 交付 `models/best_model.joblib` 和 `models/feature_columns.json`。模型文件包含训练好的预处理和分类器。元数据至少包含 `model_name`、`feature_set`、有序 `feature_columns`。C 预测时先按元数据选择 B 的特征集合，再按列名和指定顺序组成一行输入。遇到缺列或非有限值时给出错误。
- C 同步交付评估结果与模型所用依赖版本。正式模型和特征元数据成对更新。

## 6. 项目 ID 与标签规范 V1.0

先记住一个例子。模型给 A 的结果是 `m4`，A 用映射表找到武器编号 `2`，再按编号从 Excel 查到展示名称 `M416`。库存靠编号 `2` 找到这一项，历史里同时保存原始标签 `m4` 和武器编号 `2`。

### 6.1 武器编号与标签映射

课程 `Arms.xlsx` 的 `Number` 直接作为 `weapon_id`，是整数。下面是老师提供的六条初始记录。界面用 `Name` 原文显示，玩家库存和武器查询用 `weapon_id`。Excel 缺失的属性保留空值，界面显示“未录入”。

| Excel `Number` | Excel `Name` | 数据集原始标签 | 查库状态 |
| --- | --- | --- | --- |
| 1 | M249 | `m249` | 已启用 |
| 2 | M416 | `m4` | 已启用 |
| 3 | M16A4 | `m16` | 已启用 |
| 4 | AUG | `aug` | 已启用 |
| 5 | AKM | `ak` | 已启用 |
| 6 | 98K | `kar` | 已启用 |

A 维护 `config/label_map.json`，B、C 共同核对。键是原始标签，值是 Excel 的整数编号，例如 `"m4": 2`。课程 CSV 和音频文件名使用原始标签 `kar`。小组确认它映射到武器编号 `6`，界面显示 `98K`。

### 6.2 C 用课程数据的 38 类训练

`train_selected_features.csv` 有 1,317 条，`test_selected_features.csv` 有 878 条。两份表的 `weapon` 列都有相同的 38 个原始标签，音频文件名中的标签也一致。

```text
ak, aug, awm, dbs, deagle, dp, g36c, gro, k2, kar, m16, m24, m249,
m4, mini, mk, nogun, p18c, p1911, p90, p92, pp, pump, qbu, qbz, r1895,
r45, s12k, scar, sks, slr, tomy, ump, uzi, vec, verl, vss, win
```

C 保留全 38 类，包含 `nogun`。用课程特征表跑基线时，使用训练 CSV 拟合，测试 CSV 用于最终评估。B 从课程 MP3 重提特征时，保留文件名里的原始标签。C 的预测结果仍通过 `label` 返回这个原始标签，A 写历史时用字段名 `dataset_label`。

| C 返回的原始标签 | A 显示 | 成功识别时历史里的 `weapon_id` |
| --- | --- | --- |
| `m4` | M416，可继续查当前玩家的库存。 | `2` |
| `kar` | 98K，可继续查当前玩家的库存。 | `6` |
| `dbs` 等库外标签 | 武器库暂无资料。 | `null` |
| `nogun` | 未识别到枪声。 | `null` |

这些情况都保留原始标签。读取文件或预测失败时，A 显示错误，跳过历史写入。

### 6.3 玩家编号与库存

- `player_id` 是字符串。创建玩家时系统自动分配 `2026` 加四位递增序号，例如 `"20260001"`、`"20260002"`。保存后固定，重启后继续分配，序号到 `9999` 时提示已用完。
- 库存用武器编号关联弹药数。`"2": 120` 表示这个玩家持有编号为 2 的武器，还剩 120 发弹药。编号仍在库存里而弹药为 0 时，玩家仍持有该武器。
- Python 里库存的键是整数，写入 JSON 后会变成带引号的字符串。A 读取库存时将 `"2"` 这样的键转回整数 `2`。

### 6.4 历史编号和保存格式

`history_id` 是系统分配的自增整数，从 `1` 开始，跨玩家、跨重启继续递增。同一个玩家两次用同一个 MP3 完成识别，就会得到两条记录和两个编号。课程要求的账号、音频文件名、预测类别和识别时间都保留。`history_id` 用于组内管理记录。

武器、玩家和历史由 A 的 `WeaponManager` 管理。按编号查询用 `get_weapon(weapon_id)`，按标签查库用 `get_weapon_by_label(label)`。下面是 `data/state.json` 的结构示例，弹药数仅用于演示。

```json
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
```

历史只保存音频文件名。`recognized_at` 使用本地时间，格式为 `YYYY-MM-DD HH:MM:SS`。A 实现数据读写时一起保存下一编号、玩家和历史。

## 7. 联调顺序和验收

| 阶段 | 操作 | 通过条件 |
| --- | --- | --- |
| 骨架联调 | 启动页面，运行模拟识别 | 返回 `m4` 并查到 `Arms.xlsx` 中的 M416。页面标注“模拟结果”。 |
| 特征交接 | B 对同一个 MP3 分别批量提取和直接调用；A 上传它 | 两种提取方式的约定列一致，数值在 B、C 约定的误差内；A 收到并显示两张图。 |
| 模型接入 | C 用同一个 MP3 对比单条函数与训练流水线推理 | 标签一致，特征集、列名和列顺序与模型元数据吻合。 |
| 业务联调 | 分别测试有库存、无库存、`nogun` 和库外标签，并用同一个文件识别两次。 | 库存按玩家显示，成功识别保留原始标签，两条识别记录的编号各自唯一。 |
| 异常与恢复 | 测试损坏 MP3、缺模型、切换玩家和重启 | 失败有提示，历史没有新增成功记录。已保存状态重启后仍可查询。 |

当前提供模拟预测、Excel 查库和待实现的函数签名。B 的绘图与特征提取、C 的训练与正式预测，以及 A 的库存持久化和历史管理留给组员完成。

## 8. 修改记录

| 版本 | 改动 |
| --- | --- |
| 0.6 | 将老师提供的依赖清单接入协作骨架，补充界面和 Excel 依赖。 |
| 0.5 | 说明页面上传、临时文件、项目相对路径与录音交接方式。 |
| 0.4 | 确认 `kar` 对应编号 `6`（98K），启用查库映射。 |
| 0.3 | 加入 ID 与标签规范 V1.0，按课程 CSV 确认 38 类并更新 Excel 编号映射。 |
| 0.2 | 增加一次录音的完整调用过程、函数写法说明和可练习的输入输出示例。 |
| 0.1 | 初稿。定义三条跨组员接口、数据结构、预留目录和验收流程。 |
