<script setup lang="ts">
import { computed } from 'vue'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { CustomChart, LineChart, ScatterChart } from 'echarts/charts'
import {
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  VisualMapComponent,
} from 'echarts/components'
import type {
  CustomSeriesRenderItem,
  EChartsOption,
} from 'echarts'

import type {
  MotorEvaluationPoint,
  MotorMapSummary,
} from '@/types/analysis'

use([
  CanvasRenderer,
  CustomChart,
  LineChart,
  ScatterChart,
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  VisualMapComponent,
])

const props = defineProps<{
  motorMap: MotorMapSummary
  points: MotorEvaluationPoint[]
}>()

type ClusterValue = [
  motorSpeedRpm: number,
  motorTorqueNm: number,
  sampleCount: number,
  averageEfficiencyPct: number | null,
  mechanicalEnergyKwh: number,
]

type MapCellValue = [
  motorSpeedRpm: number,
  motorTorqueNm: number,
  efficiencyPct: number,
]

type ContourSegment = [
  speedStartRpm: number,
  torqueStartNm: number,
  speedEndRpm: number,
  torqueEndNm: number,
  efficiencyPct: number,
]

type ContourLabel = [
  motorSpeedRpm: number,
  motorTorqueNm: number,
  efficiencyPct: number,
]

interface PointCluster {
  count: number
  speedSum: number
  torqueSum: number
  efficiencySum: number
  efficiencyCount: number
  mechanicalEnergyKwh: number
}

interface GridPoint {
  speed: number
  torque: number
  efficiency: number
}

function createDenseAxis(minimum: number, maximum: number, targetStep: number, limit: number) {
  const count = Math.min(limit, Math.max(2, Math.ceil((maximum - minimum) / targetStep) + 1))
  return Array.from(
    { length: count },
    (_, index) => minimum + (maximum - minimum) * index / (count - 1),
  )
}

function axisInterval(axis: number[], value: number): [number, number] {
  if (value <= axis[0]!) return [0, 0]
  if (value >= axis[axis.length - 1]!) return [axis.length - 1, axis.length - 1]
  const upper = axis.findIndex((axisValue) => axisValue >= value)
  return axis[upper] === value ? [upper, upper] : [upper - 1, upper]
}

function interpolateMap(motorMap: MotorMapSummary, speed: number, torque: number) {
  const [speedLeft, speedRight] = axisInterval(motorMap.speed_axis_rpm, speed)
  const [torqueLower, torqueUpper] = axisInterval(motorMap.torque_axis_nm, torque)
  const speed0 = motorMap.speed_axis_rpm[speedLeft]!
  const speed1 = motorMap.speed_axis_rpm[speedRight]!
  const torque0 = motorMap.torque_axis_nm[torqueLower]!
  const torque1 = motorMap.torque_axis_nm[torqueUpper]!
  const q00 = motorMap.efficiency_grid[torqueLower]![speedLeft]!
  const q10 = motorMap.efficiency_grid[torqueLower]![speedRight]!
  const q01 = motorMap.efficiency_grid[torqueUpper]![speedLeft]!
  const q11 = motorMap.efficiency_grid[torqueUpper]![speedRight]!

  const requiredValues = [q00]
  if (speedLeft !== speedRight) requiredValues.push(q10)
  if (torqueLower !== torqueUpper) requiredValues.push(q01)
  if (speedLeft !== speedRight && torqueLower !== torqueUpper) requiredValues.push(q11)
  if (requiredValues.some((value) => value === null)) return null

  const lowerValue = speedLeft === speedRight
    ? q00!
    : q00! + (q10! - q00!) * (speed - speed0) / (speed1 - speed0)
  const upperValue = speedLeft === speedRight
    ? q01!
    : q01! + (q11! - q01!) * (speed - speed0) / (speed1 - speed0)
  return torqueLower === torqueUpper
    ? lowerValue
    : lowerValue + (upperValue - lowerValue) * (torque - torque0) / (torque1 - torque0)
}

const denseSpeedAxis = computed(() =>
  createDenseAxis(
    props.motorMap.speed_axis_rpm[0]!,
    props.motorMap.speed_axis_rpm.at(-1)!,
    80,
    110,
  ),
)

