<script setup lang="ts">
import { computed } from 'vue'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { ScatterChart } from 'echarts/charts'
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
  ScatterChart,
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  AriaComponent,
])

const props = defineProps<{
  points: DemandPoint[]
}>()

const operatingModes = ['驱动', '制动'] as const
type OperatingMode = (typeof operatingModes)[number]
type PointValue = [
  motorSpeedRpm: number,
  motorTorqueNm: number,
  mechanicalPowerKw: number,
  timeS: number,
  vehicleSpeedKmh: number,
]

function getOperatingMode(point: DemandPoint): OperatingMode {
  return point.motor_torque_nm < 0 ? '制动' : '驱动'
}

function groupPoints(points: DemandPoint[]) {
  const grouped = new Map<OperatingMode, PointValue[]>(
    operatingModes.map((mode) => [mode, []]),
  )
  for (const point of points) {
    const mode = getOperatingMode(point)
    grouped.get(mode)?.push([
      point.motor_speed_rpm,
      point.motor_torque_nm,
      point.motor_power_kw,
      point.time_s,
      point.speed_kmh,
    ])
  }
  return grouped
}

const pointsByMode = computed(() => groupPoints(props.points))

const option = computed<EChartsOption>(() => ({
  animationDuration: 350,
  aria: {
    enabled: true,
    description: '电机需求运行点散点图，横轴为电机转速，纵轴为电机转矩，并区分驱动和制动状态。',
  },
  color: ['#2563eb', '#f59e0b'],
  legend: {
    top: 0,
    left: 'center',
    data: [...operatingModes],
    icon: 'circle',
  },
  tooltip: {
    trigger: 'item',
    triggerOn: 'mousemove',
    formatter: (params) => {
      const item = params as unknown as {
        seriesName: OperatingMode
        value: PointValue
      }
      const value = item.value
      return [
        `<strong>${item.seriesName}</strong>`,
        `电机转速：${value[0].toFixed(1)} rpm`,
        `电机转矩：${value[1].toFixed(2)} N·m`,
        `整车车速：${value[4].toFixed(1)} km/h`,
        `机械功率：${value[2].toFixed(2)} kW`,
        `采样时间：${value[3].toFixed(0)} s`,
      ].join('<br>')
    },
  },
  grid: {
    left: 68,
    right: 28,
    top: 56,
    bottom: 54,
  },
  dataZoom: [
    { type: 'inside', xAxisIndex: 0 },
    { type: 'slider', xAxisIndex: 0, height: 18, bottom: 8 },
  ],
  xAxis: {
    type: 'value',
    name: '电机转速 (rpm)',
    nameLocation: 'end',
    nameGap: -6,
    nameTextStyle: {
      align: 'right',
      verticalAlign: 'bottom',
      padding: [0, 0, 8, 0],
    },
    min: 0,
  },
  yAxis: {
    type: 'value',
    name: '电机转矩 (N·m)',
  },
  series: operatingModes.map((mode) => ({
      name: mode,
      type: 'scatter',
      data: pointsByMode.value.get(mode),
      symbolSize: 8,
      itemStyle: {
        opacity: 0.38,
      },
      emphasis: {
        scale: 1.6,
      },
    })),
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
