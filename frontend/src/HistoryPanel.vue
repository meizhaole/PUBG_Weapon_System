<script setup lang="ts">
import { ElButton } from 'element-plus';
import { computed, ref } from 'vue';
import StatusAlert from './StatusAlert.vue';
import type { HistoryRecord, Weapon } from './types';

const props = defineProps<{
  records: HistoryRecord[] | null;
  weapons: Weapon[] | null;
  loading: boolean;
  error: string;
}>();
defineEmits<{ refresh: [] }>();

const selected = ref('');
const counts = computed(() => {
  const groups = new Map<string, number>();
  for (const { dataset_label: datasetLabel } of props.records ?? []) {
    const label = datasetLabel || '未记录';
    groups.set(label, (groups.get(label) ?? 0) + 1);
  }
  return [...groups].sort((a, b) => b[1] - a[1]);
});
const filtered = computed(() =>
  props.records?.filter(
    (r) => !selected.value || (r.dataset_label || '未记录') === selected.value,
  ),
);
const weaponNames = computed(
  () =>
    new Map(
      props.weapons?.map((weapon) => [weapon.weapon_id, weapon.weapon_name]),
    ),
);

function weaponSummary({
  weapon_id: weaponId,
  dataset_label: label,
}: HistoryRecord) {
  if (weaponId === null)
    return label === 'nogun' ? '未识别到枪声' : '无目录匹配';
  const weaponName = weaponNames.value.get(weaponId);
  if (weaponName) return `${weaponName} · #${weaponId}`;
  return props.weapons ? `#${weaponId} · 当前目录无此武器` : `#${weaponId}`;
}
</script>

<template>
  <section
    class="panel history-panel"
    aria-labelledby="history-heading"
    :aria-busy="loading"
  >
    <div class="section-header">
      <div>
        <p class="panel-tag" aria-hidden="true">Mission Log // Records</p>
        <h2 id="history-heading" tabindex="-1">本人识别历史</h2>
      </div>
      <ElButton size="small" :loading="loading" @click="$emit('refresh')">
        刷新历史
      </ElButton>
    </div>

    <StatusAlert :title="error" />
    <p v-if="loading" class="history-hint" role="status">正在读取识别历史…</p>
    <p v-else-if="records?.length === 0" class="history-hint" role="status">
      暂无识别历史。成功完成一次正式预测后，记录会显示在这里。
    </p>
    <div v-if="records?.length" class="table-scroll">
      <label
        >按标签统计
        <select v-model="selected" class="player-field">
          <option value="">全部（{{ records.length }}）</option>
          <option v-for="[label, count] in counts" :key="label" :value="label">
            {{ label }}（{{ count }}）
          </option>
        </select></label
      >
      <table aria-labelledby="history-heading">
        <thead>
          <tr>
            <th scope="col">历史编号</th>
            <th scope="col">音频原始文件名</th>
            <th scope="col">预测标签</th>
            <th scope="col">武器信息</th>
            <th scope="col">距离档位</th>
            <th scope="col">识别时间</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="record in filtered" :key="record.history_id">
            <th scope="row">{{ record.history_id }}</th>
            <td class="history-filename">
              {{ record.audio_file || '未记录' }}
            </td>
            <td>
              <code v-if="record.dataset_label">{{
                record.dataset_label
              }}</code><span v-else>未记录</span>
            </td>
            <td>{{ weaponSummary(record) }}</td>
            <td>{{ record.distance_label ?? '—' }}</td>
            <td>
              <time
                v-if="record.recognized_at"
                :datetime="record.recognized_at.replace(' ', 'T')"
              >
                {{ record.recognized_at }}
              </time>
              <span v-else>未记录</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
.history-hint {
  color: var(--muted);
  font-size: 0.9rem;
}

table {
  min-width: 680px;
}

tbody th[scope='row'] {
  font-family: var(--mono);
  color: var(--muted);
}

td time {
  font-family: var(--mono);
  font-size: 0.82rem;
  color: var(--ink-dim);
}

.history-filename {
  max-width: 360px;
  overflow-wrap: anywhere;
  font-family: var(--mono);
  font-size: 0.82rem;
}
</style>