const denseTorqueAxis = computed(() =>
  createDenseAxis(
    props.motorMap.torque_axis_nm[0]!,
    props.motorMap.torque_axis_nm.at(-1)!,
    1,
    90,
  ),
)

const denseEfficiencyGrid = computed(() =>
  denseTorqueAxis.value.map((torque) =>
    denseSpeedAxis.value.map((speed) => {
      const efficiency = interpolateMap(props.motorMap, speed, torque)
      return efficiency === null ? null : efficiency * 100
    }),
  ),
)

const mapCells = computed<MapCellValue[]>(() =>
  denseTorqueAxis.value.flatMap((torque, torqueIndex) =>
    denseSpeedAxis.value.flatMap((speed, speedIndex) => {
      const efficiency = denseEfficiencyGrid.value[torqueIndex]![speedIndex]
      return efficiency === null
        ? []
        : [[speed, torque, efficiency] as MapCellValue]
    }),
  ),
)

function aggregatePoints(
  points: MotorEvaluationPoint[],
  covered: boolean,
): ClusterValue[] {
  const clusters = new Map<string, PointCluster>()

  for (const point of points) {
    if (point.covered !== covered) continue
    const speedBin = Math.round(point.motor_speed_rpm / 100)
    const torqueBin = Math.round(point.motor_torque_nm / 2)
    const key = `${speedBin}:${torqueBin}`
    const cluster = clusters.get(key)

    if (cluster) {
      cluster.count += 1
      cluster.speedSum += point.motor_speed_rpm
      cluster.torqueSum += point.motor_torque_nm
      cluster.mechanicalEnergyKwh += point.mechanical_energy_kwh
      if (point.efficiency !== null) {
        cluster.efficiencySum += point.efficiency
        cluster.efficiencyCount += 1
      }
      continue
    }

    clusters.set(key, {
      count: 1,
      speedSum: point.motor_speed_rpm,
      torqueSum: point.motor_torque_nm,
      efficiencySum: point.efficiency ?? 0,
      efficiencyCount: point.efficiency === null ? 0 : 1,
      mechanicalEnergyKwh: point.mechanical_energy_kwh,
    })
  }

  return [...clusters.values()].map((cluster) => [
    cluster.speedSum / cluster.count,
    cluster.torqueSum / cluster.count,
    cluster.count,
    cluster.efficiencyCount
      ? cluster.efficiencySum / cluster.efficiencyCount * 100
      : null,
    cluster.mechanicalEnergyKwh,
  ])
}

const coveredPoints = computed(() => aggregatePoints(props.points, true))
const uncoveredPoints = computed(() => aggregatePoints(props.points, false))

const contourLevels = computed(() => {
  const minimum = props.motorMap.min_efficiency * 100
  const maximum = props.motorMap.max_efficiency * 100
  const standardLevels = [60, 65, 70, 75, 80, 85, 90, 92, 94, 95]
    .filter((level) => level > minimum && level < maximum)
  if (standardLevels.length >= 4) return standardLevels

  return Array.from(
    new Set([
      ...standardLevels,
      ...Array.from(
        { length: 5 },
        (_, index) => Math.round((minimum + (maximum - minimum) * (index + 1) / 6) * 10) / 10,
      ),
    ]),
  ).sort((a, b) => a - b)
})

function crossingPoint(
  level: number,
  start: GridPoint,
  end: GridPoint,
): [number, number] {
  const difference = end.efficiency - start.efficiency
  const ratio = Math.abs(difference) < 1e-9
    ? 0.5
    : Math.max(0, Math.min(1, (level - start.efficiency) / difference))
  return [
    start.speed + (end.speed - start.speed) * ratio,
    start.torque + (end.torque - start.torque) * ratio,
  ]
}

function cellContourPairs(cellCase: number): [number, number][] {
  switch (cellCase) {
    case 1: return [[3, 0]]
    case 2: return [[0, 1]]
    case 3: return [[3, 1]]
    case 4: return [[1, 2]]
    case 5: return [[3, 0], [1, 2]]
    case 6: return [[0, 2]]
    case 7: return [[3, 2]]
    case 8: return [[2, 3]]
    case 9: return [[0, 2]]
    case 10: return [[0, 1], [2, 3]]
    case 11: return [[1, 2]]
    case 12: return [[3, 1]]
    case 13: return [[0, 1]]
    case 14: return [[3, 0]]
    default: return []
  }
}

