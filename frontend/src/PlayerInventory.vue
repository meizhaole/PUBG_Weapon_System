<script setup lang="ts">
import { ElButton } from 'element-plus';
import { computed, nextTick, ref, toRefs, watch } from 'vue';
import { api, ApiError } from './api';
import StatusAlert from './StatusAlert.vue';
import type { Inventory, Player, Weapon } from './types';
import { useRequestState } from './useRequestState';
import WeaponPhoto from './WeaponPhoto.vue';

const props = defineProps<{ player: Player; weapons: Weapon[] | null }>();
const emit = defineEmits<{
  updated: [playerId: string, inventory: Inventory];
  expired: [playerId: string];
}>();

const selectedWeaponId = ref<number | ''>('');
const ammo = ref<number | string>('');
const ammoInput = ref<HTMLInputElement | null>(null);
const request = useRequestState<void>({ fallbackError: '库存操作失败。' });
const { loading: busy, error } = toRefs(request);
const feedback = ref('');
const maxAmmo = Number.MAX_SAFE_INTEGER;
const selectedWeapon = computed(() =>
  props.weapons?.find((weapon) => weapon.weapon_id === selectedWeaponId.value),
);

const rows = computed(() =>
  Object.entries(props.player.inventory).map(([key, amount]) => {
    const id = Number(key);
    const weapon = props.weapons?.find((item) => item.weapon_id === id);
    const name = weapon?.weapon_name ?? `武器编号 ${id}`;
    return { id, amount, weapon, name };
  }),
);
const query = ref('');
const stocked = ref(false);
const visibleRows = computed(() =>
  rows.value.filter(
    (row) =>
      row.name.toLowerCase().includes(query.value.trim().toLowerCase()) &&
      (!stocked.value || row.amount > 0),
  ),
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

function perform(action: () => Promise<Inventory>, notice: string) {
  const playerId = props.player.player_id;
  feedback.value = '';
  return request.run(async () => {
    try {
      emit('updated', playerId, await action());
      feedback.value = notice;
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 401) {
        emit('expired', playerId);
      } else {
        throw cause;
      }
    }
  });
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
    () => api.saveInventory(props.player.player_id, weapon.weapon_id, amount),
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

function editAmmo(weaponId: number) {
  selectedWeaponId.value = weaponId;
  void nextTick(() => ammoInput.value?.focus());
}
</script>

<template>
  <section class="panel inventory" aria-labelledby="inventory-heading">
    <header class="inventory-header">
      <div>
        <p class="panel-tag" aria-hidden="true">Loadout // Inventory</p>
        <h2 id="inventory-heading">我的库存</h2>
      </div>
      <dl class="inventory-totals">
        <div>
          <dt>持有武器</dt>
          <dd>
            <strong>{{ rows.length }}</strong> 种
          </dd>
        </div>
        <div>
          <dt>剩余弹药合计</dt>
          <dd>
            <strong>{{ totalAmmo }}</strong> 发
          </dd>
        </div>
      </dl>
    </header>

    <form class="player-form inventory-form" @submit.prevent="save">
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
          ref="ammoInput"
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

    <StatusAlert :title="error" />
    <p v-if="feedback" class="inventory-feedback" role="status">
      {{ feedback }}
    </p>
    <div v-if="rows.length" class="player-form">
      <label
        >库存名称<input v-model="query" type="search" class="player-field"
      /></label>
      <label><input v-model="stocked" type="checkbox" /> 仅看有余弹</label>
    </div>
    <p v-if="rows.length && !visibleRows.length">无符合条件的库存。</p>
    <p v-else-if="!rows.length" class="inventory-empty">当前玩家库存为空。</p>
    <ul v-else class="inventory-grid" aria-label="当前玩家持有的武器">
      <li
        v-for="row in visibleRows"
        :key="row.id"
        class="inventory-card"
        :class="{ 'is-selected': selectedWeaponId === row.id }"
      >
        <WeaponPhoto :name="row.name" inventory />

        <div class="inventory-card-body">
          <div class="inventory-card-heading">
            <div>
              <p class="inventory-category">
                {{ row.weapon?.category ?? '类别未录入' }}
              </p>
              <h3>{{ row.name }}</h3>
            </div>
            <dl class="inventory-ammo">
              <dt>剩余弹药</dt>
              <dd>
                <strong>{{ row.amount }}</strong> 发
              </dd>
            </dl>
          </div>

          <dl class="inventory-attributes">
            <div>
              <dt>伤害</dt>
              <dd>{{ row.weapon?.damage ?? '未录入' }}</dd>
              <span
                v-if="typeof row.weapon?.damage === 'number'"
                class="stat-bar"
                aria-hidden="true"
              >
                <i
                  :style="{
                    width: `${Math.min(100, Math.max(0, row.weapon.damage))}%`,
                  }"
                ></i>
              </span>
            </div>
            <div v-if="typeof row.weapon?.fire_rate === 'number'">
              <dt>射速</dt>
              <dd>{{ row.weapon.fire_rate }}</dd>
            </div>
          </dl>

          <div class="inventory-card-actions">
            <ElButton
              size="small"
              :aria-label="`修改 ${row.name} 弹药`"
              :disabled="busy || !row.weapon"
              @click="editAmmo(row.id)"
            >
              修改弹药
            </ElButton>
            <ElButton
              text
              type="danger"
              size="small"
              :aria-label="`移除 ${row.name}`"
              :disabled="busy"
              @click="remove(row.id, row.name)"
            >
              移除
            </ElButton>
          </div>
        </div>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.inventory {
  border-top: 1px solid var(--accent-lo);
  background:
    radial-gradient(
      ellipse at 88% 0,
      rgba(242, 169, 0, 0.07),
      transparent 30rem
    ),
    var(--panel);
}

