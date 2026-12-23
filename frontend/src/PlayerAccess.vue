<script setup lang="ts">
import { ElButton } from 'element-plus';
import { ref, toRefs } from 'vue';
import { api } from './api';
import StatusAlert from './StatusAlert.vue';
import type { Player } from './types';
import { useRequestState } from './useRequestState';

defineProps<{ notice: string; restoring: boolean }>();
const emit = defineEmits<{ login: [player: Player] }>();

const mode = ref<'login' | 'register'>('login');
const playerId = ref('');
const nickname = ref('');
const password = ref('');
const request = useRequestState<void>();
const { loading: busy, error } = toRefs(request);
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

async function submit() {
  await request.run(async () => {
    if (mode.value === 'register') {
      const created = await api.createPlayer(nickname.value, password.value);
      changeMode('login');
      playerId.value = created.player_id;
      createdPlayerId.value = created.player_id;
      nickname.value = '';
      return;
    }
    const player = await api.login(playerId.value, password.value);
    emit('login', player);
  });
  password.value = '';
}
</script>

<template>
  <section class="panel access-panel" aria-labelledby="access-heading">
    <p class="panel-tag" aria-hidden="true">Access Terminal // Auth</p>
    <h2 id="access-heading" tabindex="-1">
      {{ mode === 'login' ? '玩家登录' : '创建玩家' }}
    </h2>

    <StatusAlert :title="error || notice" :type="error ? 'error' : 'warning'" />

    <p v-if="restoring" class="access-restoring" role="status">
      正在检查登录状态…
    </p>
    <template v-else>
      <StatusAlert
        v-if="createdPlayerId"
        :title="`创建成功，玩家编号 ${createdPlayerId}。请使用刚设置的密码登录。`"
        type="success"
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
          课堂演示密码 <code>{{ demoPassword }}</code> · 一键填入演示账号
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

<style scoped>
.access-panel {
  padding: clamp(20px, 2.6vw, 32px);
  border-top: 2px solid var(--accent);
}

.access-panel h2 {
  font-size: 1.35rem;
}

.access-restoring {
  color: var(--muted);
  font: 0.8rem var(--mono);
  letter-spacing: 0.1em;
}
</style>
