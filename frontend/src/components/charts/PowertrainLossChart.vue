<script setup lang="ts">
import { computed } from 'vue'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { BarChart } from 'echarts/charts'
import {
  AriaComponent,
  GridComponent,
  TooltipComponent,
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { EChartsOption } from 'echarts'

import type { PowertrainEvaluationSummary } from '@/types/analysis'

use([
  CanvasRenderer,
  BarChart,
  GridComponent,
  TooltipComponent,
  AriaComponent,
])

const props = defineProps<{
  summary: PowertrainEvaluationSummary
}>()

const option = computed<EChartsOption>(() => ({
  animationDuration: 350,
  aria: {
    enabled: true,
    description: '动力总成能量损失柱状图，比较减速器、电机和控制器的损失。',
  },
  tooltip: {
    trigger: 'axis',
    axisPointer: { type: 'shadow' },
    valueFormatter: (value) => `${Number(value).toFixed(5)} kWh`,
  },
  grid: {
    left: 64,
    right: 20,
    top: 20,
    bottom: 42,
  },
  xAxis: {
    type: 'category',
    data: ['减速器', '电机', '控制器'],
    axisTick: { alignWithLabel: true },
  },
  yAxis: {
    type: 'value',
    name: '损失 (kWh)',
    min: 0,
  },
  series: [
    {
      name: '能量损失',
      type: 'bar',
      barMaxWidth: 56,
      itemStyle: {
        color: '#2563eb',
        borderRadius: [6, 6, 0, 0],
      },
      data: [
        props.summary.reducer_loss_kwh,
        props.summary.motor_loss_kwh,
        props.summary.controller_loss_kwh,
      ],
    },
  ],
}))
</script>

<template>
  <VChart :option="option" autoresize class="loss-chart" />
</template>

<style scoped>
.loss-chart {
  width: 100%;
  height: 20rem;
}
</style>
