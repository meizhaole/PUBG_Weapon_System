<script setup lang="ts">
import { ElAlert, ElButton } from 'element-plus';
import { computed, ref, watch } from 'vue';
import { api, ApiError } from './api';
import type { Inventory, Player, Weapon } from './types';

const props = defineProps<{ player: Player; weapons: Weapon[] | null }>();
const emit = defineEmits<{
  updated: [playerId: string, inventory: Inventory];
  expired: [playerId: string];
}>();

const selectedWeaponId = ref<number | ''>('');
const ammo = ref<number | string>('');
const busy = ref(false);
const error = ref('');
const feedback = ref('');
const maxAmmo = Number.MAX_SAFE_INTEGER;
const selectedWeapon = computed(() =>
  props.weapons?.find((weapon) => weapon.weapon_id === selectedWeaponId.value),
);

const rows = computed(() =>
  Object.entries(props.player.inventory).map(([id, amount]) => ({
    id: Number(id),
    amount,
    weapon: props.weapons?.find((weapon) => weapon.weapon_id === Number(id)),
  })),
);
const hasFireRate = computed(() =>
  rows.value.some((row) => typeof row.weapon?.fire_rate === 'number'),
);
const totalAmmo = computed(() =>
  rows.value.reduce((total, row) => total + BigInt(row.amount), 0n).toString(),
);
const updating = computed(
  () => props.player.inventory[selectedWeaponId.value] !== undefined,
);

watch(selectedWeaponId, (id) => {
  ammo.value = id === '' ? '' : (props.player.inventory[id] ?? 0);
});

watch(selectedWeapon, (weapon) => {
  if (!weapon) selectedWeaponId.value = '';
});

async function perform(action: () => Promise<Inventory>, notice: string) {
  busy.value = true;
  feedback.value = '';
  error.value = '';
  try {
    const inventory = await action();
    emit('updated', props.player.player_id, inventory);
    feedback.value = notice;
  } catch (cause) {
    if (cause instanceof ApiError && cause.status === 401) {
      emit('expired', props.player.player_id);
    } else {
      error.value = cause instanceof Error ? cause.message : '库存操作失败。';
    }
  } finally {
    busy.value = false;
  }
}

function save() {
  const weapon = selectedWeapon.value;
  const amount = ammo.value;
  if (
    !weapon ||
    typeof amount !== 'number' ||
    !Number.isSafeInteger(amount) ||
    amount < 0
  ) {
    error.value = '请选择武器，并输入有效的非负整数弹药数。';
    feedback.value = '';
    return;
  }
  void perform(
    () =>
      api.saveInventory(props.player.player_id, weapon.weapon_id, {
        ammo: amount,
      }),
    updating.value
      ? `已更新 ${weapon.weapon_name} 的弹药。`
      : `已添加 ${weapon.weapon_name}。`,
  );
}

function remove(weaponId: number, name: string) {
  if (selectedWeaponId.value === weaponId) selectedWeaponId.value = '';
  void perform(
    () => api.removeInventory(props.player.player_id, weaponId),
    `已移除 ${name}。`,
  );
}
</script>

<template>
  <section class="panel" aria-labelledby="inventory-heading">
    <div class="section-header">
      <h2 id="inventory-heading">我的库存</h2>
      <p>
        持有 {{ rows.length }} 种武器 · 剩余弹药合计
        <strong>{{ totalAmmo }}</strong> 发
      </p>
    </div>

    <form class="player-form" @submit.prevent="save">
      <label>
        从武器库选择
        <select
          v-model="selectedWeaponId"
          class="player-field"
          :disabled="busy || !weapons?.length"
          required
        >
          <option value="" disabled>选择武器</option>
          <option
            v-for="weapon in weapons"
            :key="weapon.weapon_id"
            :value="weapon.weapon_id"
          >
            {{ weapon.weapon_name
            }}{{ weapon.category ? ` · ${weapon.category}` : '' }}
          </option>
        </select>
      </label>
      <label>
        剩余弹药
        <input
          v-model.number="ammo"
          class="player-field"
          type="number"
          min="0"
          :max="maxAmmo"
          step="1"
          :disabled="busy || selectedWeaponId === ''"
          required
        />
      </label>
      <ElButton
        type="primary"
        native-type="submit"
        :loading="busy"
        :disabled="selectedWeaponId === ''"
      >
        {{ updating ? '更新弹药' : '添加武器' }}
      </ElButton>
    </form>

    <ElAlert
      v-if="error"
      :title="error"
      type="error"
      :closable="false"
      show-icon
    />
    <p v-if="feedback" class="inventory-feedback" role="status">
      {{ feedback }}
    </p>
    <p v-if="!rows.length" class="inventory-empty">当前玩家库存为空。</p>
    <div v-else class="table-scroll">
      <table aria-label="当前玩家持有的武器">
        <thead>
          <tr>
            <th scope="col">武器</th>
            <th scope="col">类别</th>
            <th scope="col">伤害</th>
            <th v-if="hasFireRate" scope="col">射速</th>
            <th scope="col">库存弹药</th>
            <th scope="col">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.id">
            <th scope="row">
              {{ row.weapon?.weapon_name ?? `武器编号 ${row.id}` }}
            </th>
            <td>{{ row.weapon?.category ?? '未录入' }}</td>
            <td>{{ row.weapon?.damage ?? '未录入' }}</td>
            <td v-if="hasFireRate">{{ row.weapon?.fire_rate ?? '未录入' }}</td>
            <td>{{ row.amount }} 发</td>
            <td>
              <ElButton
                text
                type="danger"
                :aria-label="`移除 ${row.weapon?.weapon_name ?? row.id}`"
                :disabled="busy"
                @click="
                  remove(row.id, row.weapon?.weapon_name ?? `武器 ${row.id}`)
                "
              >
                移除
              </ElButton>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
