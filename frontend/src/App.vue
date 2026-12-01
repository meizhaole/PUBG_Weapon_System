<script setup lang="ts">
import { ElAlert, ElButton, ElOption, ElSelect, ElTag } from 'element-plus';
import 'element-plus/es/components/alert/style/css';
import 'element-plus/es/components/button/style/css';
import 'element-plus/es/components/option/style/css';
import 'element-plus/es/components/select/style/css';
import 'element-plus/es/components/tag/style/css';
import {
  computed,
  defineAsyncComponent,
  onMounted,
  reactive,
  ref,
  shallowRef,
} from 'vue';
import { api, ApiError } from './api';
import PlayerAccess from './PlayerAccess.vue';
import PlayerInventory from './PlayerInventory.vue';
import PredictionSummary from './PredictionSummary.vue';
import type {
  AudioCharts,
  AudioFeatures,
  AudioUpload,
  Capability,
  FeatureSet,
  Inventory,
  Player,
  PredictionResponse,
  SystemStatus,
  Weapon,
} from './types';

const AudioChart = defineAsyncComponent(() => import('./AudioChart.vue'));

interface RequestState<T> {
  data: T | null;
  error: string;
  loading: boolean;
}

function requestState<T>(): RequestState<T> {
  return { data: null, error: '', loading: false };
}

const capabilityLabels: Record<Capability, string> = {
  upload: '音频上传',
  mock_prediction: '模拟预测',
  prediction: '正式预测',
  audio_features: '音频特征',
  audio_charts: '波形与频谱',
  weapon_catalog: '武器查询',
  weapon_management: '武器信息维护',
  players: '玩家管理',
  inventory: '库存管理',
  history: '历史记录',
};

const system = reactive(requestState<SystemStatus>());
const catalog = reactive(requestState<Weapon[]>());
const mock = reactive(requestState<PredictionResponse>());
const upload = reactive(requestState<AudioUpload>());
const prediction = reactive(requestState<PredictionResponse>());
const features = reactive(requestState<AudioFeatures>());
const charts = reactive(requestState<AudioCharts>());
const player = ref<Player | null>(null);
const playerNotice = ref('');
const file = shallowRef<File>();
const featureSet = ref<FeatureSet>('basic');
const audioBusy = computed(
  () =>
    upload.loading || prediction.loading || features.loading || charts.loading,
);

async function run<T>(state: RequestState<T>, action: () => Promise<T>) {
  Object.assign(state, requestState<T>(), { loading: true });
  try {
    const data = await action();
    state.data = data;
  } catch (error) {
    state.error = error instanceof Error ? error.message : '请求失败。';
  } finally {
    state.loading = false;
  }
}

function setPlayer(nextPlayer: Player | null) {
  player.value = nextPlayer;
  playerNotice.value = '';
}

function updateInventory(playerId: string, inventory: Inventory) {
  if (player.value?.player_id === playerId) {
    setPlayer({ ...player.value, inventory });
  }
}

function expirePlayer(playerId: string) {
  if (player.value?.player_id === playerId) {
    player.value = null;
    playerNotice.value = '登录已失效，请重新登录。';
  }
}

async function withPlayerInventory(action: () => Promise<PredictionResponse>) {
  const result = await action();
  const currentPlayer = player.value;
  if (!currentPlayer || !result.weapon) return result;

  try {
    const inventory = await api.inventory(currentPlayer.player_id);
    if (player.value === currentPlayer)
      updateInventory(currentPlayer.player_id, inventory);
  } catch (cause) {
    if (player.value === currentPlayer) {
      if (cause instanceof ApiError && cause.status === 401) {
        expirePlayer(currentPlayer.player_id);
      } else {
        playerNotice.value = '当前玩家库存刷新失败，页面保留上次读取的库存。';
      }
    }
  }
  return result;
}

function selectFile(event: Event) {
  const input = event.target as HTMLInputElement;
  [upload, prediction, features, charts].forEach((state) => {
    Object.assign(state, requestState());
  });
  [file.value] = input.files ?? [];
}

function uploadAudio() {
  const selectedFile = file.value;
  if (selectedFile) {
    [prediction, features, charts].forEach((state) => {
      Object.assign(state, requestState());
    });
    void run(upload, () => api.upload(selectedFile));
  }
}