.inventory-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px 24px;
}

.inventory-header h2 {
  font-size: clamp(1.3rem, 2.9vw, 2rem);
}

.inventory-totals,
.inventory-attributes {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 20px;
}

.inventory-totals > div {
  padding: 4px 8px 4px 14px;
  border-left: 2px solid var(--accent-lo);
  background: linear-gradient(90deg, rgba(242, 169, 0, 0.06), transparent);
}

.inventory-totals dt,
.inventory-category,
.inventory-ammo dt,
.inventory-attributes dt {
  color: var(--muted);
  font-size: 0.75rem;
  line-height: 1.5;
}

.inventory-totals dt {
  font: 0.62rem var(--mono);
  letter-spacing: 0.2em;
  text-transform: uppercase;
}

.inventory-totals dd,
.inventory-ammo dd {
  color: var(--accent-hi);
  font-family: var(--mono);
  font-size: 0.8rem;
  overflow-wrap: anywhere;
}

.inventory-totals strong {
  font: 600 1.7rem/1.1 var(--display);
  letter-spacing: 0.05em;
}

.inventory-ammo strong {
  font: 600 1.5rem/1 var(--display);
  letter-spacing: 0.05em;
}

.inventory-form {
  padding: 14px 16px;
  border: 1px solid var(--edge);
  border-left: 2px solid var(--accent);
  background: var(--recess);
}

.inventory-form label:first-child {
  flex: 1 1 210px;
}

.inventory-form .player-field {
  width: 100%;
}

.inventory-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 320px), 1fr));
  gap: 16px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.inventory-card {
  position: relative;
  display: flex;
  min-width: 0;
  flex-direction: column;
  border: 1px solid var(--edge-hi);
  background: var(--recess);
  transition:
    border-color 160ms ease,
    transform 160ms ease,
    box-shadow 160ms ease;
}

.inventory-card::before {
  position: absolute;
  top: -1px;
  left: -1px;
  z-index: 1;
  width: 12px;
  height: 12px;
  border: solid var(--accent);
  border-width: 2px 0 0 2px;
  content: '';
  opacity: 0;
  transition: opacity 160ms ease;
}

.inventory-card:hover {
  border-color: #575c48;
  box-shadow: 0 14px 30px rgba(0, 0, 0, 0.45);
  transform: translateY(-2px);
}

.inventory-card:is(.is-selected, :focus-within) {
  border-color: var(--accent);
  box-shadow: 0 0 22px rgba(242, 169, 0, 0.14);
}

.inventory-card:is(.is-selected, :focus-within)::before,
.inventory-card:hover::before {
  opacity: 1;
}

.inventory-card-body {
  display: grid;
  flex: 1;
  gap: 12px;
  padding: 14px 16px;
}

.inventory-card-heading {
  display: grid;
  grid-template-columns: minmax(0, 1fr) fit-content(56%);
  align-items: start;
  gap: 10px;
}

.inventory-category {
  font: 0.62rem var(--mono);
  letter-spacing: 0.2em;
  text-transform: uppercase;
}

.inventory-card-heading h3 {
  margin: 3px 0 0;
  font: 600 1.55rem/1 var(--display);
  letter-spacing: 0.05em;
  text-transform: uppercase;
  overflow-wrap: anywhere;
}

.inventory-ammo {
  padding: 6px 10px;
  border-left: 2px solid var(--accent-lo);
  background: rgba(242, 169, 0, 0.07);
}

.inventory-attributes > div {
  min-width: 90px;
}

.inventory-attributes dd {
  margin-top: 2px;
  font-family: var(--mono);
  font-size: 0.875rem;
  color: var(--ink);
}

.stat-bar {
  display: block;
  width: 100%;
  max-width: 130px;
  height: 4px;
  margin-top: 6px;
  background: #232620;
  overflow: hidden;
}

.stat-bar i {
  display: block;
  height: 100%;
  background: linear-gradient(90deg, var(--accent-lo), var(--accent));
  box-shadow: 0 0 8px rgba(242, 169, 0, 0.5);
}

.inventory-card-actions {
  display: flex;
  flex-wrap: wrap;
  align-self: end;
  justify-content: space-between;
  gap: 4px 8px;
  padding-top: 12px;
  border-top: 1px solid var(--edge);
}

.inventory-card-actions .el-button {
  min-height: 32px;
  margin-left: 0;
}

@media (prefers-reduced-motion: reduce) {
  .inventory-card,
  .inventory-card::before {
    transition: none;
  }

  .inventory-card:hover {
    transform: none;
  }
}
</style>
