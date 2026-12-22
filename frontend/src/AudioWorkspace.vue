<script setup lang="ts">
import { ElAlert, ElButton, ElOption, ElSelect } from 'element-plus';
import 'element-plus/es/components/option/style/css';
import 'element-plus/es/components/select/style/css';
import { computed, defineAsyncComponent, ref, shallowRef, watch } from 'vue';
import { api, ApiError } from './api';
import type {
  AudioCharts,
  AudioFeatures,
  AudioUpload,
  FeatureSet,
  Inventory,
  PredictionResponse,
} from './types';
import PredictionSummary from './PredictionSummary.vue';
import { useRequestState } from './useRequestState';

const props = defineProps<{
  inventory?: Inventory;
  session: {
    isCurrent: () => boolean;
    predict: (
      action: () => Promise<PredictionResponse>,
      formal: boolean,
    ) => Promise<PredictionResponse>;
  };
}>();

const AudioChart = defineAsyncComponent(() => import('./AudioChart.vue'));
const {
  state: upload,
  run: runUpload,
  reset: resetUpload,
} = useRequestState<AudioUpload>();
const {
  state: prediction,
  run: runPrediction,
  reset: resetPrediction,
} = useRequestState<PredictionResponse>();
const {
  state: features,
  run: runFeatures,
  reset: resetFeatures,
} = useRequestState<AudioFeatures>();
const {
  state: charts,
  run: runCharts,
  reset: resetCharts,
} = useRequestState<AudioCharts>();
const file = shallowRef<File>();
const featureSet = ref<FeatureSet>('basic');
const resultViews = {
  prediction: {
    label: '识别结果',
    hint: '运行正式预测后，这里会显示匹配的游戏武器。',
  },
  charts: { label: '波形与频谱', hint: '生成图表后，这里会显示波形与频谱。' },
  features: {
    label: '特征数据',
    hint: '选择特征集合并开始分析，结果会显示在这里。',
  },
} as const;
const resultView = ref<keyof typeof resultViews>('prediction');
const resultState = computed(
  () => ({ prediction, charts, features })[resultView.value],
);
const audioBusy = computed(
  () =>
    upload.loading || prediction.loading || features.loading || charts.loading,
);

watch(() => props.session, resetPrediction, { flush: 'sync' });

function resetAnalysis() {
  resetPrediction();
  resetFeatures();
  resetCharts();
}

async function requestAudio<T>(
  audioId: string,
  action: () => Promise<T>,
  isCurrent = () => true,
) {
  try {
    return await action();
  } catch (cause) {
    if (
      cause instanceof ApiError &&
      cause.code === 'AUDIO_NOT_FOUND' &&
      upload.data?.audio_id === audioId &&
      isCurrent()
    ) {
      resetUpload();
      resetAnalysis();
      upload.error = '本次上传已失效，请点击「上传音频」重新上传。';
    }
    throw cause;
  }
}

function selectFile(event: Event) {
  const input = event.target as HTMLInputElement;
  resetUpload();
  resetAnalysis();
  resultView.value = 'prediction';
  [file.value] = input.files ?? [];
}

function uploadAudio() {
  const selectedFile = file.value;
  if (selectedFile) {
    resetAnalysis();
    void runUpload(() => api.upload(selectedFile));
  }
}

function predictAudio() {
  const audioId = upload.data?.audio_id;
  const session = props.session;
  if (audioId) {
    void runPrediction(async () => {
      try {
        return await requestAudio(
          audioId,
          () =>
            session.predict(() => api.prediction({ audio_id: audioId }), true),
          session.isCurrent,
        );
      } catch (cause) {
        if (cause instanceof ApiError && cause.status === 501) {
          throw new Error(
            '正式模型尚未部署，请将模型文件和特征元数据成对放入 models/。',
            { cause },
          );
        }
        throw cause;
      }
    }, session.isCurrent);
  }
}

function analyzeFeatures() {
  const audioId = upload.data?.audio_id;
  if (audioId)
    void runFeatures(() =>
      requestAudio(audioId, () =>
        api.features(audioId, { feature_set: featureSet.value }),
      ),
    );
}

function loadCharts() {
  const audioId = upload.data?.audio_id;
  if (audioId)
    void runCharts(() => requestAudio(audioId, () => api.charts(audioId)));
}
</script>

