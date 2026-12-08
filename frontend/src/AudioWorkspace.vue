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

function selectFile(event: Event) {
  const input = event.target as HTMLInputElement;
  resetUpload();
  resetAnalysis();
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
        return await session.predict(
          () => api.prediction({ audio_id: audioId }),
          true,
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
      api.features(audioId, { feature_set: featureSet.value }),
    );
}

function loadCharts() {
  const audioId = upload.data?.audio_id;
  if (audioId) void runCharts(() => api.charts(audioId));
}
</script>

<template>
  <section class="panel" aria-labelledby="audio-heading">
    <div class="section-header">
      <div>
        <h2 id="audio-heading">音频上传与分析</h2>
        <p id="audio-limit">支持 MP3，单个文件最多 20 MiB。</p>
      </div>
    </div>
    <div class="upload-controls">
      <label for="audio-file" class="control-label">选择 MP3 文件</label>
      <div class="actions">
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
      {{ upload.data.size_bytes }}
      字节
    </p>

    <div class="analysis-group">
      <div class="analysis-row">
        <ElButton
          :disabled="!upload.data || (audioBusy && !prediction.loading)"
          :loading="prediction.loading"
          @click="predictAudio"
        >
          运行正式预测
        </ElButton>
        <ElAlert
          v-if="prediction.error"
          :title="prediction.error"
          type="warning"
          :closable="false"
          show-icon
        />
        <PredictionSummary
          v-if="prediction.data"
          :result="prediction.data"
          :inventory="inventory"
        />
      </div>
      <div class="analysis-row">
        <div class="actions">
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
        </div>
        <ElAlert
          v-if="features.error"
          :title="features.error"
          type="warning"
          :closable="false"
          show-icon
        />
        <template v-if="features.data">
          <p>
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
      </div>
      <div class="analysis-row">
        <ElButton
          :disabled="!upload.data || (audioBusy && !charts.loading)"
          :loading="charts.loading"
          @click="loadCharts"
        >
          查看波形与频谱
        </ElButton>
        <ElAlert
          v-if="charts.error"
          :title="charts.error"
          type="warning"
          :closable="false"
          show-icon
        />
        <div v-if="charts.data" class="chart-grid">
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
    </div>
  </section>
</template>