function predictAudio() {
  const audioId = upload.data?.audio_id;
  if (audioId)
    void run(prediction, () =>
      withPlayerInventory(() => api.prediction({ audio_id: audioId })),
    );
}

function analyzeFeatures() {
  const audioId = upload.data?.audio_id;
  if (audioId)
    void run(features, () =>
      api.features(audioId, { feature_set: featureSet.value }),
    );
}

function loadCharts() {
  const audioId = upload.data?.audio_id;
  if (audioId) void run(charts, () => api.charts(audioId));
}

onMounted(() => {
  void run(system, api.status);
  void run(catalog, api.weapons);
});
</script>

<template>
  <main class="workspace">
    <header class="masthead">
      <div>
        <p class="project-name">PUBG · 武器信息系统</p>
        <h1>音频识别联调</h1>
      </div>
      <p v-if="system.data" class="api-version">
        API V{{ system.data.api_version }}
      </p>
    </header>

    <PlayerAccess
      :model-value="player"
      :notice="playerNotice"
      @update:model-value="setPlayer"
    />
    <PlayerInventory
      v-if="player"
      :key="player.player_id"
      :player="player"
      :weapons="catalog.data"
      @updated="updateInventory"
      @expired="expirePlayer"
    />

    <div class="workspace-grid">
      <div class="workflow">
        <section class="panel" aria-labelledby="mock-heading">
          <div class="section-header">
            <div>
              <h2 id="mock-heading">模拟识别</h2>
              <p>使用固定标签 <code>m4</code> 验证武器查库。</p>
            </div>
            <ElButton
              type="primary"
              :loading="mock.loading"
              @click="run(mock, () => withPlayerInventory(api.mockPrediction))"
            >
              运行模拟识别
            </ElButton>
          </div>
          <ElAlert
            v-if="mock.error"
            :title="mock.error"
            type="error"
            :closable="false"
            show-icon
          />
          <PredictionSummary
            v-if="mock.data"
            :result="mock.data"
            :inventory="player?.inventory"
          />
        </section>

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
                :inventory="player?.inventory"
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
                  特征集合 <code>{{ features.data.feature_set }}</code>
                </p>
                <dl class="feature-list">
                  <div
                    v-for="(value, key) in features.data.features"
                    :key="key"
                  >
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
      </div>

      <section class="panel" aria-labelledby="status-heading">
        <div class="section-header">
          <h2 id="status-heading">系统状态</h2>
          <ElButton
            size="small"
            :loading="system.loading"
            @click="run(system, api.status)"
          >
            刷新
          </ElButton>
        </div>
        <ElAlert
          v-if="system.error"
          :title="system.error"
          type="error"
          :closable="false"
          show-icon
        />
        <dl v-if="system.data" class="capabilities">
          <div v-for="(label, key) in capabilityLabels" :key="key">
            <dt>{{ label }}</dt>
            <dd>
              <ElTag
                :type="
                  system.data.capabilities[key] === 'available'
                    ? 'success'
                    : 'info'
                "
              >
                {{
                  system.data.capabilities[key] === 'available'
                    ? '可用'
                    : '待接入'
                }}
              </ElTag>
            </dd>
          </div>
        </dl>
      </section>
    </div>

    <section class="panel catalog" aria-labelledby="catalog-heading">
      <div class="section-header">
        <h2 id="catalog-heading">课程武器目录</h2>
        <ElButton
          size="small"
          :loading="catalog.loading"
          @click="run(catalog, api.weapons)"
        >
          刷新目录
        </ElButton>
      </div>
      <ElAlert
        v-if="catalog.error"
        :title="catalog.error"
        type="error"
        :closable="false"
        show-icon
      />
      <p v-if="catalog.data?.length === 0">武器库暂无资料。</p>
      <div v-if="catalog.data?.length" class="table-scroll">
        <table aria-labelledby="catalog-heading">
          <thead>
            <tr>
              <th scope="col">武器 ID</th>
              <th scope="col">名称</th>
              <th scope="col">伤害</th>
              <th scope="col">类别</th>
              <th scope="col">射速</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="weapon in catalog.data" :key="weapon.weapon_id">
              <td>{{ weapon.weapon_id }}</td>
              <th scope="row">{{ weapon.weapon_name }}</th>
              <td>{{ weapon.damage ?? '未录入' }}</td>
              <td>{{ weapon.category ?? '未录入' }}</td>
              <td>{{ weapon.fire_rate ?? '未录入' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </main>
</template>
