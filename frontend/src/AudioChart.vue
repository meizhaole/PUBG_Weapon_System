<script setup lang="ts">
import { LineChart } from 'echarts/charts';
import {
  DataZoomComponent,
  GridComponent,
  TooltipComponent,
} from 'echarts/components';
import { init, use } from 'echarts/core';
import type { EChartsType } from 'echarts/core';
import { CanvasRenderer } from 'echarts/renderers';
import { onBeforeUnmount, onMounted, ref, watch } from 'vue';
import type { AudioPoint } from './types';

use([
  DataZoomComponent,
  LineChart,
  GridComponent,
  TooltipComponent,
  CanvasRenderer,
]);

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
  if (!chart || !container.value) return;
  const theme = getComputedStyle(container.value);
  const muted = theme.getPropertyValue('--muted').trim();
  const edge = theme.getPropertyValue('--edge').trim();
  const accent = theme.getPropertyValue('--accent').trim();
  const axisStyle = {
    axisLabel: { color: muted },
    nameTextStyle: { color: muted },
    splitLine: { lineStyle: { color: edge } },
  };

  chart.setOption({
    animation: false,
    color: [accent],
    grid: { left: 56, top: 24, right: 16, bottom: 80 },
    dataZoom: [
      { type: 'inside' },
      { type: 'slider', bottom: 6, height: 20, textStyle: { color: muted } },
    ],
    tooltip: {
      trigger: 'axis',
      backgroundColor: theme.getPropertyValue('--panel').trim(),
      borderColor: edge,
      textStyle: { color: theme.getPropertyValue('--ink').trim() },
    },
    xAxis: {
      ...axisStyle,
      type: 'value',
      name: props.xLabel,
      nameLocation: 'middle',
      nameGap: 26,
    },
    yAxis: { ...axisStyle, type: 'value', name: props.yLabel },
    series: [
      {
        type: 'line',
        data: props.points,
        showSymbol: false,
      },
    ],
  });
}

onMounted(() => {
  const element = container.value;
  if (!element) return;
  resizeObserver = new ResizeObserver(() => {
    if (!element.clientWidth) return;
    if (chart) {
      chart.resize();
    } else {
      chart = init(element);
      render();
    }
  });
  resizeObserver.observe(element);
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
