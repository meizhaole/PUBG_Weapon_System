<script setup lang="ts">
import { ElAlert, ElButton, ElTag } from 'element-plus';
import 'element-plus/es/components/alert/style/css';
import 'element-plus/es/components/button/style/css';
import 'element-plus/es/components/tag/style/css';
import { computed, onMounted, ref } from 'vue';
import { api, ApiError } from './api';
import AudioWorkspace from './AudioWorkspace.vue';
import PlayerAccess from './PlayerAccess.vue';
import PlayerInventory from './PlayerInventory.vue';
import PredictionSummary from './PredictionSummary.vue';
import type {
  Capability,
  Inventory,
  Player,
  PredictionResponse,
  SystemStatus,
  Weapon,
} from './types';
import { useRequestState } from './useRequestState';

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

const { state: system, run: runSystem } = useRequestState<SystemStatus>();
const { state: catalog, run: runCatalog } = useRequestState<Weapon[]>({
  preserveData: true,
});
const {
  state: mock,
  run: runMock,
  reset: resetMock,
} = useRequestState<PredictionResponse>();
const player = ref<Player | null>(null);
const playerNotice = ref('');
const sessionId = ref(0);

function setPlayer(nextPlayer: Player | null) {
  sessionId.value += 1;
  resetMock();
  player.value = nextPlayer;
  playerNotice.value = '';
}

function updateInventory(playerId: string, inventory: Inventory) {
  if (player.value?.player_id === playerId) {
    player.value = { ...player.value, inventory };
    playerNotice.value = '';
  }
}

function expirePlayer(playerId: string) {
  if (player.value?.player_id === playerId) {
    setPlayer(null);
    playerNotice.value = '登录已失效，请重新登录。';
  }
}

async function refreshPlayerInventory(isCurrent: () => boolean) {
  const currentPlayer = player.value;
  if (!currentPlayer) return;

  try {
    const inventory = await api.inventory(currentPlayer.player_id);
    if (isCurrent() && player.value === currentPlayer)
      updateInventory(currentPlayer.player_id, inventory);
  } catch (cause) {
    if (isCurrent() && player.value === currentPlayer) {
      if (cause instanceof ApiError && cause.status === 401) {
        expirePlayer(currentPlayer.player_id);
      } else {
        playerNotice.value = '当前玩家库存刷新失败，页面保留上次读取的库存。';
      }
    }
  }
}

const predictionSession = computed(() => {
  const id = sessionId.value;
  const isCurrent = () => sessionId.value === id;
  return {
    isCurrent,
    async predict(action: () => Promise<PredictionResponse>) {
      const result = await action();
      if (result.weapon && isCurrent()) void refreshPlayerInventory(isCurrent);
      return result;
    },
    applyInventory(playerId: string, inventory: Inventory) {
      if (isCurrent()) updateInventory(playerId, inventory);
    },
    expire(playerId: string) {
      if (isCurrent()) expirePlayer(playerId);
    },
  };
});

function predictMock() {
  const session = predictionSession.value;
  void runMock(() => session.predict(api.mockPrediction), session.isCurrent);
}

onMounted(() => {
  void runSystem(api.status);
  void runCatalog(api.weapons);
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
      :key="sessionId"
      :player="player"
      :weapons="catalog.data"
      @updated="predictionSession.applyInventory"
      @expired="predictionSession.expire"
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
              @click="predictMock"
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

        <AudioWorkspace
          :inventory="player?.inventory"
          :session="predictionSession"
        />
      </div>

      <section class="panel" aria-labelledby="status-heading">
        <div class="section-header">
          <h2 id="status-heading">系统状态</h2>
          <ElButton
            size="small"
            :loading="system.loading"
            @click="runSystem(api.status)"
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
          @click="runCatalog(api.weapons)"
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
