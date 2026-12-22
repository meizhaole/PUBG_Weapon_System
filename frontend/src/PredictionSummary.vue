<script setup lang="ts">
import { computed } from 'vue';
import type { Inventory, PredictionResponse } from './types';
import WeaponPhoto from './WeaponPhoto.vue';

const props = defineProps<{
  result: PredictionResponse;
  inventory?: Inventory;
}>();
const weaponDetails = computed(() => {
  const { weapon } = props.result;
  if (!weapon) return [];

  const details = [
    { label: '武器 ID', value: weapon.weapon_id },
    { label: '类别', value: weapon.category ?? '未录入' },
    { label: '伤害', value: weapon.damage ?? '未录入' },
  ];
  if (typeof weapon.fire_rate === 'number')
    details.push({ label: '射速', value: weapon.fire_rate });
  if (props.inventory) {
    const ammo = props.inventory[weapon.weapon_id];
    details.push({
      label: '当前玩家库存',
      value: ammo === undefined ? '未持有' : `剩余 ${ammo} 发`,
    });
  }
  return details;
});
</script>

<template>
  <div class="prediction-summary" role="status">
    <p v-if="!result.prediction.ok">
      {{ result.prediction.error ?? '预测失败。' }}
    </p>
    <div v-else class="prediction-summary-body">
      <div class="prediction-info">
        <p v-if="result.prediction.model_name === 'mock'" class="result-kind">
          模拟结果
        </p>
        <p class="result-weapon">
          {{
            result.prediction.label === 'nogun'
              ? '未识别到枪声。'
              : (result.weapon?.weapon_name ?? '武器库暂无资料。')
          }}
        </p>
        <p
          v-if="
            result.prediction.model_name !== 'mock' &&
            result.prediction.label !== 'nogun'
          "
          class="result-distance"
        >
          预估距离
          <strong>{{ result.prediction.distance_text ?? '暂无法估计' }}</strong>
        </p>
        <dl class="result-details">
          <div>
            <dt>原始标签</dt>
            <dd>
              <code>{{ result.prediction.label }}</code>
            </dd>
          </div>
          <div v-for="{ label, value } in weaponDetails" :key="label">
            <dt>{{ label }}</dt>
            <dd>{{ value }}</dd>
          </div>
          <div v-if="result.prediction.confidence !== null">
            <dt>武器置信度</dt>
            <dd>{{ result.prediction.confidence }}</dd>
          </div>
        </dl>
      </div>
      <WeaponPhoto
        v-if="result.weapon && result.prediction.label !== 'nogun'"
        :name="result.weapon.weapon_name"
      />
    </div>
  </div>
</template>

<style scoped>
.prediction-summary-body {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 16px 24px;
}

.prediction-info {
  flex: 2 1 240px;
  min-width: 0;
}

.result-distance {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 4px 10px;
  margin: 0 0 12px;
  color: var(--muted);
  font-size: 0.875rem;
}

.result-distance strong {
  color: var(--accent-hover);
  font-size: 1.15rem;
  font-variant-numeric: tabular-nums;
}
</style>
