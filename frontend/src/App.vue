<script setup lang="ts">
import { ElButton, ElTag } from 'element-plus';
import 'element-plus/es/components/button/style/css';
import 'element-plus/es/components/tag/style/css';
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue';
import { api, ApiError } from './api';
import stockedPlayerAvatar from './assets/avatars/demo-20260001.webp';
import emptyPlayerAvatar from './assets/avatars/demo-20260002.webp';
import brandLogo from './assets/scenes/brand-mark-wide.webp';
import AudioWorkspace from './AudioWorkspace.vue';
import HistoryPanel from './HistoryPanel.vue';
import ModelEvaluation from './ModelEvaluation.vue';
import NailongPet from './NailongPet.vue';
import PlayerAccess from './PlayerAccess.vue';
import PlayerInventory from './PlayerInventory.vue';
import PredictionSummary from './PredictionSummary.vue';
import StatusAlert from './StatusAlert.vue';
import WeaponCatalog from './WeaponCatalog.vue';
import type {
  Capability,
  HistoryRecord,
  Inventory,
  Player,
  PredictionResponse,
  SystemStatus,
  Weapon,
} from './types';
import { useRequestState } from './useRequestState';

const workspaceViews = [
  { id: 'audio', label: '音频识别' },
  { id: 'catalog', label: '武器目录' },
  { id: 'player', label: '玩家档案' },
  { id: 'evaluation', label: '模型评估' },
] as const;

const routeHeadings = {
  audio: 'workspace-heading',
  catalog: 'catalog-heading',
  player: 'player-heading',
  history: 'history-heading',
  system: 'status-heading',
  evaluation: 'evaluation-heading',
} as const;

type WorkspaceRoute = keyof typeof routeHeadings;

function readRoute(): WorkspaceRoute {
  const hash = window.location.hash.slice(1);
  if (hash === 'inventory') return 'player';
  return Object.hasOwn(routeHeadings, hash)
    ? (hash as WorkspaceRoute)
    : 'audio';
}

const activeRoute = ref(readRoute());
const activeView = computed(() => {
  if (activeRoute.value === 'history') return 'player';
  if (activeRoute.value === 'system') return 'audio';
  return activeRoute.value;
});

const capabilityLabels: Record<Capability, string> = {
  upload: '音频上传',
  mock_prediction: '模拟预测',
  prediction: '正式预测',
  distance_prediction: '距离估计',
  audio_features: '音频特征',
  audio_charts: '波形与频谱',
  weapon_catalog: '武器查询',
  weapon_management: '武器信息维护',
  players: '玩家管理',
  inventory: '库存管理',
  history: '历史记录',
};

const system = useRequestState<SystemStatus>();
const capabilityAvailable = (key: Capability) =>
  system.data?.capabilities[key] === 'available';
const catalog = ref<Weapon[] | null>(null);
const history = useRequestState<HistoryRecord[]>({ preserveData: true });
const mock = useRequestState<PredictionResponse>();
const player = ref<Player | null>(null);
const demoAvatars: Partial<Record<string, string>> = {
  '20260001': stockedPlayerAvatar,
  '20260002': emptyPlayerAvatar,
};
const playerAvatar = computed(() =>
  player.value ? demoAvatars[player.value.player_id] : undefined,
);
const playerInitial = computed(
  () => Array.from(player.value?.nickname.trim() ?? '')[0] ?? '?',
);
const playerNotice = ref('');
const sessionId = ref(0);
const restoringSession = ref(true);
const loggingOut = ref(false);

function revealView(moveFocus: boolean) {
  const heading = document.getElementById(routeHeadings[activeRoute.value]);
  if (moveFocus) heading?.focus({ preventScroll: true });
  if (activeRoute.value === 'system') heading?.scrollIntoView();
  else window.scrollTo(0, 0);
}

function handleHashChange() {
  activeRoute.value = readRoute();
  if (player.value) void nextTick(() => revealView(true));
}

