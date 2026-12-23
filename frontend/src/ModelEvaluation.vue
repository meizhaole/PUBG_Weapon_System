<script setup lang="ts">
import { ElTag } from 'element-plus';
import { computed, ref } from 'vue';
import metricsCsv from '../../outputs/formal/metrics.csv?raw';
import distanceCsv from '../../outputs/distance/metrics.csv?raw';
import StatusAlert from './StatusAlert.vue';

const figures = import.meta.glob<string>(
  '../../outputs/{formal,distance}/figures/*_confusion.png',
  { eager: true, query: '?url', import: 'default' },
);

// 最后一列是 CSV 引号包裹的 JSON 参数，只读取其前面的标量列。
const scalarColumns =
  'experiment,feature_set,n_features,accuracy,macro_precision,macro_recall,macro_f1,cv_macro_f1,selected_for_demo';
function parseExperiments(csv: string) {
  const [header, ...lines] = csv.trim().split(/\r?\n/);
  const rows = lines.map((line) => {
    const [name, featureSet, featureCount, ...scalarValues] = line.split(
      ',',
      9,
    );
    const metrics = scalarValues
      .slice(0, 4)
      .map((value) => (value.trim() ? Number(value) : NaN));
    const count = Number(featureCount);
    const selected = scalarValues[5];
    if (
      !name ||
      !featureSet ||
      !Number.isSafeInteger(count) ||
      count < 1 ||
      metrics.length !== 4 ||
      !metrics.every((value) => value >= 0 && value <= 1) ||
      (selected !== 'True' && selected !== 'False')
    )
      return null;

    return { name, featureSet, count, metrics, selected: selected === 'True' };
  });
  return header === `${scalarColumns},best_params` &&
    rows.every((row) => row !== null)
    ? rows
    : [];
}
const tasks = {
  formal: { title: '武器识别', rows: parseExperiments(metricsCsv) },
  distance: { title: '距离估计', rows: parseExperiments(distanceCsv) },
};
const task = ref<keyof typeof tasks>('formal');
const experiments = computed(() => tasks[task.value].rows);
const selectedExperiment = ref('');
const failedFigure = ref('');
function selectTask(key: keyof typeof tasks) {
  task.value = key;
  failedFigure.value = '';
  selectedExperiment.value =
    experiments.value.find((row) => row.selected)?.name ??
    experiments.value[0]?.name ??
    '';
}
selectTask('formal');
const figure = computed(() => {
  const url =
    figures[
      `../../outputs/${task.value}/figures/${selectedExperiment.value}_confusion.png`
    ];
  return url === failedFigure.value ? undefined : url;
});
const percent = new Intl.NumberFormat('zh-CN', {
  style: 'percent',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});
</script>

<template>
  <section class="panel" aria-labelledby="evaluation-heading">
    <div class="section-header">
      <div>
        <p class="panel-tag" aria-hidden="true">Intel Report // 04</p>
        <h1 id="evaluation-heading" class="view-title" tabindex="-1">
          模型评估 · {{ tasks[task].title }}
        </h1>
        <p v-if="task === 'formal'">
          表中是正式测试集指标，演示模型按训练集交叉验证的 Macro F1 选定。
        </p>
        <p v-else>
          表中是六个标注距离档位的独立测试结果；无标注无枪声样本已排除。
        </p>
      </div>
    </div>

    <div class="view-switcher" role="group" aria-label="评估任务">
      <button
        v-for="(item, key) in tasks"
        :key="key"
        type="button"
        :aria-pressed="task === key"
        @click="selectTask(key)"
      >
        {{ item.title }}
      </button>
    </div>
    <p v-if="task === 'distance'" class="distance-note">
      按 0m、50m、100m、200m、400m、600m 六档评估，不含无枪声样本。只有
      AKM、M416 和 M24 的录音覆盖全部六档，其他枪型只有 0m
      档；独立测试的分枪型命中率分别是 AKM 95.76%、M416 92.05%、M24 63.01%。M24
      表现较弱，勿用总体准确率代替逐枪评估。
    </p>
    <StatusAlert
      v-if="!experiments.length"
      :title="
        task === 'distance'
          ? '无法读取距离模型指标，请检查 outputs/distance/metrics.csv。'
          : '无法读取正式评估指标，请检查交付的 metrics.csv。'
      "
      type="warning"
    />
    <template v-else>
      <div class="table-scroll">
        <table aria-labelledby="evaluation-heading">
          <thead>
            <tr>
              <th scope="col">模型实验</th>
              <th scope="col">特征集合</th>
              <th scope="col">Accuracy</th>
              <th scope="col">Macro Precision</th>
              <th scope="col">Macro Recall</th>
              <th scope="col">Macro F1</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="experiment in experiments" :key="experiment.name">
              <th scope="row">
                <code>{{ experiment.name }}</code>
                <ElTag v-if="experiment.selected" size="small" type="success">{{
                  task === 'distance' ? '距离模型' : '演示模型'
                }}</ElTag>
              </th>
              <td>
                <code>{{ experiment.featureSet }}</code> ·
                {{ experiment.count }} 维
              </td>
              <td v-for="(value, index) in experiment.metrics" :key="index">
                {{ percent.format(value) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="player-form">
        <label>
          混淆矩阵实验
          <select v-model="selectedExperiment" class="player-field">
            <option
              v-for="experiment in experiments"
              :key="experiment.name"
              :value="experiment.name"
            >
              {{ experiment.name }}
            </option>
          </select>
        </label>
        <a v-if="figure" :href="figure" target="_blank" rel="noopener"
          >查看矩阵原图</a
        >
      </div>
      <figure v-if="figure" class="evaluation-figure">
        <div class="table-scroll">
          <img
            :key="figure"
            :src="figure"
            :alt="`${tasks[task].title} · ${selectedExperiment} 的混淆矩阵`"
            width="2240"
            height="1920"
            loading="lazy"
            @error="failedFigure = figure"
          />
        </div>
        <figcaption>
          纵轴是真实标签，横轴是预测标签。颜色表示同一真实类别内的预测比例。
        </figcaption>
      </figure>
      <StatusAlert
        v-else
        title="该实验的混淆矩阵图片无法读取。"
        type="warning"
      />
    </template>
  </section>
</template>

<style scoped>
table {
  min-width: 720px;
  font-variant-numeric: tabular-nums;
}

td {
  font-family: var(--mono);
  font-size: 0.84rem;
}

td code {
  color: var(--ink-dim);
}

th .el-tag {
  margin-left: 6px;
}

a {
  color: var(--accent-hi);
  font-size: 0.9rem;
}

a:hover {
  color: var(--accent);
}

.evaluation-figure {
  position: relative;
  margin: 0;
  min-width: 0;
  padding: 16px;
  border: 1px solid var(--edge);
  background: var(--recess);
}

.evaluation-figure::before,
.evaluation-figure::after {
  position: absolute;
  width: 14px;
  height: 14px;
  border: solid var(--accent);
  content: '';
  pointer-events: none;
}

.evaluation-figure::before {
  top: -1px;
  left: -1px;
  border-width: 2px 0 0 2px;
}

.evaluation-figure::after {
  right: -1px;
  bottom: -1px;
  border-width: 0 2px 2px 0;
}

.evaluation-figure img {
  display: block;
  width: 100%;
  height: auto;
  min-width: 560px;
  max-width: 850px;
  margin-inline: auto;
  box-shadow: 0 14px 40px rgba(0, 0, 0, 0.5);
}

figcaption,
.distance-note {
  margin-top: 12px;
  color: var(--muted);
  font-size: 0.85rem;
}
</style>
