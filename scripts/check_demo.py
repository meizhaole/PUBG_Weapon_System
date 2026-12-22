"""检查课堂演示所需的本地文件和正式模型。"""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL_FILES = ("models/best_model.joblib", "models/feature_columns.json")
DEMO_FILES = (
    "data/Arms.xlsx",
    "data/gun_sound_v2/gun_sound_test/m4_0m_center_0366.mp3",
    *MODEL_FILES,
)


def file_issue(path: Path) -> str | None:
    try:
        if not path.is_file():
            return "缺少文件"
        if path.stat().st_size == 0:
            return "文件为空"
    except OSError:
        return "无法读取文件信息"
    return None


def model_issue() -> str | None:
    try:
        from algorithms.predict import is_prediction_available
    except ImportError:
        return "无法导入模型依赖，请激活已安装项目依赖的 pubg-team 环境"

    if not is_prediction_available():
        return "模型配对或加载校验失败，请按 README 成对部署正式模型"
    return None


def report(success: bool, message: str) -> None:
    label = "通过" if success else "失败"
    text = f"{label} {message}"
    if sys.stdout.isatty():
        color = "\033[32m" if success else "\033[31m"
        text = f"{color}{text}\033[0m"
    print(text)


def main() -> int:
    with ThreadPoolExecutor(max_workers=len(DEMO_FILES)) as executor:
        results = dict(
            zip(
                DEMO_FILES,
                executor.map(file_issue, (ROOT / path for path in DEMO_FILES)),
                strict=True,
            )
        )

    for path, issue in results.items():
        report(issue is None, f"{issue} {path}" if issue else path)

    pairing_issue = None
    if all(results[path] is None for path in MODEL_FILES):
        pairing_issue = model_issue()
        message = pairing_issue or "模型配对及加载正常"
        model_paths = " 和 ".join(MODEL_FILES)
        report(pairing_issue is None, f"{message} {model_paths}")

    if any(results.values()) or pairing_issue:
        report(False, "演示预检未通过，请处理上述问题后重试")
        return 1
    report(True, "演示所需文件已就绪")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
