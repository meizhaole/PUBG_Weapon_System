from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

project_dir = Path(__file__).resolve().parents[1]
train = pd.read_csv(project_dir / "outputs" / "features" / "train_basic_mfcc.csv")
labels = ("ak", "m4", "m24")

metrics = (
    ("rms_mean", "Mean frame RMS"),
    ("spectral_centroid_mean", "Mean spectral centroid (Hz)"),
)

fig, axes = plt.subplots(1, 2, figsize=(9, 4), layout="constrained")

for ax, (column, ylabel) in zip(axes, metrics):
    groups = [train.loc[train["weapon"] == label, column] for label in labels]
    ax.boxplot(groups)
    ax.set_xticks(
        range(1, len(labels) + 1),
        [f"{label}\n(n={len(group)})" for label, group in zip(labels, groups)],
    )
    ax.set_ylabel(ylabel)

output = project_dir / "outputs" / "figures" / "feature_distributions.png"
output.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(output, dpi=300)
plt.close(fig)
print(output)
