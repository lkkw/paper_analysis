<script setup lang="ts">
import { computed } from 'vue'
import { useMediaQuery } from '@vueuse/core'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { LineChart, ScatterChart } from 'echarts/charts'
import {
  AriaComponent,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { EChartsOption } from 'echarts'

import type { RatioOptimizationCandidate } from '@/types/analysis'

use([
  CanvasRenderer,
  GridComponent,
  LegendComponent,
  LineChart,
  MarkLineComponent,
  ScatterChart,
  TooltipComponent,
  AriaComponent,
])

const props = defineProps<{
  candidates: RatioOptimizationCandidate[]
  baselineRatio: number
  recommendedRatio: number | null
}>()

const isNarrowScreen = useMediaQuery('(max-width: 640px)')

const candidatesByRatio = computed(() =>
  [...props.candidates].sort((left, right) => left.gear_ratio - right.gear_ratio),
)

const recommendedCandidate = computed(() =>
  candidatesByRatio.value.find(
    (candidate) => candidate.gear_ratio === props.recommendedRatio,
  ) ?? null,
)

const baselineIsInScan = computed(() => {
  const first = candidatesByRatio.value.at(0)?.gear_ratio
  const last = candidatesByRatio.value.at(-1)?.gear_ratio
  return first !== undefined
    && last !== undefined
    && props.baselineRatio >= first
    && props.baselineRatio <= last
})

const ratioAxisRange = computed(() => {
  const first = candidatesByRatio.value.at(0)?.gear_ratio
  const last = candidatesByRatio.value.at(-1)?.gear_ratio
  if (first === undefined || last === undefined) {
    return { min: 0, max: 1 }
  }
  if (first === last) {
    return { min: first - 0.5, max: last + 0.5 }
  }
  return { min: first, max: last }
})

function efficiencyPercent(candidate: RatioOptimizationCandidate): number | null {
  return candidate.average_efficiency === null
    ? null
    : candidate.average_efficiency * 100
}

function formatCandidateTooltip(ratio: number): string {
  const candidate = candidatesByRatio.value.find(
    (item) => Math.abs(item.gear_ratio - ratio) < 1e-6,
  )
  if (!candidate) return ''

  const status = candidate.feasible ? '满足全部约束，参与推荐' : '未参与推荐'
  const efficiency = efficiencyPercent(candidate)
  const lines = [
    `<strong>减速比 ${candidate.gear_ratio.toFixed(3)}</strong>`,
    `能量加权平均效率：${efficiency === null ? '—' : `${efficiency.toFixed(2)}%`}`,
    `MAP 能量覆盖率：${candidate.energy_coverage_pct.toFixed(2)}%`,
    `峰值转速：${candidate.peak_motor_speed_rpm.toFixed(0)} rpm`,
    `峰值转矩：${candidate.peak_motor_torque_nm.toFixed(1)} N·m`,
    `状态：${status}`,
  ]
  if (candidate.violations.length) {
    lines.push(`未通过原因：${candidate.violations.join('；')}`)
  }
  return lines.join('<br>')
}

const option = computed<EChartsOption>(() => ({
  animationDuration: 350,
  aria: {
    enabled: true,
    description: `减速比与能量加权平均效率曲线。当前基准减速比为 ${props.baselineRatio.toFixed(3)}，${
      props.recommendedRatio === null
        ? '没有满足全部约束的推荐值。'
        : `推荐减速比为 ${props.recommendedRatio.toFixed(3)}。`
    }`,
  },
  color: ['#64748b', '#2563eb', '#dc2626', '#d97706'],
  legend: {
    top: 0,
    left: 'center',
    data: ['合格候选', '未通过约束'],
  },
  tooltip: {
    trigger: 'axis',
    confine: true,
    axisPointer: {
      type: 'line',
    },
    formatter: (params) => {
      const items = params as unknown as Array<{ axisValue: number | string }>
      return formatCandidateTooltip(Number(items[0]?.axisValue))
    },
  },
  grid: {
    left: isNarrowScreen.value ? 50 : 72,
    right: isNarrowScreen.value ? 12 : 36,
    top: isNarrowScreen.value ? 68 : 58,
    bottom: isNarrowScreen.value ? 54 : 64,
  },
  xAxis: {
    type: 'value',
    name: '减速比 i',
    nameLocation: 'middle',
    nameGap: 36,
    min: ratioAxisRange.value.min,
    max: ratioAxisRange.value.max,
    axisLabel: {
      fontSize: isNarrowScreen.value ? 10 : 12,
      formatter: (value: number) => value.toFixed(1),
    },
  },
  yAxis: {
    type: 'value',
    name: isNarrowScreen.value ? '' : '能量加权平均效率 (%)',
    nameLocation: 'middle',
    nameGap: 54,
    scale: true,
    axisLabel: {
      fontSize: isNarrowScreen.value ? 10 : 12,
      formatter: (value: number) => `${value.toFixed(1)}%`,
    },
    splitLine: {
      lineStyle: {
        color: 'rgba(100, 116, 139, 0.2)',
      },
    },
  },
  series: [
    {
      name: '能量加权平均效率',
      type: 'line',
      data: candidatesByRatio.value.map((candidate) => [
        candidate.gear_ratio,
        efficiencyPercent(candidate),
      ]),
      showSymbol: false,
      connectNulls: false,
      lineStyle: {
        width: 2.5,
      },
      markLine: baselineIsInScan.value
        ? {
            silent: true,
            symbol: 'none',
            lineStyle: {
              color: '#d97706',
              type: 'dotted',
              width: 2,
            },
            label: {
              show: true,
              formatter: `${isNarrowScreen.value ? '当前' : '当前速比'} ${props.baselineRatio.toFixed(3)}`,
              color: '#92400e',
              position: 'insideEndTop',
            },
            data: [{ xAxis: props.baselineRatio }],
          }
        : undefined,
    },
    {
      name: '合格候选',
      type: 'scatter',
      data: candidatesByRatio.value
        .filter((candidate) => candidate.feasible && efficiencyPercent(candidate) !== null)
        .map((candidate) => [candidate.gear_ratio, efficiencyPercent(candidate)]),
      symbolSize: 8,
      itemStyle: {
        color: '#2563eb',
      },
      z: 3,
    },
    {
      name: '未通过约束',
      type: 'scatter',
      data: candidatesByRatio.value
        .filter((candidate) => !candidate.feasible && efficiencyPercent(candidate) !== null)
        .map((candidate) => [candidate.gear_ratio, efficiencyPercent(candidate)]),
      symbol: 'rect',
      symbolSize: 8,
      itemStyle: {
        color: '#dc2626',
      },
      z: 3,
    },
    {
      name: '推荐减速比',
      type: 'scatter',
      data: recommendedCandidate.value && efficiencyPercent(recommendedCandidate.value) !== null
        ? [[
            recommendedCandidate.value.gear_ratio,
            efficiencyPercent(recommendedCandidate.value),
          ]]
        : [],
      symbol: 'diamond',
      symbolSize: 14,
      label: {
        show: !isNarrowScreen.value,
        position: 'right',
        distance: 8,
        formatter: `推荐 ${props.recommendedRatio?.toFixed(3) ?? ''}`,
        color: '#92400e',
        fontWeight: 600,
      },
      itemStyle: {
        color: '#d97706',
      },
      z: 4,
    },
  ],
}))
</script>

<template>
  <VChart :option="option" autoresize class="ratio-efficiency-chart" />
</template>

<style scoped>
.ratio-efficiency-chart {
  width: 100%;
  height: 32rem;
}

@media (max-width: 640px) {
  .ratio-efficiency-chart {
    height: 26rem;
  }
}
</style>
