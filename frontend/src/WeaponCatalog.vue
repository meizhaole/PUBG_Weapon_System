<script setup lang="ts">
import { ElAlert, ElButton, ElDialog, ElOption, ElSelect } from 'element-plus';
import 'element-plus/es/components/dialog/style/css';
import 'element-plus/es/components/option/style/css';
import 'element-plus/es/components/select/style/css';
import { computed, onMounted, ref, watch } from 'vue';
import { api, ApiError } from './api';
import type { Player, Weapon, WeaponPatch, WeaponSortField } from './types';
import { useRequestState } from './useRequestState';

const props = defineProps<{
  active: boolean;
  player: Player | null;
  sessionId: number;
}>();
const emit = defineEmits<{
  loaded: [weapons: Weapon[]];
  expired: [playerId: string, sessionId: number];
}>();

const sortBy = ref<WeaponSortField>('weapon_id');
const descending = ref(false);
const { state: catalog, run } = useRequestState<Weapon[]>({
  preserveData: true,
});
const hasFireRate = computed(() =>
  catalog.data?.some((weapon) => typeof weapon.fire_rate === 'number'),
);
const categoryOptions = computed(() =>
  [
    ...new Set(
      catalog.data?.flatMap(({ category }) => (category ? [category] : [])),
    ),
  ].sort((a, b) => a.localeCompare(b, 'zh-CN')),
);

function loadCatalog() {
  return run(() =>
    api.weapons({ sort_by: sortBy.value, descending: descending.value }),
  );
}

onMounted(loadCatalog);
watch(
  () => catalog.data,
  (weapons) => {
    if (!weapons) return;
    if (sortBy.value === 'fire_rate' && !hasFireRate.value) {
      // 所有射速为空时，接口已按武器编号升序返回。
      sortBy.value = 'weapon_id';
      descending.value = false;
    }
    emit('loaded', weapons);
  },
);

interface WeaponDraft {
  original: Weapon | null;
  templateId: number | '';
  weaponId: number | '';
  name: string;
  damage: number | '';
  category: string;
  fireRate: number | '';
}

const managing = ref(false);
const denied = ref('');
const saving = ref(false);
const operationError = ref('');
const feedback = ref('');
const draft = ref<WeaponDraft | null>(null);
const deleteTarget = ref<Weapon | null>(null);
const showManagement = computed(() => !!props.player && !denied.value);
const lastCourseWeaponId = 6;
const maxSafeInteger = Number.MAX_SAFE_INTEGER;
const writeErrorHints = new Map([
  ['WEAPON_ID_CONFLICT', '请更换武器编号后重试。'],
  ['WEAPON_IN_INVENTORY', '请由持有该武器的玩家先从各自库存中移除。'],
  ['WEAPON_NOT_FOUND', '请关闭弹窗，从刷新后的目录重新选择。'],
]);

function clearOperation() {
  draft.value = null;
  deleteTarget.value = null;
  operationError.value = '';
}

function closeOperation() {
  if (!saving.value) clearOperation();
}

watch(
  () => props.sessionId,
  () => {
    managing.value = false;
    denied.value = '';
    saving.value = false;
    feedback.value = '';
    clearOperation();
  },
);

function editWeapon(weapon: Weapon | null) {
  operationError.value = '';
  feedback.value = '';
  const highestCatalogId = catalog.data?.reduce(
    (highest, { weapon_id: weaponId }) =>
      Number.isSafeInteger(weaponId) ? Math.max(highest, weaponId) : highest,
    lastCourseWeaponId,
  );
  draft.value = {
    original: weapon,
    templateId: '',
    weaponId:
      weapon?.weapon_id ??
      (highestCatalogId !== undefined && highestCatalogId < maxSafeInteger
        ? highestCatalogId + 1
        : ''),
    name: weapon?.weapon_name ?? '',
    damage: weapon?.damage ?? '',
    category: weapon?.category ?? '',
    fireRate: weapon?.fire_rate ?? '',
  };
}

