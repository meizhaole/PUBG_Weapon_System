"""课程录音的距离档位。0m 是近距离档，不是精确测距值。"""

DISTANCE_LABELS = ("0m", "50m", "100m", "200m", "400m", "600m")


def format_distance(label: str) -> str:
    if label not in DISTANCE_LABELS:
        raise ValueError("未知距离档位")
    return "近距离（0m 档）" if label == "0m" else f"{label} 左右"
