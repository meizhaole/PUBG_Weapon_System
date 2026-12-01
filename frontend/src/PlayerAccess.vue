<script setup lang="ts">
import { ElAlert, ElButton } from 'element-plus';
import { onMounted, ref } from 'vue';
import { api, ApiError } from './api';
import type { Player } from './types';

const player = defineModel<Player | null>({ required: true });
defineProps<{ notice: string }>();

const mode = ref<'login' | 'register'>('login');
const playerId = ref('');
const nickname = ref('');
const password = ref('');
const restoring = ref(true);
const busy = ref(false);
const error = ref('');
const createdPlayerId = ref('');
const demoPassword = '666666';
const demoAccounts = [
  { playerId: '20260001', label: '预配库存' },
  { playerId: '20260002', label: '初始空库存' },
];

function changeMode(nextMode: 'login' | 'register') {
  mode.value = nextMode;
  error.value = '';
  password.value = '';
  createdPlayerId.value = '';
}

function fillDemoAccount(id: string) {
  playerId.value = id;
  password.value = demoPassword;
  error.value = '';
}

async function perform(action: () => Promise<void>) {
  busy.value = true;
  error.value = '';
  try {
    await action();
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '请求失败。';
  } finally {
    busy.value = false;
  }
}

async function submit() {
  await perform(async () => {
    if (mode.value === 'register') {
      const created = await api.createPlayer({
        nickname: nickname.value,
        password: password.value,
      });
      changeMode('login');
      playerId.value = created.player_id;
      createdPlayerId.value = created.player_id;
      nickname.value = '';
      return;
    }
    player.value = await api.login({
      player_id: playerId.value,
      password: password.value,
    });
    createdPlayerId.value = '';
  });
  password.value = '';
}

async function logout() {
  await perform(async () => {
    await api.logout();
    player.value = null;
    playerId.value = '';
    changeMode('login');
  });
}

onMounted(async () => {
  try {
    player.value = await api.currentPlayer();
  } catch (cause) {
    if (!(cause instanceof ApiError && cause.status === 401)) {
      error.value =
        cause instanceof Error ? cause.message : '读取登录状态失败。';
    }
  } finally {
    restoring.value = false;
  }
});
</script>

<template>
  <section class="panel player-panel" aria-labelledby="player-heading">
    <div class="section-header">
      <div>
        <h2 id="player-heading">
          {{ player ? '当前玩家' : mode === 'login' ? '玩家登录' : '创建玩家' }}
        </h2>
        <p v-if="player">
          <strong>{{ player.nickname }}</strong> ·
          <code>{{ player.player_id }}</code>
        </p>
      </div>
      <ElButton v-if="player" :loading="busy" @click="logout">
        退出登录
      </ElButton>
    </div>

    <ElAlert
      v-if="error || notice"
      :title="error || notice"
      :type="error ? 'error' : 'warning'"
      :closable="false"
      show-icon
    />

    <p v-if="restoring" role="status">正在检查登录状态…</p>
    <template v-else-if="!player">
      <ElAlert
        v-if="createdPlayerId"
        :title="`创建成功，玩家编号 ${createdPlayerId}。请使用刚设置的密码登录。`"
        type="success"
        :closable="false"
        show-icon
      />
      <form class="player-form" @submit.prevent="submit">
        <label v-if="mode === 'login'">
          玩家编号
          <input
            v-model.trim="playerId"
            class="player-field"
            name="player_id"
            inputmode="numeric"
            autocomplete="username"
            pattern="2026[0-9]{4}"
            maxlength="8"
            placeholder="例如 20260001"
            :disabled="busy"
            required
          />
        </label>
        <label v-else>
          玩家昵称
          <input
            v-model.trim="nickname"
            class="player-field"
            name="nickname"
            autocomplete="nickname"
            maxlength="64"
            :disabled="busy"
            required
          />
        </label>
        <label>
          {{ mode === 'login' ? '密码' : '设置密码' }}
          <input
            v-model="password"
            class="player-field"
            name="password"
            type="password"
            :autocomplete="
              mode === 'login' ? 'current-password' : 'new-password'
            "
            maxlength="128"
            :disabled="busy"
            required
          />
        </label>
        <div class="actions">
          <ElButton type="primary" native-type="submit" :loading="busy">
            {{ mode === 'login' ? '登录' : '创建玩家' }}
          </ElButton>
          <ElButton
            :disabled="busy"
            @click="changeMode(mode === 'login' ? 'register' : 'login')"
          >
            {{ mode === 'login' ? '创建玩家' : '返回登录' }}
          </ElButton>
        </div>
      </form>

      <div v-if="mode === 'login'" class="demo-accounts">
        <p>
          课堂演示密码 <code>{{ demoPassword }}</code>
        </p>
        <div class="actions">
          <ElButton
            v-for="account in demoAccounts"
            :key="account.playerId"
            size="small"
            :disabled="busy"
            @click="fillDemoAccount(account.playerId)"
          >
            <code>{{ account.playerId }}</code> · {{ account.label }}
          </ElButton>
        </div>
      </div>
    </template>
  </section>
</template>
