# PUBG 音频识别协作骨架

第一次看项目，可以从接口文档第 1 节的一次录音示例读起，再跳到自己的接口。 [三人协作接口文档](INTERFACE.md)

A 改 `app.py` 和 `weapon_manager.py`，B 改 `audio_features.py`，C 改 `train.py` 和 `predict.py`。

## 运行模拟联调

`requirements.txt` 包含老师给的音频、绘图和建模依赖，以及 A 的 Streamlit 和 openpyxl。在 Windows 的 Conda 终端切换到本目录，激活已有的 Python 3.11 环境后执行：

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

打开终端提示的本地地址，选择“模拟联调”，点击“运行模拟识别”。页面固定返回 `m4`，并从课程武器表查到 M416。“正式预测”用于接入组员的实现。首次合并前，用下面的命令检查骨架接口：

```powershell
python -m unittest discover -s tests -p "interface_checks.py" -v
```

## 课程数据和交接产物

组员 ZIP 的 `data/` 内已包含课程的 `Arms.xlsx`、`train_selected_features.csv` 和 `test_selected_features.csv`。从源码目录启动时，将这三个文件放进该目录的 `data/`。课程原始录音由组员另行解压到 `data/gun_sound_v2/`，保留课程压缩包里的 `gun_sound_train/` 和 `gun_sound_test/` 两个子目录。

页面上传时可直接从电脑选 MP3，程序会自动创建临时文件。脚本和组员之间用项目内相对路径交接。 [接口文档](INTERFACE.md)

训练后，C 将 `best_model.joblib` 与 `feature_columns.json` 一同放入 `models/`，评估插图放进 `outputs/figures/`。A 按接口文档实现 `data/state.json` 的存储。使用共享仓库时，提交源码、文档和配置模板，课程数据、生成的模型和本地状态按小组约定另行交接。
