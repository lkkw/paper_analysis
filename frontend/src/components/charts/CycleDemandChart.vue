<script setup lang="ts">
import { computed } from 'vue'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { LineChart } from 'echarts/charts'
import {
  AriaComponent,
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  TooltipComponent,
} from 'echarts/components'
import type { EChartsOption } from 'echarts'

import type { DemandPoint } from '@/types/analysis'

use([
  CanvasRenderer,
  LineChart,
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  AriaComponent,
])

const props = defineProps<{
  points: DemandPoint[]
}>()

const option = computed<EChartsOption>(() => ({
  animationDuration: 350,
  aria: {
    enabled: true,
    description: '工况时间序列图，展示整车车速与电机机械功率随时间的变化。',
  },
  tooltip: {
    trigger: 'axis',
    valueFormatter: (value) => Number(value).toFixed(2),
  },
  legend: {
    top: 0,
    data: ['车速 (km/h)', '电机功率 (kW)'],
  },
  grid: {
    left: 56,
    right: 56,
    top: 42,
    bottom: 58,
  },
  dataZoom: [
    { type: 'inside' },
    { type: 'slider', height: 18, bottom: 10 },
  ],
  xAxis: {
    type: 'category',
    name: '时间 (s)',
    boundaryGap: false,
    data: props.points.map((point) => point.time_s),
  },
  yAxis: [
    {
      type: 'value',
      name: '车速',
      min: 0,
    },
    {
      type: 'value',
      name: '功率',
    },
  ],
  series: [
    {
      name: '车速 (km/h)',
      type: 'line',
      showSymbol: false,
      smooth: 0.15,
      data: props.points.map((point) => point.speed_kmh),
    },
    {
      name: '电机功率 (kW)',
      type: 'line',
      showSymbol: false,
      yAxisIndex: 1,
      data: props.points.map((point) => point.motor_power_kw),
    },
  ],
}))
</script>

<template>
  <VChart :option="option" autoresize class="analysis-chart" />
</template>

<style scoped>
.analysis-chart {
  width: 100%;
  height: 24rem;
}
</style>