const contourSegments = computed<ContourSegment[]>(() => {
  const segments: ContourSegment[] = []
  const speedAxis = denseSpeedAxis.value
  const torqueAxis = denseTorqueAxis.value
  const grid = denseEfficiencyGrid.value

  for (const level of contourLevels.value) {
    for (let torqueIndex = 0; torqueIndex < torqueAxis.length - 1; torqueIndex += 1) {
      for (let speedIndex = 0; speedIndex < speedAxis.length - 1; speedIndex += 1) {
        const bottomLeftValue = grid[torqueIndex]![speedIndex]
        const bottomRightValue = grid[torqueIndex]![speedIndex + 1]
        const topRightValue = grid[torqueIndex + 1]![speedIndex + 1]
        const topLeftValue = grid[torqueIndex + 1]![speedIndex]
        if (
          bottomLeftValue === null
          || bottomRightValue === null
          || topRightValue === null
          || topLeftValue === null
        ) continue

        const bottomLeft: GridPoint = {
          speed: speedAxis[speedIndex]!,
          torque: torqueAxis[torqueIndex]!,
          efficiency: bottomLeftValue,
        }
        const bottomRight: GridPoint = {
          speed: speedAxis[speedIndex + 1]!,
          torque: torqueAxis[torqueIndex]!,
          efficiency: bottomRightValue,
        }
        const topRight: GridPoint = {
          speed: speedAxis[speedIndex + 1]!,
          torque: torqueAxis[torqueIndex + 1]!,
          efficiency: topRightValue,
        }
        const topLeft: GridPoint = {
          speed: speedAxis[speedIndex]!,
          torque: torqueAxis[torqueIndex + 1]!,
          efficiency: topLeftValue,
        }

        const cellCase =
          (bottomLeftValue >= level ? 1 : 0)
          | (bottomRightValue >= level ? 2 : 0)
          | (topRightValue >= level ? 4 : 0)
          | (topLeftValue >= level ? 8 : 0)
        const edgePoints: [number, number][] = [
          crossingPoint(level, bottomLeft, bottomRight),
          crossingPoint(level, bottomRight, topRight),
          crossingPoint(level, topLeft, topRight),
          crossingPoint(level, bottomLeft, topLeft),
        ]

        for (const [startEdge, endEdge] of cellContourPairs(cellCase)) {
          const start = edgePoints[startEdge]!
          const end = edgePoints[endEdge]!
          segments.push([start[0], start[1], end[0], end[1], level])
        }
      }
    }
  }
  return segments
})

const contourLabels = computed<ContourLabel[]>(() => {
  const minimumSpeed = denseSpeedAxis.value[0]!
  const maximumSpeed = denseSpeedAxis.value.at(-1)!
  const minimumTorque = denseTorqueAxis.value[0]!
  const maximumTorque = denseTorqueAxis.value.at(-1)!

  return contourLevels.value.flatMap((level, index) => {
    const segments = contourSegments.value.filter((segment) => segment[4] === level)
    if (!segments.length) return []
    const targetSpeed = minimumSpeed
      + (maximumSpeed - minimumSpeed) * (0.22 + (index % 4) * 0.18)
    const targetTorque = minimumTorque
      + (maximumTorque - minimumTorque) * (0.28 + (index % 3) * 0.2)
    const selected = [...segments].sort((left, right) => {
      const leftSpeed = (left[0] + left[2]) / 2
      const leftTorque = (left[1] + left[3]) / 2
      const rightSpeed = (right[0] + right[2]) / 2
      const rightTorque = (right[1] + right[3]) / 2
      const leftDistance =
        ((leftSpeed - targetSpeed) / (maximumSpeed - minimumSpeed || 1)) ** 2
        + ((leftTorque - targetTorque) / (maximumTorque - minimumTorque || 1)) ** 2
      const rightDistance =
        ((rightSpeed - targetSpeed) / (maximumSpeed - minimumSpeed || 1)) ** 2
        + ((rightTorque - targetTorque) / (maximumTorque - minimumTorque || 1)) ** 2
      return leftDistance - rightDistance
    })[0]!
    return [[
      (selected[0] + selected[2]) / 2,
      (selected[1] + selected[3]) / 2,
      level,
    ]]
  })
})