function applyWeaponTemplate(weaponId: number) {
  const form = draft.value;
  const weapon = catalog.data?.find((entry) => entry.weapon_id === weaponId);
  if (!form || form.original || !weapon) return;
  form.category = weapon.category ?? '';
  form.damage = weapon.damage ?? '';
  form.fireRate = weapon.fire_rate ?? '';
}

function confirmDeletion(weapon: Weapon) {
  operationError.value = '';
  feedback.value = '';
  deleteTarget.value = weapon;
}

async function saveChange(action: () => Promise<unknown>, notice: string) {
  const { player, sessionId } = props;
  if (!player || !showManagement.value || saving.value) return;
  saving.value = true;
  operationError.value = '';
  try {
    await action();
    if (props.sessionId === sessionId) {
      clearOperation();
      feedback.value = notice;
    }
    // 目录是公开的，全局写入成功后刷新库存和历史共用的目录数据。
    void loadCatalog();
  } catch (cause) {
    if (props.sessionId !== sessionId) return;
    if (cause instanceof ApiError && cause.status === 401) {
      emit('expired', player.player_id, sessionId);
      return;
    }
    if (cause instanceof ApiError && cause.status === 403) {
      managing.value = false;
      denied.value = cause.message;
      clearOperation();
      return;
    }
    operationError.value =
      cause instanceof Error ? cause.message : '目录操作失败。';
    if (cause instanceof ApiError) {
      operationError.value += writeErrorHints.get(cause.code ?? '') ?? '';
      if (cause.status === 404) void loadCatalog();
    }
  } finally {
    if (props.sessionId === sessionId) saving.value = false;
  }
}

function saveWeapon() {
  const form = draft.value;
  if (!form) return;

  const { original, weaponId, damage, category, fireRate } = form;
  const name = form.name.trim();
  if (!name) {
    operationError.value = '请输入武器名称。';
    return;
  }

  const changes: WeaponPatch = {};
  if (name !== original?.weapon_name) changes.weapon_name = name;
  if (damage !== (original?.damage ?? '')) {
    if (damage !== '' && (!Number.isSafeInteger(damage) || damage < 0)) {
      operationError.value = '伤害必须是非负整数。';
      return;
    }
    changes.damage = damage === '' ? null : damage;
  }
  if (category !== (original?.category ?? ''))
    changes.category = category || null;
  if (fireRate !== (original?.fire_rate ?? '')) {
    if (fireRate !== '' && (!Number.isFinite(fireRate) || fireRate < 0)) {
      operationError.value = '射速必须是非负有限数值。';
      return;
    }
    changes.fire_rate = fireRate === '' ? null : fireRate;
  }

  if (original) {
    if (!Object.keys(changes).length) {
      operationError.value = '请至少修改一项武器资料。';
      return;
    }
    void saveChange(
      () => api.updateWeapon(original.weapon_id, changes),
      `已更新 ${name}。`,
    );
  } else if (
    weaponId === '' ||
    !Number.isSafeInteger(weaponId) ||
    weaponId < 1
  ) {
    operationError.value = '武器编号必须是正整数。';
  } else {
    void saveChange(
      () =>
        api.createWeapon({
          ...changes,
          weapon_id: weaponId,
          weapon_name: name,
        }),
      `已新增 ${name}。`,
    );
  }
}

function deleteWeapon() {
  const weapon = deleteTarget.value;
  if (!weapon) return;
  void saveChange(
    () => api.deleteWeapon(weapon.weapon_id),
    `已删除 ${weapon.weapon_name}。`,
  );
}
</script>

