<script setup lang="ts">
import type { PredictionResponse } from './types';

defineProps<{ result: PredictionResponse }>();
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
        <div v-if="result.weapon">
          <dt>武器 ID</dt>
          <dd>{{ result.weapon.weapon_id }}</dd>
        </div>
        <div v-if="result.prediction.confidence !== null">
          <dt>置信度</dt>
          <dd>{{ result.prediction.confidence }}</dd>
        </div>
      </dl>
    </template>
  </div>
</template>
