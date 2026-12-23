<script setup lang="ts">
import { ElTag } from 'element-plus';
import { computed, ref } from 'vue';
import metricsCsv from '../../outputs/formal/metrics.csv?raw';
import StatusAlert from './StatusAlert.vue';

const figures = import.meta.glob<string>(
  '../../outputs/formal/figures/*_confusion.png',
  { eager: true, query: '?url', import: 'default' },
);

// 最后一列是 CSV 引号包裹的 JSON 参数，只读取其前面的标量列。
const scalarColumns =
  'experiment,feature_set,n_features,accuracy,macro_precision,macro_recall,macro_f1,cv_macro_f1,selected_for_demo';
const [header, ...lines] = metricsCsv.trim().split(/\r?\n/);
const rows = lines.map((line) => {
  const [name, featureSet, featureCount, ...scalarValues] = line.split(',', 9);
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
const experiments =
  header === `${scalarColumns},best_params` && rows.every((row) => row !== null)
    ? rows
    : [];
const selectedExperiment = ref(
  experiments.find((experiment) => experiment.selected)?.name ??
    experiments[0]?.name ??
    '',
);
const failedFigure = ref('');
const figure = computed(() => {
  const url =
    figures[
      `../../outputs/formal/figures/${selectedExperiment.value}_confusion.png`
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
          正式模型评估
        </h1>
        <p>表中是正式测试集指标，演示模型按训练集交叉验证的 Macro F1 选定。</p>
      </div>
    </div>

    <StatusAlert
      v-if="!experiments.length"
      title="无法读取正式评估指标，请检查交付的 metrics.csv。"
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
                <ElTag v-if="experiment.selected" size="small" type="success"
                  >演示模型</ElTag
                >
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
            :alt="`${selectedExperiment} 的混淆矩阵`"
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

figcaption {
  margin-top: 12px;
  color: var(--muted);
  font-size: 0.85rem;
}
</style>
