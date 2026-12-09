<script setup lang="ts">
import { ElAlert, ElButton } from 'element-plus';
import { computed, nextTick, ref, watch } from 'vue';
import { api, ApiError } from './api';
import type { Inventory, Player, Weapon } from './types';
import { weaponPhotos } from './weaponPhotos';

const props = defineProps<{ player: Player; weapons: Weapon[] | null }>();
const emit = defineEmits<{
  updated: [playerId: string, inventory: Inventory];
  expired: [playerId: string];
}>();

const selectedWeaponId = ref<number | ''>('');
const ammo = ref<number | string>('');
const ammoInput = ref<HTMLInputElement | null>(null);
const busy = ref(false);
const error = ref('');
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
    return {
      id,
      amount,
      weapon,
      name,
      photo: weaponPhotos.get(name.trim().toUpperCase()),
    };
  }),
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

function editAmmo(weaponId: number) {
  selectedWeaponId.value = weaponId;
  void nextTick(() => ammoInput.value?.focus());
}
</script>

<template>
  <section class="panel inventory" aria-labelledby="inventory-heading">
    <header class="inventory-header">
      <h2 id="inventory-heading">我的库存</h2>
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
    <ul v-else class="inventory-grid" aria-label="当前玩家持有的武器">
      <li
        v-for="row in rows"
        :key="row.id"
        class="inventory-card"
        :class="{ 'is-selected': selectedWeaponId === row.id }"
      >
        <figure v-if="row.photo" class="inventory-photo">
          <img
            :src="row.photo.image"
            :alt="row.photo.reference ?? `${row.name} 实物照片`"
          />
          <figcaption>
            <span v-if="row.photo.reference">{{ row.photo.reference }} · </span>
            <a :href="row.photo.source" target="_blank" rel="noopener">{{
              row.photo.credit
            }}</a>
            <span aria-hidden="true"> · </span>
            <a
              v-if="row.photo.licenseUrl"
              :href="row.photo.licenseUrl"
              target="_blank"
              rel="noopener"
              >{{ row.photo.license }}</a
            >
            <span v-else>{{ row.photo.license }}</span>
            <span v-if="row.photo.changes"> · {{ row.photo.changes }}</span>
          </figcaption>
        </figure>
        <div v-else class="inventory-photo-placeholder">暂无参考图片</div>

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
  border-top-color: #9d7637;
  background:
    radial-gradient(ellipse at 90% 0, #8e713c20, transparent 32rem),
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
  padding-left: 12px;
  border-left: 1px solid #76633d;
}

.inventory-totals dt,
.inventory-category,
.inventory-ammo dt,
.inventory-attributes dt {
  color: var(--muted);
  font-size: 0.75rem;
  line-height: 1.5;
}

.inventory-totals dd,
.inventory-ammo dd {
  color: var(--accent-hover);
  font-family: var(--mono);
  font-size: 0.8rem;
  overflow-wrap: anywhere;
}

.inventory-totals strong,
.inventory-ammo strong {
  font-size: 1.35rem;
}

.inventory-form {
  padding: 12px 16px;
  border: 1px solid var(--edge);
  border-left: 2px solid var(--accent);
  border-radius: 3px;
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
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 310px), 1fr));
  gap: 14px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.inventory-card {
  display: flex;
  min-width: 0;
  flex-direction: column;
  border: 1px solid #4c4b3c;
  border-radius: 3px;
  background: var(--recess);
  transition: border-color 160ms ease;
}

.inventory-card:is(.is-selected, :focus-within) {
  border-color: var(--accent);
}

.inventory-photo {
  margin: 0;
}

.inventory-photo img,
.inventory-photo-placeholder {
  display: block;
  width: 100%;
  aspect-ratio: 12 / 5;
  border-radius: 2px 2px 0 0;
}

.inventory-photo img {
  padding: 14px;
  object-fit: contain;
  background:
    repeating-linear-gradient(90deg, #55544013 0 1px, transparent 1px 24px),
    repeating-linear-gradient(0deg, #55544013 0 1px, transparent 1px 24px),
    radial-gradient(ellipse, #edece1, #bdbdaf);
}

.inventory-photo-placeholder {
  display: grid;
  place-items: center;
  background: repeating-linear-gradient(
    135deg,
    #20231b 0 12px,
    #24271e 12px 13px
  );
  color: var(--muted);
  font-size: 0.875rem;
}

.inventory-photo figcaption {
  padding: 5px 12px;
  border-bottom: 1px solid var(--edge);
  color: var(--muted);
  font-size: 0.6875rem;
  line-height: 1.5;
}

.inventory-photo a {
  color: var(--accent-hover);
  text-underline-offset: 2px;
}

.inventory-card-body {
  display: grid;
  flex: 1;
  gap: 12px;
  padding: 14px;
}

.inventory-card-heading {
  display: grid;
  grid-template-columns: minmax(0, 1fr) fit-content(56%);
  align-items: start;
  gap: 10px;
}

.inventory-card-heading h3 {
  margin: 2px 0 0;
  font-size: 1.25rem;
  overflow-wrap: anywhere;
}

.inventory-ammo {
  padding: 5px 8px;
  border-left: 2px solid #9d7637;
  background: #f0b95110;
}

.inventory-attributes dd {
  margin-top: 2px;
  font-family: var(--mono);
  font-size: 0.875rem;
}

.inventory-card-actions {
  display: flex;
  flex-wrap: wrap;
  align-self: end;
  justify-content: space-between;
  gap: 4px 8px;
  padding-top: 10px;
  border-top: 1px solid var(--edge);
}

.inventory-card-actions .el-button {
  min-height: 32px;
  margin-left: 0;
}

@media (prefers-reduced-motion: reduce) {
  .inventory-card {
    transition: none;
  }
}
</style>