function setPlayer(nextPlayer: Player | null) {
  sessionId.value += 1;
  mock.reset();
  history.reset();
  catalog.value = null;
  player.value = nextPlayer;
  playerNotice.value = '';
  if (nextPlayer) {
    void system.run(api.status);
    refreshHistory();
    const focusHeading = !restoringSession.value;
    void nextTick(() => revealView(focusHeading));
    return;
  }

  system.reset();
  const { pathname, search, hash } = window.location;
  if (hash) {
    window.history.replaceState(window.history.state, '', pathname + search);
  }
  activeRoute.value = 'audio';
  void nextTick(() => document.getElementById('access-heading')?.focus());
}

async function logout() {
  const id = sessionId.value;
  loggingOut.value = true;
  try {
    await api.logout();
    if (sessionId.value === id) setPlayer(null);
  } catch (cause) {
    if (sessionId.value === id) {
      playerNotice.value =
        cause instanceof Error ? cause.message : '退出登录失败。';
    }
  } finally {
    loggingOut.value = false;
  }
}

function updateInventory(playerId: string, inventory: Inventory) {
  if (player.value?.player_id === playerId) {
    player.value = { ...player.value, inventory };
    playerNotice.value = '';
  }
}

function expirePlayer(playerId: string, id: number) {
  if (sessionId.value === id && player.value?.player_id === playerId) {
    setPlayer(null);
    playerNotice.value = '登录已失效，请重新登录。';
  }
}

function expireUnauthorized(cause: unknown, playerId: string, id: number) {
  if (!(cause instanceof ApiError) || cause.status !== 401) return false;
  expirePlayer(playerId, id);
  return true;
}

function refreshHistory(id = sessionId.value) {
  const playerId = player.value?.player_id;
  if (!playerId) return;
  void history.run(
    () =>
      api.history(playerId).catch((cause) => {
        expireUnauthorized(cause, playerId, id);
        throw cause;
      }),
    () => sessionId.value === id,
  );
}

async function refreshPlayerInventory(id: number) {
  const currentPlayer = player.value;
  if (!currentPlayer) return;
  const playerId = currentPlayer.player_id;
  const isCurrent = () =>
    sessionId.value === id && player.value === currentPlayer;
  try {
    const inventory = await api.inventory(playerId);
    if (isCurrent()) updateInventory(playerId, inventory);
  } catch (cause) {
    if (isCurrent() && !expireUnauthorized(cause, playerId, id))
      playerNotice.value = '当前玩家库存刷新失败，页面保留上次读取的库存。';
  }
}

const predictionSession = computed(() => {
  const id = sessionId.value;
  const isCurrent = () => sessionId.value === id;
  return {
    isCurrent,
    async predict(action: () => Promise<PredictionResponse>, formal: boolean) {
      const result = await action();
      if (isCurrent() && result.prediction.ok) {
        if (result.weapon) void refreshPlayerInventory(id);
        if (formal) refreshHistory(id);
      }
      return result;
    },
    applyInventory(playerId: string, inventory: Inventory) {
      if (isCurrent()) updateInventory(playerId, inventory);
    },
    expire(playerId: string) {
      expirePlayer(playerId, id);
    },
  };
});

function predictMock() {
  const session = predictionSession.value;
  void mock.run(
    () => session.predict(api.mockPrediction, false),
    session.isCurrent,
  );
}

onMounted(async () => {
  window.addEventListener('hashchange', handleHashChange);
  try {
    setPlayer(await api.currentPlayer());
  } catch (cause) {
    if (!(cause instanceof ApiError && cause.status === 401)) {
      playerNotice.value =
        cause instanceof Error ? cause.message : '读取登录状态失败。';
    }
  } finally {
    restoringSession.value = false;
  }
});

onUnmounted(() => window.removeEventListener('hashchange', handleHashChange));

const scenes = [
  'c16e2f2d122cae77a1cbaca19263df0f2d2214fa',
  'aa1c51a9b45c88e770b443d8d3cd28f3024b0760',
  'bf9b3de5896d4ec7ef9531938b26946cded81fdf',
].map(
  (id) =>
    `https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/578080/${id}/ss_${id}.600x338.jpg?t=1796284799`,
);
const sceneIndex = ref(0);
</script>

