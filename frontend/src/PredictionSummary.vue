<script setup lang="ts">
import { computed } from 'vue';
import type { Inventory, PredictionResponse } from './types';
import { weaponPhotos } from './weaponPhotos';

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
const photo = computed(() => {
  const { prediction, weapon } = props.result;
  if (!prediction.ok || prediction.label === 'nogun' || !weapon)
    return undefined;
  return weaponPhotos.get(weapon.weapon_name.trim().toUpperCase());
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
            <dt>置信度</dt>
            <dd>{{ result.prediction.confidence }}</dd>
          </div>
        </dl>
      </div>
      <figure v-if="photo" class="weapon-photo">
        <img
          :src="photo.image"
          :alt="`${result.weapon?.weapon_name} 游戏图鉴`"
          decoding="async"
        />
        <figcaption>
          <a :href="photo.source" target="_blank" rel="noopener">PUBG Planet</a>
        </figcaption>
      </figure>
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

.weapon-photo {
  flex: 1 1 200px;
  min-width: 0;
  max-width: 345px;
  margin: 0;
}

.weapon-photo img {
  display: block;
  width: 100%;
  aspect-ratio: 5 / 2;
  padding: 6px;
  object-fit: contain;
  background: #fcfcfa;
  border-radius: 3px;
}

.weapon-photo figcaption {
  margin-top: 6px;
  color: var(--muted);
  font-size: 0.75rem;
  line-height: 1.5;
}

.weapon-photo a {
  color: var(--accent-hover);
  text-underline-offset: 2px;
}
</style>