const torqueEnvelope = computed<[number, number][]>(() =>
  props.motorMap.speed_axis_rpm.flatMap((speed, speedIndex) => {
    for (
      let torqueIndex = props.motorMap.torque_axis_nm.length - 1;
      torqueIndex >= 0;
      torqueIndex -= 1
    ) {
      if (props.motorMap.efficiency_grid[torqueIndex]![speedIndex] !== null) {
        return [[speed, props.motorMap.torque_axis_nm[torqueIndex]!]]
      }
    }
    return []
  }),
)

const renderMapCell: CustomSeriesRenderItem = (_params, api) => {
  const speed = Number(api.value(0))
  const torque = Number(api.value(1))
  const speedStep = denseSpeedAxis.value[1]! - denseSpeedAxis.value[0]!
  const torqueStep = denseTorqueAxis.value[1]! - denseTorqueAxis.value[0]!
  const topLeft = api.coord([speed - speedStep / 2, torque + torqueStep / 2])
  const bottomRight = api.coord([speed + speedStep / 2, torque - torqueStep / 2])
  return {
    type: 'rect',
    shape: {
      x: topLeft[0],
      y: topLeft[1],
      width: bottomRight[0]! - topLeft[0]! + 0.8,
      height: bottomRight[1]! - topLeft[1]! + 0.8,
    },
    style: {
      fill: api.visual('color'),
    },
  }
}

const renderContourSegment: CustomSeriesRenderItem = (_params, api) => {
  const start = api.coord([api.value(0), api.value(1)])
  const end = api.coord([api.value(2), api.value(3)])
  const shape = {
    x1: start[0],
    y1: start[1],
    x2: end[0],
    y2: end[1],
  }
  return {
    type: 'group',
    children: [
      {
        type: 'line',
        shape,
        style: {
          stroke: 'rgba(15, 23, 42, 0.38)',
          lineWidth: 3,
        },
      },
      {
        type: 'line',
        shape,
        style: {
          stroke: 'rgba(255, 255, 255, 0.94)',
          lineWidth: 1.15,
        },
      },
    ],
  }
}

