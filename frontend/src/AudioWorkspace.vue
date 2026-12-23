<script setup lang="ts">
import { ElButton, ElOption, ElSelect } from 'element-plus';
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
import StatusAlert from './StatusAlert.vue';
import { useRequestState, type RequestState } from './useRequestState';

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
const upload = useRequestState<AudioUpload>();
const prediction = useRequestState<PredictionResponse>();
const features = useRequestState<AudioFeatures>();
const charts = useRequestState<AudioCharts>();
const file = shallowRef<File>();
const preview = ref('');
watch(file, (selected, _, cleanup) => {
  preview.value = selected ? URL.createObjectURL(selected) : '';
  const url = preview.value;
  if (url) cleanup(() => URL.revokeObjectURL(url));
});
const featureSet = ref<FeatureSet>('basic');
const resultViews = {
  prediction: {
    label: '识别结果',
    hint: '运行正式预测后，这里会显示游戏武器和估计的距离档位。',
    actionLabel: '运行正式预测',
    run: predictAudio,
    request: prediction,
  },
  charts: {
    label: '波形与频谱',
    hint: '生成图表后，这里会显示波形与频谱。',
    actionLabel: '查看波形与频谱',
    run: () => analyzeAudio(charts, api.charts),
    request: charts,
  },
  features: {
    label: '特征数据',
    hint: '选择特征集合并开始分析，结果会显示在这里。',
    actionLabel: '分析音频特征',
    run: () =>
      analyzeAudio(features, (audioId) =>
        api.features(audioId, featureSet.value),
      ),
    request: features,
  },
} as const;
const resultView = ref<keyof typeof resultViews>('prediction');
const activeResult = computed(() => resultViews[resultView.value]);
const analysisRequests = [prediction, features, charts];
const audioBusy = computed(
  () => upload.loading || analysisRequests.some((request) => request.loading),
);

watch(() => props.session, prediction.reset, { flush: 'sync' });

function resetAnalysis() {
  analysisRequests.forEach((request) => request.reset());
}

function analyzeAudio<T>(
  request: RequestState<T>,
  action: (audioId: string) => Promise<T>,
  isCurrent = () => true,
) {
  const audioId = upload.data?.audio_id;
  if (!audioId) return;
  void request.run(async () => {
    try {
      return await action(audioId);
    } catch (cause) {
      if (
        cause instanceof ApiError &&
        cause.code === 'AUDIO_NOT_FOUND' &&
        upload.data?.audio_id === audioId &&
        isCurrent()
      ) {
        upload.reset();
        resetAnalysis();
        upload.error = '本次上传已失效，请点击「上传音频」重新上传。';
      }
      throw cause;
    }
  }, isCurrent);
}

function selectFile(event: Event) {
  const input = event.target as HTMLInputElement;
  upload.reset();
  resetAnalysis();
  resultView.value = 'prediction';
  [file.value] = input.files ?? [];
}

function uploadAudio() {
  const selectedFile = file.value;
  if (selectedFile) {
    resetAnalysis();
    void upload.run(() => api.upload(selectedFile));
  }
}

function predictAudio() {
  const session = props.session;
  analyzeAudio(
    prediction,
    async (audioId) => {
      try {
        return await session.predict(() => api.prediction(audioId), true);
      } catch (cause) {
        if (cause instanceof ApiError && cause.status === 501) {
          throw new Error(
            '正式模型尚未部署，请将模型文件和特征元数据成对放入 models/。',
            { cause },
          );
        }
        throw cause;
      }
    },
    session.isCurrent,
  );
}
</script>

<template>
  <div class="audio-workspace">
    <section class="panel audio-panel" aria-labelledby="audio-heading">
      <div class="section-header">
        <div>
          <p class="panel-tag" aria-hidden="true">Audio Intake // Sample</p>
          <h2 id="audio-heading">音频样本</h2>
          <p id="audio-limit">支持 MP3，单个文件最多 20 MiB。</p>
        </div>
      </div>
      <div class="upload-controls">
        <label for="audio-file" class="control-label">▸ 选择 MP3 文件</label>
        <audio
          v-if="preview"
          :src="preview"
          controls
          preload="metadata"
          style="width: 100%"
          aria-label="试听样本"
        />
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
      <StatusAlert :title="upload.error" />
      <p v-if="upload.data" class="upload-result" role="status">
        已上传 <strong>{{ upload.data.filename }}</strong> ·
        {{ upload.data.size_bytes }} 字节
      </p>
    </section>

    <section class="panel" aria-labelledby="analysis-heading">
      <div class="section-header">
        <div>
          <p class="panel-tag" aria-hidden="true">Fire Control // Output</p>
          <h2 id="analysis-heading">分析结果</h2>
        </div>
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
        <ElSelect
          v-if="resultView === 'features'"
          v-model="featureSet"
          aria-label="特征集合"
          :disabled="audioBusy"
          class="feature-select"
        >
          <ElOption label="基础特征" value="basic" />
          <ElOption label="基础特征与 MFCC" value="basic_mfcc" />
        </ElSelect>
        <ElButton
          :key="resultView"
          :type="resultView === 'prediction' ? 'primary' : undefined"
          :disabled="
            !upload.data || (audioBusy && !activeResult.request.loading)
          "
          :loading="activeResult.request.loading"
          @click="activeResult.run"
        >
          {{ activeResult.actionLabel }}
        </ElButton>
      </div>

      <div id="analysis-output" class="analysis-output">
        <p
          v-if="activeResult.request.loading"
          class="result-placeholder"
          role="status"
        >
          正在生成{{ activeResult.label }}…
        </p>
        <StatusAlert
          v-else-if="activeResult.request.error"
          :title="activeResult.request.error"
          type="warning"
        />
        <p v-else-if="!activeResult.request.data" class="result-placeholder">
          {{ upload.data ? activeResult.hint : '请先上传一段 MP3 音频。' }}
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
  min-height: 84px;
  place-items: center start;
  padding: 16px 18px;
  border: 1px dashed #4a5040;
  background:
    repeating-linear-gradient(
      -45deg,
      rgba(242, 169, 0, 0.02) 0 10px,
      transparent 10px 20px
    ),
    var(--recess);
  color: var(--muted);
  font-family: var(--mono);
  font-size: 0.84rem;
  letter-spacing: 0.04em;
}
</style>
