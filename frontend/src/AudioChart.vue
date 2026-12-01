<script setup lang="ts">
import { LineChart } from 'echarts/charts';
import { GridComponent, TooltipComponent } from 'echarts/components';
import { init, use } from 'echarts/core';
import type { EChartsType } from 'echarts/core';
import { CanvasRenderer } from 'echarts/renderers';
import { onBeforeUnmount, onMounted, ref, watch } from 'vue';
import type { AudioPoint } from './types';

use([LineChart, GridComponent, TooltipComponent, CanvasRenderer]);

const props = defineProps<{
  title: string;
  xLabel: string;
  yLabel: string;
  points: AudioPoint[];
}>();

const container = ref<HTMLDivElement>();
let chart: EChartsType | undefined;
let resizeObserver: ResizeObserver | undefined;

function render() {
  chart?.setOption({
    animation: false,
    grid: { left: 56, top: 24, right: 16, bottom: 48 },
    tooltip: { trigger: 'axis' },
    xAxis: {
      type: 'value',
      name: props.xLabel,
      nameLocation: 'middle',
      nameGap: 26,
    },
    yAxis: { type: 'value', name: props.yLabel },
    series: [
      {
        type: 'line',
        data: props.points,
        showSymbol: false,
        lineStyle: { color: '#246055' },
      },
    ],
  });
}

onMounted(() => {
  if (!container.value) return;
  const instance = init(container.value);
  chart = instance;
  resizeObserver = new ResizeObserver(() => instance.resize());
  resizeObserver.observe(container.value);
  render();
});

watch(() => props.points, render);

onBeforeUnmount(() => {
  resizeObserver?.disconnect();
  chart?.dispose();
});
</script>

<template>
  <figure class="audio-chart">
    <figcaption>{{ title }}</figcaption>
    <div
      ref="container"
      class="chart-canvas"
      role="img"
      :aria-label="title"
    ></div>
  </figure>
</template>