<template>
  <div class="audio-workspace">
    <section class="panel audio-panel" aria-labelledby="audio-heading">
      <div class="section-header">
        <div>
          <h2 id="audio-heading">音频样本</h2>
          <p id="audio-limit">支持 MP3，单个文件最多 20 MiB。</p>
        </div>
      </div>
      <div class="upload-controls">
        <label for="audio-file" class="control-label">选择 MP3 文件</label>
        <div class="upload-actions">
          <input
            id="audio-file"
            type="file"
            accept=".mp3,audio/mpeg"
            aria-describedby="audio-limit"
            :disabled="audioBusy"
            @change="selectFile"
          />
          <ElButton
            type="primary"
            :disabled="!file || (audioBusy && !upload.loading)"
            :loading="upload.loading"
            @click="uploadAudio"
          >
            上传音频
          </ElButton>
        </div>
      </div>
      <ElAlert
        v-if="upload.error"
        :title="upload.error"
        type="error"
        :closable="false"
        show-icon
      />
      <p v-if="upload.data" class="upload-result" role="status">
        已上传 <strong>{{ upload.data.filename }}</strong> ·
        {{ upload.data.size_bytes }} 字节
      </p>
    </section>

    <section class="panel" aria-labelledby="analysis-heading">
      <div class="section-header">
        <h2 id="analysis-heading">分析结果</h2>
      </div>
      <div class="view-switcher" role="group" aria-label="分析结果视图">
        <button
          v-for="(view, key) in resultViews"
          :key="key"
          type="button"
          :aria-pressed="resultView === key"
          aria-controls="analysis-output"
          @click="resultView = key"
        >
          {{ view.label }}
        </button>
      </div>

      <div class="actions">
        <ElButton
          v-if="resultView === 'prediction'"
          type="primary"
          :disabled="!upload.data || (audioBusy && !prediction.loading)"
          :loading="prediction.loading"
          @click="predictAudio"
        >
          运行正式预测
        </ElButton>
        <ElButton
          v-else-if="resultView === 'charts'"
          :disabled="!upload.data || (audioBusy && !charts.loading)"
          :loading="charts.loading"
          @click="loadCharts"
        >
          查看波形与频谱
        </ElButton>
        <template v-else>
          <ElSelect
            v-model="featureSet"
            aria-label="特征集合"
            :disabled="audioBusy"
            class="feature-select"
          >
            <ElOption label="基础特征" value="basic" />
            <ElOption label="基础特征与 MFCC" value="basic_mfcc" />
          </ElSelect>
          <ElButton
            :disabled="!upload.data || (audioBusy && !features.loading)"
            :loading="features.loading"
            @click="analyzeFeatures"
          >
            分析音频特征
          </ElButton>
        </template>
      </div>

      <div id="analysis-output" class="analysis-output">
        <p v-if="resultState.loading" class="result-placeholder" role="status">
          正在生成{{ resultViews[resultView].label }}…
        </p>
        <ElAlert
          v-else-if="resultState.error"
          :title="resultState.error"
          type="warning"
          :closable="false"
          show-icon
        />
        <p v-else-if="!resultState.data" class="result-placeholder">
          {{
            upload.data
              ? resultViews[resultView].hint
              : '请先上传一段 MP3 音频。'
          }}
        </p>
        <PredictionSummary
          v-else-if="resultView === 'prediction' && prediction.data"
          :result="prediction.data"
          :inventory="inventory"
        />
        <template v-else-if="resultView === 'features' && features.data">
          <p class="feature-summary">
            特征集合 <code>{{ features.data.feature_set }}</code> ·
            {{ Object.keys(features.data.features).length }} 维
          </p>
          <dl class="feature-list">
            <div v-for="(value, key) in features.data.features" :key="key">
              <dt>{{ key }}</dt>
              <dd>{{ value }}</dd>
            </div>
          </dl>
        </template>
        <div
          v-else-if="resultView === 'charts' && charts.data"
          class="chart-grid"
        >
          <AudioChart
            title="时域波形"
            x-label="时间 (s)"
            y-label="振幅"
            :points="charts.data.waveform"
          />
          <AudioChart
            title="单边幅度频谱"
            x-label="频率 (Hz)"
            y-label="幅度"
            :points="charts.data.spectrum"
          />
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.audio-workspace,
.analysis-output {
  display: grid;
  min-width: 0;
  gap: var(--gap);
}

.result-placeholder {
  display: grid;
  min-height: 72px;
  place-items: center start;
  padding: 14px;
  border: 1px dashed var(--edge);
  background: var(--recess);
  color: var(--muted);
  font-size: 0.875rem;
}
</style>
