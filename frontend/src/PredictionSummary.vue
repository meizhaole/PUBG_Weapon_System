<script setup lang="ts">
import { computed } from 'vue';
import type { Inventory, PredictionResponse } from './types';

const props = defineProps<{
  result: PredictionResponse;
  inventory?: Inventory;
}>();
const ownedAmmo = computed(() => {
  const weaponId = props.result.weapon?.weapon_id;
  return weaponId === undefined ? undefined : props.inventory?.[weaponId];
});
</script>

<template>
  <div class="prediction-summary" role="status">
    <p v-if="!result.prediction.ok">
      {{ result.prediction.error ?? '预测失败。' }}
    </p>
    <template v-else>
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
        <template v-if="result.weapon">
          <div>
            <dt>武器 ID</dt>
            <dd>{{ result.weapon.weapon_id }}</dd>
          </div>
          <div>
            <dt>类别</dt>
            <dd>{{ result.weapon.category ?? '未录入' }}</dd>
          </div>
          <div>
            <dt>伤害</dt>
            <dd>{{ result.weapon.damage ?? '未录入' }}</dd>
          </div>
          <div v-if="typeof result.weapon.fire_rate === 'number'">
            <dt>射速</dt>
            <dd>{{ result.weapon.fire_rate }}</dd>
          </div>
          <div v-if="inventory">
            <dt>当前玩家库存</dt>
            <dd>
              {{ ownedAmmo === undefined ? '未持有' : `剩余 ${ownedAmmo} 发` }}
            </dd>
          </div>
        </template>
        <div v-if="result.prediction.confidence !== null">
          <dt>置信度</dt>
          <dd>{{ result.prediction.confidence }}</dd>
        </div>
      </dl>
    </template>
  </div>
</template>