<template>
  <section class="panel" aria-labelledby="catalog-heading">
    <div class="section-header">
      <h1 id="catalog-heading" class="view-title" tabindex="-1">
        课程武器目录
      </h1>
      <div class="actions">
        <ElButton size="small" :loading="catalog.loading" @click="loadCatalog">
          刷新目录
        </ElButton>
        <ElButton
          v-if="showManagement"
          size="small"
          :aria-expanded="managing"
          aria-controls="catalog-management"
          @click="managing = !managing"
        >
          {{ managing ? '退出维护' : '维护目录' }}
        </ElButton>
      </div>
    </div>

    <div class="player-form">
      <label>
        排序字段
        <select v-model="sortBy" class="player-field" @change="loadCatalog">
          <option value="weapon_id">编号</option>
          <option value="weapon_name">名称</option>
          <option value="damage">伤害</option>
          <option v-if="hasFireRate" value="fire_rate">射速</option>
        </select>
      </label>
      <label>
        排序方向
        <select v-model="descending" class="player-field" @change="loadCatalog">
          <option :value="false">升序</option>
          <option :value="true">降序</option>
        </select>
      </label>
      <p
        v-if="sortBy === 'damage' || sortBy === 'fire_rate'"
        class="inventory-empty"
      >
        未录入{{ sortBy === 'damage' ? '伤害' : '射速' }}的武器排在末尾。
      </p>
    </div>

    <div v-show="managing" id="catalog-management" class="section-header">
      <p>新增、编辑和删除需要目录管理员授权。</p>
      <ElButton type="primary" size="small" @click="editWeapon(null)">
        新增武器
      </ElButton>
    </div>
    <ElAlert
      v-if="denied"
      :title="denied"
      type="warning"
      :closable="false"
      show-icon
    />
    <ElAlert
      v-if="catalog.error"
      :title="catalog.error"
      type="error"
      :closable="false"
      show-icon
    />
    <p v-if="feedback" class="inventory-feedback" role="status">
      {{ feedback }}
    </p>
    <p v-if="catalog.loading" class="inventory-empty" role="status">
      正在读取武器目录…
    </p>
    <p v-else-if="catalog.data?.length === 0" class="inventory-empty">
      武器库暂无资料。
    </p>
    <div
      v-if="catalog.data?.length"
      class="table-scroll"
      :aria-busy="catalog.loading"
    >
      <table aria-labelledby="catalog-heading">
        <thead>
          <tr>
            <th scope="col">武器 ID</th>
            <th scope="col">名称</th>
            <th scope="col">伤害</th>
            <th scope="col">类别</th>
            <th v-if="hasFireRate" scope="col">射速</th>
            <th v-if="managing" scope="col">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="weapon in catalog.data" :key="weapon.weapon_id">
            <td>{{ weapon.weapon_id }}</td>
            <th scope="row">{{ weapon.weapon_name }}</th>
            <td>{{ weapon.damage ?? '未录入' }}</td>
            <td>{{ weapon.category ?? '未录入' }}</td>
            <td v-if="hasFireRate">{{ weapon.fire_rate ?? '未录入' }}</td>
            <td v-if="managing" class="catalog-actions">
              <template v-if="Number.isSafeInteger(weapon.weapon_id)">
                <ElButton
                  text
                  type="primary"
                  :aria-label="`编辑 ${weapon.weapon_name}`"
                  @click="editWeapon(weapon)"
                >
                  编辑
                </ElButton>
                <ElButton
                  text
                  type="danger"
                  :aria-label="`删除 ${weapon.weapon_name}`"
                  @click="confirmDeletion(weapon)"
                >
                  删除
                </ElButton>
              </template>
              <span v-else class="inventory-empty">编号超出浏览器精确范围</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <ElDialog
      :model-value="active && (draft !== null || deleteTarget !== null)"
      :title="
        deleteTarget ? '删除武器' : draft?.original ? '编辑武器' : '新增武器'
      "
      width="min(520px, calc(100vw - 32px))"
      append-to-body
      :show-close="!saving"
      :close-on-click-modal="!saving"
      :close-on-press-escape="!saving"
      :before-close="closeOperation"
    >
      <form v-if="draft" class="catalog-editor" @submit.prevent="saveWeapon">
        <p class="inventory-empty">
          {{
            draft.original
              ? '武器编号固定，清空选填项可移除该属性。'
              : `编号 1–${lastCourseWeaponId} 为课程保留，建议编号可修改。`
          }}
        </p>
        <div
          v-if="!draft.original && catalog.data?.length"
          class="catalog-template"
        >
          <label for="catalog-weapon-template">套用现有武器参数（选填）</label>
          <ElSelect
            id="catalog-weapon-template"
            v-model="draft.templateId"
            class="catalog-select"
            filterable
            placeholder="按武器名称或类别查找"
            :disabled="saving"
            @change="applyWeaponTemplate"
          >
            <ElOption
              v-for="weapon in catalog.data"
              :key="weapon.weapon_id"
              :label="`${weapon.weapon_name}${weapon.category ? ` · ${weapon.category}` : ''} · #${weapon.weapon_id}`"
              :value="weapon.weapon_id"
            />
          </ElSelect>
          <p class="inventory-empty">带入类别、伤害和射速，仍可手动调整。</p>
        </div>
        <div class="player-form">
          <label>
            武器编号
            <input
              v-model.number="draft.weaponId"
              class="player-field"
              name="weapon_id"
              type="number"
              :min="draft.original ? 1 : lastCourseWeaponId + 1"
              :max="maxSafeInteger"
              step="1"
              :disabled="saving"
              :readonly="!!draft.original"
              required
            />
          </label>
          <label>
            武器名称
            <input
              v-model="draft.name"
              class="player-field"
              name="weapon_name"
              :disabled="saving"
              required
            />
          </label>
          <div class="catalog-category">
            <label for="catalog-weapon-category">类别（选填）</label>
            <ElSelect
              id="catalog-weapon-category"
              v-model="draft.category"
              class="catalog-select"
              filterable
              allow-create
              default-first-option
              clearable
              value-on-clear=""
              placeholder="选择类别，或输入自定义类别后按回车"
              :disabled="saving"
            >
              <ElOption
                v-for="category in categoryOptions"
                :key="category"
                :label="category"
                :value="category"
              />
            </ElSelect>
          </div>
          <label>
            伤害（选填）
            <input
              v-model.number="draft.damage"
              class="player-field"
              name="damage"
              type="number"
              min="0"
              :max="maxSafeInteger"
              step="1"
              :disabled="saving"
            />
          </label>
          <label>
            射速（选填）
            <input
              v-model.number="draft.fireRate"
              class="player-field"
              name="fire_rate"
              type="number"
              min="0"
              step="any"
              :disabled="saving"
            />
          </label>
        </div>
        <ElAlert
          v-if="operationError"
          :title="operationError"
          type="error"
          :closable="false"
          show-icon
        />
        <div class="actions catalog-dialog-actions">
          <ElButton :disabled="saving" @click="closeOperation">取消</ElButton>
          <ElButton native-type="submit" type="primary" :loading="saving"
            >保存武器</ElButton
          >
        </div>
      </form>
      <div v-else-if="deleteTarget" class="catalog-editor">
        <p>
          确定删除 {{ deleteTarget.weapon_name }}（编号
          {{ deleteTarget.weapon_id }}）？
        </p>
        <p class="inventory-empty">
          任何玩家的库存仍持有该武器时，服务器会拒绝删除，包括弹药为零的库存项。
        </p>
        <ElAlert
          v-if="operationError"
          :title="operationError"
          type="error"
          :closable="false"
          show-icon
        />
        <div class="actions catalog-dialog-actions">
          <ElButton :disabled="saving" @click="closeOperation">取消</ElButton>
          <ElButton type="danger" :loading="saving" @click="deleteWeapon"
            >确认删除</ElButton
          >
        </div>
      </div>
    </ElDialog>
  </section>
</template>

<style scoped>
.catalog-actions {
  white-space: nowrap;
}

.catalog-editor {
  display: grid;
  gap: 16px;
}

.catalog-editor .player-form label {
  flex: 1 1 180px;
}

.catalog-editor .player-field {
  width: 100%;
}

.catalog-template,
.catalog-category {
  display: grid;
  gap: 6px;
  min-width: 0;
}

.catalog-template {
  padding: 12px 14px;
  border: 1px solid var(--edge);
  border-left: 2px solid var(--accent);
  background: linear-gradient(105deg, #2b271d, var(--recess));
}

.catalog-template label {
  color: var(--ink);
  font-weight: 600;
}

.catalog-category {
  flex: 1 1 100%;
}

.catalog-select :deep(.el-select__wrapper) {
  min-height: 38px;
}

.catalog-dialog-actions {
  justify-content: flex-end;
}
</style>