const option = computed<EChartsOption>(() => ({
  animationDuration: 350,
  legend: {
    top: 0,
    left: 'center',
    data: ['有效转矩包络', '工况运行点', '超出 MAP'],
  },
  tooltip: {
    trigger: 'item',
    formatter: (params) => {
      const item = params as unknown as {
        seriesName: string
        value: Array<number | null>
      }
      const value = item.value
      if (item.seriesName === '电机效率 MAP') {
        return [
          '<strong>电机效率 MAP</strong>',
          `电机转速：${Number(value[0]).toFixed(0)} rpm`,
          `电机转矩：${Number(value[1]).toFixed(1)} N·m`,
          `效率：${Number(value[2]).toFixed(1)}%`,
        ].join('<br>')
      }
      if (item.seriesName === '有效转矩包络') {
        return [
          '<strong>有效转矩包络</strong>',
          `电机转速：${Number(value[0]).toFixed(0)} rpm`,
          `最大有效转矩：${Number(value[1]).toFixed(1)} N·m`,
        ].join('<br>')
      }

      const efficiencyText =
        value[3] === null || value[3] === undefined
          ? '未覆盖'
          : `${Number(value[3]).toFixed(1)}%`
      return [
        `<strong>${item.seriesName}</strong>`,
        `电机转速：${Number(value[0]).toFixed(1)} rpm`,
        `电机转矩：${Number(value[1]).toFixed(2)} N·m`,
        `平均效率：${efficiencyText}`,
        `合并采样：${Number(value[2])} 个`,
        `牵引机械能：${Number(value[4]).toFixed(5)} kWh`,
      ].join('<br>')
    },
  },
  visualMap: {
    type: 'continuous',
    seriesIndex: 0,
    dimension: 2,
    min: props.motorMap.min_efficiency * 100,
    max: props.motorMap.max_efficiency * 100,
    calculable: true,
    orient: 'vertical',
    right: 4,
    top: 82,
    precision: 1,
    formatter: (value) => `${Number(value).toFixed(0)}%`,
    inRange: {
      color: ['#dbeafe', '#7dd3fc', '#34d399', '#facc15', '#f97316', '#dc2626'],
    },
  },
  grid: {
    left: 78,
    right: 94,
    top: 62,
    bottom: 78,
    containLabel: false,
  },
  dataZoom: [
    { type: 'inside', xAxisIndex: 0 },
    { type: 'slider', xAxisIndex: 0, height: 18, bottom: 6 },
  ],
  xAxis: {
    type: 'value',
    name: '电机转速 (rpm)',
    nameLocation: 'middle',
    nameGap: 34,
    min: props.motorMap.speed_axis_rpm[0],
    max: props.motorMap.speed_axis_rpm.at(-1),
    splitNumber: 9,
    axisLabel: {
      formatter: (value: number) => value.toFixed(0),
    },
  },
  yAxis: {
    type: 'value',
    name: '电机转矩 (N·m)',
    nameLocation: 'middle',
    nameGap: 56,
    min: props.motorMap.torque_axis_nm[0],
    max: props.motorMap.torque_axis_nm.at(-1),
    splitNumber: 6,
    axisLabel: {
      formatter: (value: number) => value.toFixed(0),
    },
  },
  series: [
    {
      name: '电机效率 MAP',
      type: 'custom',
      coordinateSystem: 'cartesian2d',
      renderItem: renderMapCell,
      dimensions: ['speed', 'torque', 'efficiency'],
      encode: {
        x: 0,
        y: 1,
        tooltip: [0, 1, 2],
      },
      data: mapCells.value,
      progressive: 2000,
      clip: true,
      z: 1,
    },
    {
      name: '效率等高线',
      type: 'custom',
      coordinateSystem: 'cartesian2d',
      renderItem: renderContourSegment,
      data: contourSegments.value,
      silent: true,
      clip: true,
      z: 2,
    },
    {
      name: '等高线标签',
      type: 'scatter',
      data: contourLabels.value,
      symbolSize: 0,
      silent: true,
      label: {
        show: true,
        position: 'top',
        distance: 2,
        formatter: (params) => {
          const value = (params as unknown as { value: ContourLabel }).value
          return `${Number(value[2]).toFixed(Number.isInteger(value[2]) ? 0 : 1)}%`
        },
        color: '#0f172a',
        fontSize: 10,
        fontWeight: 600,
        backgroundColor: 'rgba(255, 255, 255, 0.88)',
        borderColor: 'rgba(15, 23, 42, 0.22)',
        borderWidth: 1,
        borderRadius: 3,
        padding: [2, 4],
      },
      z: 3,
    },
    {
      name: '有效转矩包络',
      type: 'line',
      data: torqueEnvelope.value,
      showSymbol: false,
      smooth: 0.16,
      lineStyle: {
        color: '#0f172a',
        width: 2.4,
        type: 'dashed',
        shadowColor: 'rgba(255, 255, 255, 0.85)',
        shadowBlur: 2,
      },
      itemStyle: {
        color: '#0f172a',
      },
      z: 4,
    },
    {
      name: '工况运行点',
      type: 'scatter',
      data: coveredPoints.value,
      symbolSize: (value: ClusterValue) =>
        Math.min(28, 7 + Math.sqrt(Number(value[2])) * 3),
      itemStyle: {
        color: '#1d4ed8',
        borderColor: '#ffffff',
        borderWidth: 1.5,
        opacity: 0.82,
      },
      emphasis: {
        scale: 1.3,
      },
      z: 5,
    },
    {
      name: '超出 MAP',
      type: 'scatter',
      data: uncoveredPoints.value,
      symbol: 'diamond',
      symbolSize: (value: ClusterValue) =>
        Math.min(30, 9 + Math.sqrt(Number(value[2])) * 3),
      itemStyle: {
        color: '#dc2626',
        borderColor: '#ffffff',
        borderWidth: 1.5,
        opacity: 0.9,
      },
      emphasis: {
        scale: 1.3,
      },
      z: 6,
    },
  ],
}))
</script>

<template>
  <VChart :option="option" autoresize class="motor-map-chart" />
</template>

<style scoped>
.motor-map-chart {
  width: 100%;
  height: 34rem;
}
</style>