<template>
  <div class="scene" :class="{ 'scene-auth': !player }" aria-hidden="true">
    <div class="scene-photo"></div>
    <div class="scene-tint"></div>
    <div class="scene-grid"></div>
    <div class="scene-scan"></div>
    <div class="scene-vignette"></div>
  </div>

  <header class="topbar">
    <div class="topbar-inner">
      <a class="brand" href="#overview">
        <img class="brand-logo" :src="brandLogo" alt="PUBG" />
        <span class="brand-text">
          <strong>武器信息系统</strong>
          <small>Weapon Intel Sys</small>
        </span>
      </a>
      <nav v-if="player" class="section-nav" aria-label="工作区导航">
        <a
          v-for="view in workspaceViews"
          :key="view.id"
          :href="`#${view.id}`"
          :aria-current="activeView === view.id ? 'page' : undefined"
          >{{ view.label }}</a
        >
      </nav>
      <div v-if="player" class="topbar-account">
        <a
          class="api-status"
          :class="{ 'is-online': system.data, 'is-offline': system.error }"
          href="#system"
        >
          {{
            system.error ? 'API 离线' : system.data ? 'API 在线' : '连接 API 中'
          }}
        </a>
        <a
          class="player-badge"
          href="#player"
          :aria-label="`当前玩家 ${player.nickname}，查看玩家档案`"
          :title="player.nickname"
        >
          <span class="player-avatar" aria-hidden="true">
            <img v-if="playerAvatar" :src="playerAvatar" alt="" />
            <template v-else>{{ playerInitial }}</template>
          </span>
          <span class="player-badge-name">{{ player.nickname }}</span>
        </a>
      </div>
    </div>
  </header>

  <main v-if="!player" class="workspace access-workspace">
    <header id="overview" class="masthead">
      <span class="hero-outline" aria-hidden="true">Gunfire</span>
      <div class="hero-copy">
        <img class="hero-logo" :src="brandLogo" alt="PUBG: Battlegrounds" />
        <p class="kicker">Tactical Audio Intel // Erangel</p>
        <h1>枪声<span>识别</span></h1>
        <span class="hero-sub">Gunfire Intelligence</span>
        <p>
          上传 MP3
          枪声录音，由正式部署的识别模型判定武器型号，联动课程武器目录与个人库存，全程保留识别历史。
        </p>
        <ul class="hero-stats" aria-label="系统参数">
          <li><strong>20 MiB</strong><span>单文件上限 · MP3</span></li>
          <li><strong>10/36</strong><span>维音频特征集合</span></li>
          <li><strong>4</strong><span>组模型实验评估</span></li>
        </ul>
      </div>
    </header>
    <div class="access-panel-wrap">
      <PlayerAccess
        :notice="playerNotice"
        :restoring="restoringSession"
        @login="setPlayer"
      />
    </div>
    <footer class="ticker" aria-hidden="true">
      <span>Erangel Tactical Network</span>
      <span>Signal Acquired</span>
      <span>Weapon Intel Sys V2.0</span>
    </footer>
  </main>

  <main v-else class="workspace">
    <div v-show="activeView === 'audio'" id="audio" class="workspace-view">
      <header id="overview" class="masthead workspace-banner">
        <img
          v-for="(src, i) in scenes"
          :key="src"
          :src="src"
          alt=""
          referrerpolicy="no-referrer"
          class="scene-img"
          :class="{ current: i === sceneIndex }"
          @error="($event.target as HTMLImageElement).hidden = true"
        />
        <div class="hero-copy">
          <p class="kicker">Acoustic Analysis // 01</p>
          <h1 id="workspace-heading" tabindex="-1">枪声<span>识别</span>台</h1>
          <span class="hero-sub">Live Fire Analysis</span>
          <p>上传 MP3，识别游戏武器并查看波形、频谱和音频特征。</p>
        </div>
        <div class="victory">
          <strong>大吉大利，今晚吃鸡！</strong>
          <span lang="en">WINNER WINNER CHICKEN DINNER!</span>
        </div>
        <div class="scene-picker" role="group" aria-label="切换横幅背景">
          <button
            v-for="(_, i) in scenes"
            :key="i"
            type="button"
            :aria-label="`实景 B${i + 1}`"
            :aria-pressed="sceneIndex === i"
            @click="sceneIndex = i"
          >
            0{{ i + 1 }}
          </button>
        </div>
      </header>

      <div class="workspace-grid">
        <AudioWorkspace
          :inventory="player.inventory"
          :session="predictionSession"
        />

        <aside class="support-panels" aria-label="识别诊断">
          <section class="panel mock-panel" aria-labelledby="mock-heading">
            <div class="section-header">
              <div>
                <p class="panel-tag" aria-hidden="true">Sandbox // Dry Run</p>
                <h2 id="mock-heading">模拟识别</h2>
                <p>使用固定标签 <code>m4</code> 验证目录匹配。</p>
              </div>
              <img
                class="panel-extra"
                src="./assets/scenes/extra.gif"
                alt=""
                draggable="false"
              />
            </div>
            <ElButton :loading="mock.loading" @click="predictMock">
              运行模拟识别
            </ElButton>
            <StatusAlert :title="mock.error" />
            <PredictionSummary
              v-if="mock.data"
              :result="mock.data"
              :inventory="player.inventory"
            />
          </section>

          <section
            v-if="activeRoute === 'system'"
            id="system"
            class="panel"
            aria-labelledby="status-heading"
          >
            <div class="section-header">
              <div>
                <p class="panel-tag" aria-hidden="true">Uplink // Status</p>
                <h2 id="status-heading" tabindex="-1">系统状态</h2>
                <p v-if="system.data" class="api-version">
                  API V{{ system.data.api_version }}
                </p>
              </div>
              <ElButton
                size="small"
                :loading="system.loading"
                @click="system.run(api.status)"
              >
                刷新
              </ElButton>
            </div>
            <StatusAlert :title="system.error" />
            <dl v-if="system.data" class="capabilities">
              <div v-for="(label, key) in capabilityLabels" :key="key">
                <dt>{{ label }}</dt>
                <dd>
                  <ElTag
                    size="small"
                    :type="capabilityAvailable(key) ? 'success' : 'info'"
                  >
                    {{ capabilityAvailable(key) ? '可用' : '待接入' }}
                  </ElTag>
                </dd>
              </div>
            </dl>
          </section>
        </aside>
      </div>
    </div>

    <WeaponCatalog
      v-show="activeView === 'catalog'"
      id="catalog"
      :active="activeView === 'catalog'"
      :player="player"
      :session-id="sessionId"
      @loaded="catalog = $event"
      @expired="expirePlayer"
    />

    <div v-show="activeView === 'player'" id="player" class="workspace-view">
      <section class="panel player-profile" aria-labelledby="player-heading">
        <div class="section-header">
          <div class="player-profile-identity">
            <span
              class="player-avatar player-profile-avatar"
              aria-hidden="true"
            >
              <img v-if="playerAvatar" :src="playerAvatar" alt="" />
              <span v-else>{{ playerInitial }}</span>
            </span>
            <div>
              <p class="panel-tag" aria-hidden="true">Operative // Profile</p>
              <h1 id="player-heading" class="view-title" tabindex="-1">
                玩家档案
              </h1>
              <p>
                <strong>{{ player.nickname }}</strong> ·
                <code>{{ player.player_id }}</code>
              </p>
            </div>
          </div>
          <ElButton :loading="loggingOut" @click="logout">退出登录</ElButton>
        </div>
        <StatusAlert :title="playerNotice" type="warning" />
        <nav class="view-switcher" aria-label="玩家档案导航">
          <a
            href="#player"
            :aria-current="activeRoute === 'player' ? 'page' : undefined"
            >我的库存</a
          >
          <a
            href="#history"
            :aria-current="activeRoute === 'history' ? 'page' : undefined"
            >识别历史</a
          >
        </nav>
      </section>
      <PlayerInventory
        v-show="activeRoute !== 'history'"
        id="inventory"
        :key="sessionId"
        :player="player"
        :weapons="catalog"
        @updated="predictionSession.applyInventory"
        @expired="predictionSession.expire"
      />
      <HistoryPanel
        v-show="activeRoute === 'history'"
        id="history"
        :records="history.data"
        :weapons="catalog"
        :loading="history.loading"
        :error="history.error"
        @refresh="refreshHistory()"
      />
    </div>
    <ModelEvaluation v-show="activeView === 'evaluation'" id="evaluation" />
  </main>

  <NailongPet />
</template>
