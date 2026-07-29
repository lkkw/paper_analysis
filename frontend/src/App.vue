<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import {
  ActivityIcon,
  AlertTriangleIcon,
  CalculatorIcon,
  CheckCircle2Icon,
  CpuIcon,
  FileSpreadsheetIcon,
  MapIcon,
  UploadIcon,
  WaypointsIcon,
  ZapIcon,
} from '@lucide/vue'

import {
  parseControllerMapFile,
  parseCycleFile,
  parseMotorMapFile,
  parseReducerMapFile,
  runDemandAnalysis,
  runMotorEvaluation,
  runPowertrainEvaluation,
} from '@/api/client'
import AppSidebar, { type AnalysisStage } from '@/components/AppSidebar.vue'
import CycleDemandChart from '@/components/charts/CycleDemandChart.vue'
import MotorEfficiencyMapChart from '@/components/charts/MotorEfficiencyMapChart.vue'
import MotorPointChart from '@/components/charts/MotorPointChart.vue'
import PowertrainLossChart from '@/components/charts/PowertrainLossChart.vue'
import ProcessingNotices from '@/components/ProcessingNotices.vue'
import RatioOptimizationView from '@/components/RatioOptimizationView.vue'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import {
  Empty,
  EmptyContent,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from '@/components/ui/empty'
import {
  Field,
  FieldDescription,
  FieldGroup,
  FieldLabel,
} from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Separator } from '@/components/ui/separator'
import { Spinner } from '@/components/ui/spinner'
import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from '@/components/ui/sidebar'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import type {
  CycleSummary,
  DemandAnalysisResponse,
  MotorEvaluationResponse,
  MotorMapSummary,
  PowertrainEvaluationResponse,
  VehicleParameters,
} from '@/types/analysis'

const activeStage = ref<AnalysisStage>('demand')
const selectedFile = ref<File | null>(null)
const cycle = ref<CycleSummary | null>(null)
const result = ref<DemandAnalysisResponse | null>(null)
const uploading = ref(false)
const analyzing = ref(false)

const selectedMotorMapFile = ref<File | null>(null)
const motorMap = ref<MotorMapSummary | null>(null)
const motorEvaluation = ref<MotorEvaluationResponse | null>(null)
const mapUploading = ref(false)
const mapEvaluating = ref(false)
const selectedControllerMapFile = ref<File | null>(null)
const controllerMap = ref<MotorMapSummary | null>(null)
const controllerMapUploading = ref(false)
const selectedReducerMapFile = ref<File | null>(null)
const reducerInputKey = ref(0)
const reducerMap = ref<MotorMapSummary | null>(null)
const reducerMapUploading = ref(false)
const powertrainReducerEfficiency = ref(0.97)
const powertrainEvaluation = ref<PowertrainEvaluationResponse | null>(null)
const powertrainEvaluating = ref(false)
const errorMessage = ref('')

const vehicle = reactive<VehicleParameters>({
  mass_kg: 930,
  frontal_area_m2: 2.162,
  drag_coefficient: 0.385,
  rolling_resistance_coefficient: 0.0075,
  wheel_radius_m: 0.247,
  gear_ratio: 6.736,
  reducer_efficiency: 0.97,
  road_grade_pct: 0,
  rotating_mass_factor: 1.05,
  air_density_kg_m3: 1.225,
})

const currentStageMeta = computed(() => {
  if (activeStage.value === 'demand') {
    return {
      eyebrow: '阶段 1',
      title: '工况需求分析',
      description: '从时间—车速工况推导轮边与电机机械需求',
    }
  }
  if (activeStage.value === 'motor') {
    return {
      eyebrow: '阶段 2',
      title: '电机方案评价',
      description: '将牵引运行点叠加到效率 MAP 并评价匹配程度',
    }
  }
  if (activeStage.value === 'ratio') {
    return {
      eyebrow: '固定 MAP',
      title: '减速比寻优',
      description: '扫描候选减速比，按输入能量与性能约束排名',
    }
  }
  return {
    eyebrow: '阶段 3A',
    title: '动力总成评价',
    description: '联合减速器、电机与控制器效率，拆解直流侧能量和损失',
  }
})

const summaryCards = computed(() => {
  if (!result.value) return []
  const summary = result.value.summary
  return [
    {
      label: '峰值电机转速',
      value: summary.peak_motor_speed_rpm.toFixed(0),
      unit: 'rpm',
    },
    {
      label: '峰值电机转矩',
      value: summary.peak_motor_torque_nm.toFixed(1),
      unit: 'N·m',
    },
    {
      label: '峰值机械功率',
      value: summary.peak_motor_power_kw.toFixed(2),
      unit: 'kW',
    },
    {
      label: '牵引机械能',
      value: summary.traction_mechanical_energy_kwh.toFixed(3),
      unit: 'kWh',
    },
  ]
})

const motorSummaryCards = computed(() => {
  if (!motorEvaluation.value) return []
  const summary = motorEvaluation.value.summary
  return [
    {
      label: '能量加权平均效率',
      value: summary.average_efficiency === null
        ? '—'
        : (summary.average_efficiency * 100).toFixed(1),
      unit: summary.average_efficiency === null ? '' : '%',
    },
    {
      label: '运行点覆盖率',
      value: summary.sample_coverage_pct.toFixed(1),
      unit: '%',
    },
    {
      label: '机械能覆盖率',
      value: summary.energy_coverage_pct.toFixed(1),
      unit: '%',
    },
    {
      label: '已覆盖输入能量',
      value: summary.covered_input_energy_kwh.toFixed(3),
      unit: 'kWh',
    },
    {
      label: '高效区机械能占比',
      value: summary.high_efficiency_energy_share_pct.toFixed(1),
      unit: '%',
    },
  ]
})

const powertrainSummaryCards = computed(() => {
  if (!powertrainEvaluation.value) return []
  const summary = powertrainEvaluation.value.summary
  return [
    {
      label: '动力总成综合效率',
      value: summary.overall_efficiency === null
        ? '—'
        : (summary.overall_efficiency * 100).toFixed(1),
      unit: summary.overall_efficiency === null ? '' : '%',
    },
    {
      label: '机械能覆盖率',
      value: summary.energy_coverage_pct.toFixed(1),
      unit: '%',
    },
    {
      label: '轮边机械能',
      value: summary.wheel_mechanical_energy_kwh.toFixed(3),
      unit: 'kWh',
    },
    {
      label: '直流侧输入能量',
      value: summary.dc_input_energy_kwh.toFixed(3),
      unit: 'kWh',
    },
    {
      label: '三部件总损失',
      value: summary.total_loss_kwh.toFixed(3),
      unit: 'kWh',
    },
  ]
})

const validPowertrainReducerEfficiency = computed(
  () =>
    Number.isFinite(powertrainReducerEfficiency.value)
    && powertrainReducerEfficiency.value > 0
    && powertrainReducerEfficiency.value <= 1,
)

function mapCoverageRange(component: string, source: string): string {
  if (source === '常数效率') {
    return '全部牵引点（不受 MAP 包络限制）'
  }

  const map = component === '减速器'
    ? reducerMap.value
    : component === '电机'
      ? motorMap.value
      : controllerMap.value
  if (!map) return '—'

  const coordinateSystem = component === '减速器' ? '输出轴' : '电机侧'
  const minSpeed = map.speed_axis_rpm[0]
  const maxSpeed = map.speed_axis_rpm.at(-1)
  const minTorque = map.torque_axis_nm[0]
  const maxTorque = map.torque_axis_nm.at(-1)
  return `${coordinateSystem}：${minSpeed?.toFixed(0)}～${maxSpeed?.toFixed(0)} rpm；${minTorque?.toFixed(1)}～${maxTorque?.toFixed(1)} N·m`
}

function readableError(error: unknown): string {
  return error instanceof Error ? error.message : '操作失败，请检查后端服务。'
}

function clearDemandResults() {
  result.value = null
  motorEvaluation.value = null
  powertrainEvaluation.value = null
}

function onFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  selectedFile.value = input.files?.[0] ?? null
  cycle.value = null
  clearDemandResults()
  errorMessage.value = ''
}

function onMotorMapFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  selectedMotorMapFile.value = input.files?.[0] ?? null
  motorMap.value = null
  motorEvaluation.value = null
  powertrainEvaluation.value = null
  errorMessage.value = ''
}

function onControllerMapFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  selectedControllerMapFile.value = input.files?.[0] ?? null
  controllerMap.value = null
  powertrainEvaluation.value = null
  errorMessage.value = ''
}

function onReducerMapFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  selectedReducerMapFile.value = input.files?.[0] ?? null
  reducerMap.value = null
  powertrainEvaluation.value = null
  errorMessage.value = ''
}

async function uploadCycle() {
  if (!selectedFile.value) return
  uploading.value = true
  errorMessage.value = ''
  try {
    cycle.value = await parseCycleFile(selectedFile.value)
    clearDemandResults()
  } catch (error) {
    cycle.value = null
    errorMessage.value = readableError(error)
  } finally {
    uploading.value = false
  }
}

async function analyze() {
  if (!cycle.value) return
  analyzing.value = true
  errorMessage.value = ''
  try {
    result.value = await runDemandAnalysis(cycle.value.points, { ...vehicle })
    motorEvaluation.value = null
    powertrainEvaluation.value = null
    requestAnimationFrame(() => {
      document.querySelector('#analysis-results')?.scrollIntoView({
        behavior: 'smooth',
        block: 'start',
      })
    })
  } catch (error) {
    clearDemandResults()
    errorMessage.value = readableError(error)
  } finally {
    analyzing.value = false
  }
}

async function uploadMotorMap() {
  if (!selectedMotorMapFile.value) return
  mapUploading.value = true
  errorMessage.value = ''
  try {
    motorMap.value = await parseMotorMapFile(selectedMotorMapFile.value)
    motorEvaluation.value = null
    powertrainEvaluation.value = null
  } catch (error) {
    motorMap.value = null
    errorMessage.value = readableError(error)
  } finally {
    mapUploading.value = false
  }
}

async function uploadControllerMap() {
  if (!selectedControllerMapFile.value) return
  controllerMapUploading.value = true
  errorMessage.value = ''
  try {
    controllerMap.value = await parseControllerMapFile(
      selectedControllerMapFile.value,
    )
    powertrainEvaluation.value = null
  } catch (error) {
    controllerMap.value = null
    errorMessage.value = readableError(error)
  } finally {
    controllerMapUploading.value = false
  }
}

async function uploadReducerMap() {
  if (!selectedReducerMapFile.value) return
  reducerMapUploading.value = true
  errorMessage.value = ''
  try {
    reducerMap.value = await parseReducerMapFile(selectedReducerMapFile.value)
    powertrainEvaluation.value = null
  } catch (error) {
    reducerMap.value = null
    errorMessage.value = readableError(error)
  } finally {
    reducerMapUploading.value = false
  }
}

function removeReducerMap() {
  selectedReducerMapFile.value = null
  reducerMap.value = null
  reducerInputKey.value += 1
  powertrainEvaluation.value = null
}

async function evaluateMotor() {
  if (!result.value || !motorMap.value) return
  mapEvaluating.value = true
  errorMessage.value = ''
  try {
    motorEvaluation.value = await runMotorEvaluation(
      result.value.points,
      motorMap.value,
    )
    requestAnimationFrame(() => {
      document.querySelector('#motor-evaluation-results')?.scrollIntoView({
        behavior: 'smooth',
        block: 'start',
      })
    })
  } catch (error) {
    motorEvaluation.value = null
    errorMessage.value = readableError(error)
  } finally {
    mapEvaluating.value = false
  }
}

async function evaluatePowertrain() {
  if (!result.value || !motorMap.value || !controllerMap.value) return
  powertrainEvaluating.value = true
  errorMessage.value = ''
  try {
    powertrainEvaluation.value = await runPowertrainEvaluation(
      result.value.points,
      motorMap.value,
      controllerMap.value,
      vehicle.gear_ratio,
      vehicle.reducer_efficiency,
      powertrainReducerEfficiency.value,
      reducerMap.value,
    )
    requestAnimationFrame(() => {
      document.querySelector('#powertrain-evaluation-results')?.scrollIntoView({
        behavior: 'smooth',
        block: 'start',
      })
    })
  } catch (error) {
    powertrainEvaluation.value = null
    errorMessage.value = readableError(error)
  } finally {
    powertrainEvaluating.value = false
  }
}

function applyOptimizedRatio(ratio: number) {
  vehicle.gear_ratio = ratio
  activeStage.value = 'demand'
}

watch(powertrainReducerEfficiency, () => {
  powertrainEvaluation.value = null
})

watch(
  vehicle,
  () => {
    if (result.value) clearDemandResults()
  },
  { deep: true },
)
</script>

<template>
  <SidebarProvider>
    <AppSidebar
      :active-stage="activeStage"
      @select-stage="activeStage = $event"
    />

    <SidebarInset class="min-w-0 bg-muted/30">
      <header class="sticky top-0 z-10 flex h-16 shrink-0 items-center gap-3 border-b bg-background px-4">
        <SidebarTrigger />
        <Separator orientation="vertical" class="h-5" />
        <div class="flex min-w-0 flex-1 items-center justify-between gap-4">
          <div class="min-w-0">
            <p class="truncate text-sm font-semibold">{{ currentStageMeta.title }}</p>
            <p class="truncate text-xs text-muted-foreground">{{ currentStageMeta.description }}</p>
          </div>
          <Badge variant="secondary">{{ currentStageMeta.eyebrow }}</Badge>
        </div>
      </header>

      <div class="flex w-full max-w-none flex-1 flex-col gap-6 p-4 md:p-6 xl:p-8">
      <Alert v-if="errorMessage" variant="destructive" class="mb-6">
        <AlertTriangleIcon />
        <AlertTitle>操作未完成</AlertTitle>
        <AlertDescription>{{ errorMessage }}</AlertDescription>
      </Alert>

        <section v-if="activeStage === 'demand'" class="flex flex-col gap-6">
          <Alert>
            <ActivityIcon />
            <AlertTitle>第一阶段计算边界</AlertTitle>
            <AlertDescription>
              只计算机械需求、高负荷点和能量集中区域，不需要电机效率 MAP，也不计算电耗或续航。
            </AlertDescription>
          </Alert>

          <div class="grid items-start gap-6 lg:grid-cols-[0.9fr_1.1fr]">
            <Card>
              <CardHeader>
                <CardTitle class="flex items-center gap-2">
                  <FileSpreadsheetIcon />
                  1. 上传工况
                </CardTitle>
                <CardDescription>
                  支持英文或中文时间—车速表头，系统会自动识别字段和常见单位。
                </CardDescription>
              </CardHeader>
              <CardContent class="flex flex-col gap-5">
                <FieldGroup>
                  <Field>
                    <FieldLabel for="cycle-file">工况 CSV/XLSX 文件</FieldLabel>
                    <Input
                      id="cycle-file"
                      type="file"
                      accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                      @change="onFileChange"
                    />
                    <FieldDescription>
                      CSV 或 XLSX 首个工作表：time_s,speed_kmh 或 时间(s),车速(km/h)。
                      单文件不超过 5 MB。
                    </FieldDescription>
                  </Field>
                </FieldGroup>

                <Button :disabled="!selectedFile || uploading" @click="uploadCycle">
                  <Spinner v-if="uploading" data-icon="inline-start" />
                  <UploadIcon v-else data-icon="inline-start" />
                  {{ uploading ? '正在解析工况' : '上传并校验' }}
                </Button>

                <Alert v-if="cycle">
                  <CheckCircle2Icon />
                  <AlertTitle>{{ cycle.file_name }}</AlertTitle>
                  <AlertDescription>
                    已读取 {{ cycle.sample_count }} 个点，持续 {{ cycle.duration_s.toFixed(0) }} s，
                    行驶 {{ cycle.distance_km.toFixed(3) }} km。
                  </AlertDescription>
                </Alert>

                <ProcessingNotices
                  :notices="cycle?.warnings ?? []"
                  title="工况数据处理提示"
                />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle class="flex items-center gap-2">
                  <CalculatorIcon />
                  2. 整车与传动参数
                </CardTitle>
                <CardDescription>
                  默认值取自论文示例车型，可按当前车型修改。
                </CardDescription>
              </CardHeader>
              <CardContent>
                <FieldGroup class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  <Field>
                    <FieldLabel for="mass">整车质量 (kg)</FieldLabel>
                    <Input id="mass" v-model.number="vehicle.mass_kg" type="number" min="1" step="1" />
                  </Field>
                  <Field>
                    <FieldLabel for="area">迎风面积 (m²)</FieldLabel>
                    <Input id="area" v-model.number="vehicle.frontal_area_m2" type="number" min="0.1" step="0.001" />
                  </Field>
                  <Field>
                    <FieldLabel for="drag">空气阻力系数</FieldLabel>
                    <Input id="drag" v-model.number="vehicle.drag_coefficient" type="number" min="0" step="0.001" />
                  </Field>
                  <Field>
                    <FieldLabel for="rolling">滚动阻力系数</FieldLabel>
                    <Input id="rolling" v-model.number="vehicle.rolling_resistance_coefficient" type="number" min="0" step="0.0001" />
                  </Field>
                  <Field>
                    <FieldLabel for="radius">轮胎滚动半径 (m)</FieldLabel>
                    <Input id="radius" v-model.number="vehicle.wheel_radius_m" type="number" min="0.01" step="0.001" />
                  </Field>
                  <Field>
                    <FieldLabel for="ratio">减速比</FieldLabel>
                    <Input id="ratio" v-model.number="vehicle.gear_ratio" type="number" min="0.1" step="0.001" />
                  </Field>
                  <Field>
                    <FieldLabel for="efficiency">减速器机械效率</FieldLabel>
                    <Input id="efficiency" v-model.number="vehicle.reducer_efficiency" type="number" min="0.01" max="1" step="0.001" />
                  </Field>
                  <Field>
                    <FieldLabel for="grade">道路坡度 (%)</FieldLabel>
                    <Input id="grade" v-model.number="vehicle.road_grade_pct" type="number" min="-50" max="50" step="0.1" />
                  </Field>
                  <Field>
                    <FieldLabel for="rotating">旋转质量系数</FieldLabel>
                    <Input id="rotating" v-model.number="vehicle.rotating_mass_factor" type="number" min="1" max="2" step="0.01" />
                  </Field>
                </FieldGroup>
              </CardContent>
              <CardFooter>
                <Button class="w-full" :disabled="!cycle || analyzing" @click="analyze">
                  <Spinner v-if="analyzing" data-icon="inline-start" />
                  <CalculatorIcon v-else data-icon="inline-start" />
                  {{ analyzing ? '正在计算' : '开始工况需求分析' }}
                </Button>
              </CardFooter>
            </Card>
          </div>

          <section id="analysis-results" class="scroll-mt-6">
            <Empty v-if="!result" class="border bg-background py-16">
              <EmptyHeader class="max-w-md">
                <EmptyMedia variant="icon">
                  <ActivityIcon class="h-6 w-6" />
                </EmptyMedia>
                <EmptyTitle class="text-xl">等待工况需求计算</EmptyTitle>
                <EmptyDescription class="text-base mt-2 text-wrap">
                  上传有效 CSV 并确认整车参数后，计算结果将在这里显示。
                </EmptyDescription>
              </EmptyHeader>
            </Empty>

            <div v-else class="flex flex-col gap-6">
              <div class="flex flex-col gap-2">
                <p class="text-sm font-medium text-primary">分析完成</p>
                <h2 class="text-2xl font-semibold tracking-tight">工况需求分析结果</h2>
                <p class="text-sm text-muted-foreground">{{ result.scope }}</p>
              </div>

              <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <Card v-for="item in summaryCards" :key="item.label">
                  <CardHeader>
                    <CardDescription>{{ item.label }}</CardDescription>
                    <CardTitle class="text-3xl">
                      {{ item.value }}
                      <span class="text-sm font-normal text-muted-foreground">{{ item.unit }}</span>
                    </CardTitle>
                  </CardHeader>
                </Card>
              </div>

              <div class="grid gap-6 xl:grid-cols-2">
                <Card>
                  <CardHeader>
                    <CardTitle>车速与电机机械功率</CardTitle>
                    <CardDescription>功率为负表示车辆处于机械制动需求状态。</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <CycleDemandChart :points="result.points" />
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                  <CardTitle>电机需求运行点</CardTitle>
                  <CardDescription>
                      每个圆点代表一个逐秒采样；颜色区分驱动与制动状态，
                      重叠越密集表示该运行区域出现越频繁。
                  </CardDescription>
                  </CardHeader>
                  <CardContent>
                    <MotorPointChart :points="result.points" />
                  </CardContent>
                </Card>
              </div>

              <Card>
                <CardHeader>
                  <CardTitle>主要机械能耗工况点</CardTitle>
                  <CardDescription>
                    按每个时间区间的牵引机械能排序，用于识别电机应重点覆盖的区域。
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>时间</TableHead>
                        <TableHead>车速</TableHead>
                        <TableHead>电机转速</TableHead>
                        <TableHead>电机转矩</TableHead>
                        <TableHead>机械能</TableHead>
                        <TableHead class="text-right">占比</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      <TableRow v-for="point in result.top_energy_points" :key="point.time_s">
                        <TableCell>{{ point.time_s.toFixed(0) }} s</TableCell>
                        <TableCell>{{ point.speed_kmh.toFixed(1) }} km/h</TableCell>
                        <TableCell>{{ point.motor_speed_rpm.toFixed(0) }} rpm</TableCell>
                        <TableCell>{{ point.motor_torque_nm.toFixed(2) }} N·m</TableCell>
                        <TableCell>{{ point.energy_kwh.toFixed(5) }} kWh</TableCell>
                        <TableCell class="text-right">{{ point.share_pct.toFixed(2) }}%</TableCell>
                      </TableRow>
                    </TableBody>
                  </Table>
                </CardContent>
                <CardFooter class="flex flex-col items-start gap-3 text-sm text-muted-foreground">
                  <Separator />
                  <p>
                    当前牵引机械能 {{ result.summary.traction_mechanical_energy_kwh.toFixed(3) }} kWh；
                    可用制动机械能 {{ result.summary.braking_mechanical_energy_kwh.toFixed(3) }} kWh。
                    接入效率 MAP 后才能换算电机输入能量。
                  </p>
                </CardFooter>
              </Card>
            </div>
          </section>
        </section>

        <section v-else-if="activeStage === 'motor'" class="flex flex-col gap-6">
          <Alert>
            <MapIcon />
            <AlertTitle>第二阶段计算边界</AlertTitle>
            <AlertDescription>
              将第一阶段的牵引运行点叠加到电机效率 MAP，只评价驱动效率与输入能量；
              制动回收不套用这张牵引 MAP。
            </AlertDescription>
          </Alert>

          <div class="grid items-start gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle class="flex items-center gap-2">
                  <MapIcon />
                  1. 上传电机效率 MAP
                </CardTitle>
                <CardDescription>
                  支持三列长表和二维矩阵 MAP；矩阵中的空白单元格会作为有效运行包络外区域。
                </CardDescription>
              </CardHeader>
              <CardContent class="flex flex-col gap-5">
                <FieldGroup>
                  <Field>
                    <FieldLabel for="motor-map-file">电机效率 MAP 文件</FieldLabel>
                    <Input
                      id="motor-map-file"
                      type="file"
                      accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                      @change="onMotorMapFileChange"
                    />
                    <FieldDescription>
                      CSV 使用 motor_speed_rpm、motor_torque_nm、efficiency 三列；
                      XLSX 还支持首行为转速、首列为转矩、内部为效率的矩阵格式，并读取首个工作表。
                    </FieldDescription>
                  </Field>
                </FieldGroup>

                <Button :disabled="!selectedMotorMapFile || mapUploading" @click="uploadMotorMap">
                  <Spinner v-if="mapUploading" data-icon="inline-start" />
                  <UploadIcon v-else data-icon="inline-start" />
                  {{ mapUploading ? '正在解析 MAP' : '上传并校验 MAP' }}
                </Button>

                <Alert v-if="motorMap">
                  <CheckCircle2Icon />
                  <AlertTitle>{{ motorMap.file_name }}</AlertTitle>
                  <AlertDescription>
                    已读取 {{ motorMap.point_count }} 个网格点；转速
                    {{ motorMap.speed_axis_rpm[0]?.toFixed(0) }}～{{ motorMap.speed_axis_rpm.at(-1)?.toFixed(0) }} rpm，
                    转矩 {{ motorMap.torque_axis_nm[0]?.toFixed(1) }}～{{ motorMap.torque_axis_nm.at(-1)?.toFixed(1) }} N·m，
                    效率 {{ (motorMap.min_efficiency * 100).toFixed(1) }}%～{{ (motorMap.max_efficiency * 100).toFixed(1) }}%。
                  </AlertDescription>
                </Alert>

                <ProcessingNotices
                  :notices="motorMap?.warnings ?? []"
                  title="MAP 数据处理提示"
                />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle class="flex items-center gap-2">
                  <CpuIcon />
                  2. 确认评价条件
                </CardTitle>
                <CardDescription>
                  评价使用当前第一阶段结果和当前已上传的效率 MAP。
                </CardDescription>
              </CardHeader>
              <CardContent class="flex flex-col gap-4">
                <div class="flex items-start justify-between gap-4 rounded-lg border p-4">
                  <div class="flex flex-col gap-1">
                    <p class="font-medium">工况需求结果</p>
                    <p class="text-sm text-muted-foreground">
                      {{ result
                        ? `${cycle?.file_name ?? '当前工况'} · ${result.points.length} 个采样点`
                        : '尚未完成第一阶段计算' }}
                    </p>
                  </div>
                  <Badge :variant="result ? 'secondary' : 'outline'">
                    {{ result ? '已就绪' : '缺少' }}
                  </Badge>
                </div>

                <div class="flex items-start justify-between gap-4 rounded-lg border p-4">
                  <div class="flex flex-col gap-1">
                    <p class="font-medium">电机效率 MAP</p>
                    <p class="text-sm text-muted-foreground">
                      {{ motorMap ? `${motorMap.file_name} · ${motorMap.point_count} 个网格点` : '尚未上传有效 MAP' }}
                    </p>
                  </div>
                  <Badge :variant="motorMap ? 'secondary' : 'outline'">
                    {{ motorMap ? '已就绪' : '缺少' }}
                  </Badge>
                </div>
              </CardContent>
              <CardFooter class="flex flex-col gap-3">
                <Button
                  v-if="!result"
                  variant="outline"
                  class="w-full"
                  @click="activeStage = 'demand'"
                >
                  返回第一阶段计算
                </Button>
                <Button
                  class="w-full"
                  :disabled="!result || !motorMap || mapEvaluating"
                  @click="evaluateMotor"
                >
                  <Spinner v-if="mapEvaluating" data-icon="inline-start" />
                  <CpuIcon v-else data-icon="inline-start" />
                  {{ mapEvaluating ? '正在评价电机方案' : '开始电机方案评价' }}
                </Button>
              </CardFooter>
            </Card>
          </div>

          <section id="motor-evaluation-results" class="scroll-mt-6">
            <Empty v-if="!motorEvaluation" class="border bg-background py-16">
              <EmptyHeader class="max-w-md">
                <EmptyMedia variant="icon">
                  <MapIcon class="h-6 w-6" />
                </EmptyMedia>
                <EmptyTitle class="text-xl">等待电机方案评价</EmptyTitle>
                <EmptyDescription class="text-base mt-2 text-wrap">
                  先完成第一阶段工况需求计算，再上传电机效率 MAP；两项就绪后即可开始评价。
                </EmptyDescription>
              </EmptyHeader>
              <EmptyContent class="flex-row flex-wrap justify-center gap-3 mt-4">
                <Badge :variant="result ? 'secondary' : 'outline'" class="text-sm px-4 py-1">
                  工况需求：{{ result ? '已就绪' : '未就绪' }}
                </Badge>
                <Badge :variant="motorMap ? 'secondary' : 'outline'" class="text-sm px-4 py-1">
                  效率 MAP：{{ motorMap ? '已就绪' : '未就绪' }}
                </Badge>
              </EmptyContent>
            </Empty>

            <div v-else-if="motorMap" class="flex flex-col gap-6">
              <div class="flex flex-col gap-2">
                <p class="text-sm font-medium text-primary">评价完成</p>
                <h2 class="text-2xl font-semibold tracking-tight">电机方案评价结果</h2>
                <p class="text-sm text-muted-foreground">{{ motorEvaluation.scope }}</p>
              </div>

              <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
                <Card v-for="item in motorSummaryCards" :key="item.label">
                  <CardHeader>
                    <CardDescription>{{ item.label }}</CardDescription>
                    <CardTitle class="text-3xl">
                      {{ item.value }}
                      <span class="text-sm font-normal text-muted-foreground">{{ item.unit }}</span>
                    </CardTitle>
                  </CardHeader>
                </Card>
              </div>

              <Alert v-if="motorEvaluation.summary.energy_coverage_pct < 99.999" variant="destructive">
                <AlertTriangleIcon />
                <AlertTitle>MAP 未覆盖全部牵引需求</AlertTitle>
                <AlertDescription>
                  仅有 {{ motorEvaluation.summary.energy_coverage_pct.toFixed(1) }}% 的牵引机械能可计算效率，
                  因此“已覆盖输入能量”不能视为整个工况的完整电耗。
                </AlertDescription>
              </Alert>
              <Alert v-else>
                <CheckCircle2Icon />
                <AlertTitle>牵引需求已完整覆盖</AlertTitle>
                <AlertDescription>
                  当前 MAP 覆盖全部牵引机械能，可据此评价该工况下的电机驱动效率。
                </AlertDescription>
              </Alert>

              <Card>
                <CardHeader>
                  <CardTitle>效率 MAP 与工况运行点</CardTitle>
                  <CardDescription>
                    填色与白色等高线表示电机效率，黑色虚线为有效转矩包络；
                    蓝色圆点为已覆盖牵引点，红色菱形为超出 MAP 的点。
                    每个标记对应一个牵引采样点。
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <MotorEfficiencyMapChart
                    :motor-map="motorMap"
                    :points="motorEvaluation.points"
                  />
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>超出 MAP 的主要工况点</CardTitle>
                  <CardDescription>
                    最多列出 20 个点，并按牵引机械能从高到低排序，优先检查对结果影响最大的缺口。
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <Alert v-if="motorEvaluation.out_of_map_points.length === 0">
                    <CheckCircle2Icon />
                    <AlertTitle>没有超出 MAP 的牵引点</AlertTitle>
                    <AlertDescription>当前电机效率网格完整覆盖该工况的牵引需求。</AlertDescription>
                  </Alert>
                  <Table v-else>
                    <TableHeader>
                      <TableRow>
                        <TableHead>时间</TableHead>
                        <TableHead>车速</TableHead>
                        <TableHead>电机转速</TableHead>
                        <TableHead>电机转矩</TableHead>
                        <TableHead>机械功率</TableHead>
                        <TableHead>超出原因</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      <TableRow
                        v-for="point in motorEvaluation.out_of_map_points"
                        :key="`${point.time_s}-${point.reason}`"
                      >
                        <TableCell>{{ point.time_s.toFixed(0) }} s</TableCell>
                        <TableCell>{{ point.speed_kmh.toFixed(1) }} km/h</TableCell>
                        <TableCell>{{ point.motor_speed_rpm.toFixed(0) }} rpm</TableCell>
                        <TableCell>{{ point.motor_torque_nm.toFixed(2) }} N·m</TableCell>
                        <TableCell>{{ point.mechanical_power_kw.toFixed(2) }} kW</TableCell>
                        <TableCell>{{ point.reason }}</TableCell>
                      </TableRow>
                    </TableBody>
                  </Table>
                </CardContent>
                <CardFooter class="flex flex-col items-start gap-3 text-sm text-muted-foreground">
                  <Separator />
                  <p>
                    平均效率采用能量加权算法：已覆盖牵引机械能 ÷ 已覆盖电机输入能量。
                    高效区定义为插值效率不低于 90%。
                  </p>
                </CardFooter>
              </Card>
            </div>
          </section>
        </section>

        <section v-else-if="activeStage === 'powertrain'" class="flex flex-col gap-6">
          <Alert>
            <WaypointsIcon />
            <AlertTitle>第三阶段 A 计算边界</AlertTitle>
            <AlertDescription>
              联合减速器、电机与控制器三部分效率，计算牵引工况的直流侧输入能量和部件损失；
              暂不包含电池损失、附件耗电、制动回收和续航。
            </AlertDescription>
          </Alert>

          <div class="grid items-start gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle class="flex items-center gap-2">
                  <ZapIcon />
                  1. 配置控制器与减速器
                </CardTitle>
                <CardDescription>
                  控制器 MAP 必需；减速器可使用常数效率，也可上传 MAP 覆盖常数设置。
                </CardDescription>
              </CardHeader>
              <CardContent class="flex flex-col gap-5">
                <FieldGroup>
                  <Field>
                    <FieldLabel for="controller-map-file">控制器效率 MAP</FieldLabel>
                    <Input
                      id="controller-map-file"
                      type="file"
                      accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                      @change="onControllerMapFileChange"
                    />
                    <FieldDescription>
                      使用与电机 MAP 相同的转速—转矩—效率长表或二维矩阵格式。
                    </FieldDescription>
                  </Field>
                </FieldGroup>

                <Button
                  :disabled="!selectedControllerMapFile || controllerMapUploading"
                  @click="uploadControllerMap"
                >
                  <Spinner v-if="controllerMapUploading" data-icon="inline-start" />
                  <UploadIcon v-else data-icon="inline-start" />
                  {{ controllerMapUploading ? '正在解析控制器 MAP' : '上传控制器 MAP' }}
                </Button>

                <Alert v-if="controllerMap">
                  <CheckCircle2Icon />
                  <AlertTitle>{{ controllerMap.file_name }}</AlertTitle>
                  <AlertDescription>
                    已读取 {{ controllerMap.point_count }} 个有效网格点，效率范围
                    {{ (controllerMap.min_efficiency * 100).toFixed(1) }}%～
                    {{ (controllerMap.max_efficiency * 100).toFixed(1) }}%。
                  </AlertDescription>
                </Alert>

                <ProcessingNotices
                  :notices="controllerMap?.warnings ?? []"
                  title="控制器 MAP 处理提示"
                />

                <Separator />

                <FieldGroup>
                  <Field>
                    <FieldLabel for="powertrain-reducer-efficiency">
                      减速器常数效率
                    </FieldLabel>
                    <Input
                      id="powertrain-reducer-efficiency"
                      v-model.number="powertrainReducerEfficiency"
                      type="number"
                      min="0.01"
                      max="1"
                      step="0.001"
                    />
                    <FieldDescription>
                      未上传减速器 MAP 时使用；例如 0.97 表示 97%。
                    </FieldDescription>
                  </Field>

                  <Field>
                    <FieldLabel for="reducer-map-file">
                      减速器效率 MAP（输出轴坐标，可选）
                    </FieldLabel>
                    <Input
                      :key="reducerInputKey"
                      id="reducer-map-file"
                      type="file"
                      accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                      @change="onReducerMapFileChange"
                    />
                    <FieldDescription>
                      转速轴使用减速器输出轴转速，转矩轴使用输出轴转矩；上传后优先使用 MAP。
                    </FieldDescription>
                  </Field>
                </FieldGroup>

                <div class="flex flex-col gap-3 sm:flex-row">
                  <Button
                    variant="outline"
                    class="flex-1"
                    :disabled="!selectedReducerMapFile || reducerMapUploading"
                    @click="uploadReducerMap"
                  >
                    <Spinner v-if="reducerMapUploading" data-icon="inline-start" />
                    <UploadIcon v-else data-icon="inline-start" />
                    {{ reducerMapUploading ? '正在解析' : '上传可选 MAP' }}
                  </Button>
                  <Button
                    v-if="reducerMap"
                    variant="ghost"
                    @click="removeReducerMap"
                  >
                    改用常数效率
                  </Button>
                </div>

                <Alert v-if="reducerMap">
                  <CheckCircle2Icon />
                  <AlertTitle>{{ reducerMap.file_name }}</AlertTitle>
                  <AlertDescription>
                    本次评价将使用输出轴坐标插值：转速
                    {{ reducerMap.speed_axis_rpm[0]?.toFixed(0) }}～
                    {{ reducerMap.speed_axis_rpm.at(-1)?.toFixed(0) }} rpm，转矩
                    {{ reducerMap.torque_axis_nm[0]?.toFixed(1) }}～
                    {{ reducerMap.torque_axis_nm.at(-1)?.toFixed(1) }} N·m；
                    不使用上方常数效率。
                  </AlertDescription>
                </Alert>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle class="flex items-center gap-2">
                  <WaypointsIcon />
                  2. 确认评价链路
                </CardTitle>
                <CardDescription>
                  三项输入齐备即可评价；第二阶段结果不作为第三阶段的前置条件。
                </CardDescription>
              </CardHeader>
              <CardContent class="flex flex-col gap-4">
                <div class="flex items-start justify-between gap-4 rounded-lg border p-4">
                  <div class="flex flex-col gap-1">
                    <p class="font-medium">工况机械需求</p>
                    <p class="text-sm text-muted-foreground">
                      {{ result ? `${cycle?.file_name ?? '当前工况'} · ${result.points.length} 个点` : '尚未完成第一阶段' }}
                    </p>
                  </div>
                  <Badge :variant="result ? 'secondary' : 'outline'">
                    {{ result ? '已就绪' : '缺少' }}
                  </Badge>
                </div>

                <div class="flex items-start justify-between gap-4 rounded-lg border p-4">
                  <div class="flex flex-col gap-1">
                    <p class="font-medium">电机效率 MAP</p>
                    <p class="text-sm text-muted-foreground">
                      {{ motorMap ? `${motorMap.file_name} · ${motorMap.point_count} 个网格点` : '请在第二阶段上传' }}
                    </p>
                  </div>
                  <Badge :variant="motorMap ? 'secondary' : 'outline'">
                    {{ motorMap ? '已就绪' : '缺少' }}
                  </Badge>
                </div>

                <div class="flex items-start justify-between gap-4 rounded-lg border p-4">
                  <div class="flex flex-col gap-1">
                    <p class="font-medium">控制器效率 MAP</p>
                    <p class="text-sm text-muted-foreground">
                      {{ controllerMap ? `${controllerMap.file_name} · ${controllerMap.point_count} 个网格点` : '尚未上传' }}
                    </p>
                  </div>
                  <Badge :variant="controllerMap ? 'secondary' : 'outline'">
                    {{ controllerMap ? '已就绪' : '缺少' }}
                  </Badge>
                </div>

                <div class="flex items-start justify-between gap-4 rounded-lg border p-4">
                  <div class="flex flex-col gap-1">
                    <p class="font-medium">减速器效率</p>
                    <p class="text-sm text-muted-foreground">
                      {{ reducerMap
                        ? `${reducerMap.file_name} · 效率 MAP`
                        : `常数 ${(powertrainReducerEfficiency * 100).toFixed(1)}%` }}
                    </p>
                  </div>
                  <Badge :variant="validPowertrainReducerEfficiency || reducerMap ? 'secondary' : 'outline'">
                    {{ reducerMap ? 'MAP' : validPowertrainReducerEfficiency ? '常数' : '无效' }}
                  </Badge>
                </div>
              </CardContent>
              <CardFooter class="flex flex-col gap-3">
                <Button
                  v-if="!result"
                  variant="outline"
                  class="w-full"
                  @click="activeStage = 'demand'"
                >
                  返回第一阶段计算
                </Button>
                <Button
                  v-else-if="!motorMap"
                  variant="outline"
                  class="w-full"
                  @click="activeStage = 'motor'"
                >
                  前往第二阶段上传电机 MAP
                </Button>
                <Button
                  class="w-full"
                  :disabled="
                    !result
                    || !motorMap
                    || !controllerMap
                    || (!reducerMap && !validPowertrainReducerEfficiency)
                    || powertrainEvaluating
                  "
                  @click="evaluatePowertrain"
                >
                  <Spinner v-if="powertrainEvaluating" data-icon="inline-start" />
                  <WaypointsIcon v-else data-icon="inline-start" />
                  {{ powertrainEvaluating ? '正在评价动力总成' : '开始动力总成评价' }}
                </Button>
              </CardFooter>
            </Card>
          </div>

          <section id="powertrain-evaluation-results" class="scroll-mt-6">
            <Empty v-if="!powertrainEvaluation" class="border bg-background py-16">
              <EmptyHeader class="max-w-md">
                <EmptyMedia variant="icon">
                  <WaypointsIcon class="h-6 w-6" />
                </EmptyMedia>
                <EmptyTitle class="text-xl">等待动力总成评价</EmptyTitle>
                <EmptyDescription class="text-base mt-2 text-wrap">
                  工况需求、电机 MAP、控制器 MAP 与减速器效率就绪后，可计算综合效率和损失。
                </EmptyDescription>
              </EmptyHeader>
              <EmptyContent class="flex-row flex-wrap justify-center gap-3 mt-4">
                <Badge :variant="result ? 'secondary' : 'outline'" class="text-sm px-4 py-1">
                  工况需求：{{ result ? '已就绪' : '未就绪' }}
                </Badge>
                <Badge :variant="motorMap ? 'secondary' : 'outline'" class="text-sm px-4 py-1">
                  电机 MAP：{{ motorMap ? '已就绪' : '未就绪' }}
                </Badge>
                <Badge :variant="controllerMap ? 'secondary' : 'outline'" class="text-sm px-4 py-1">
                  控制器 MAP：{{ controllerMap ? '已就绪' : '未就绪' }}
                </Badge>
                <Badge :variant="reducerMap || validPowertrainReducerEfficiency ? 'secondary' : 'outline'" class="text-sm px-4 py-1">
                  减速器：{{ reducerMap ? 'MAP' : validPowertrainReducerEfficiency ? '常数效率' : '未就绪' }}
                </Badge>
              </EmptyContent>
            </Empty>

            <div v-else class="flex flex-col gap-6">
              <div class="flex flex-col gap-2">
                <p class="text-sm font-medium text-primary">评价完成</p>
                <h2 class="text-2xl font-semibold tracking-tight">动力总成评价结果</h2>
                <p class="text-sm text-muted-foreground">{{ powertrainEvaluation.scope }}</p>
              </div>

              <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
                <Card v-for="item in powertrainSummaryCards" :key="item.label">
                  <CardHeader>
                    <CardDescription>{{ item.label }}</CardDescription>
                    <CardTitle class="text-3xl">
                      {{ item.value }}
                      <span class="text-sm font-normal text-muted-foreground">{{ item.unit }}</span>
                    </CardTitle>
                  </CardHeader>
                </Card>
              </div>

              <Alert
                v-if="powertrainEvaluation.summary.energy_coverage_pct < 99.999"
                variant="destructive"
              >
                <AlertTriangleIcon />
                <AlertTitle>部件 MAP 未覆盖全部牵引需求</AlertTitle>
                <AlertDescription>
                  只有 {{ powertrainEvaluation.summary.energy_coverage_pct.toFixed(1) }}% 的轮边机械能
                  同时被三部分覆盖；未覆盖点不会计入直流侧输入能量。
                  请结合下方 MAP 范围和超界原因检查数据包络。
                </AlertDescription>
              </Alert>
              <Alert v-else>
                <CheckCircle2Icon />
                <AlertTitle>三部分效率已完整覆盖牵引需求</AlertTitle>
                <AlertDescription>
                  当前综合效率和直流侧输入能量覆盖整个牵引工况。
                </AlertDescription>
              </Alert>

              <div class="grid gap-6 xl:grid-cols-[0.75fr_1.25fr]">
                <Card>
                  <CardHeader>
                    <CardTitle>部件能量损失</CardTitle>
                    <CardDescription>
                      按能量流向拆分减速器、电机和控制器损失。
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    <PowertrainLossChart :summary="powertrainEvaluation.summary" />
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle>各部件 MAP 覆盖情况</CardTitle>
                    <CardDescription>
                      单独定位是哪一部分的效率数据未覆盖当前运行点。
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    <Table class="table-fixed">
                      <TableHeader>
                        <TableRow>
                          <TableHead class="w-[9%] whitespace-normal">部件</TableHead>
                          <TableHead class="w-[13%] whitespace-normal">效率来源</TableHead>
                          <TableHead class="w-[12%] whitespace-normal">覆盖采样</TableHead>
                          <TableHead class="w-[13%] whitespace-normal">点覆盖率</TableHead>
                          <TableHead class="w-[38%] whitespace-normal">坐标与 MAP 范围</TableHead>
                          <TableHead class="w-[15%] whitespace-normal text-right">能量覆盖率</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        <TableRow
                          v-for="item in powertrainEvaluation.component_coverage"
                          :key="item.component"
                        >
                          <TableCell class="font-medium">{{ item.component }}</TableCell>
                          <TableCell>{{ item.source }}</TableCell>
                          <TableCell>{{ item.covered_sample_count }}</TableCell>
                          <TableCell>{{ item.sample_coverage_pct.toFixed(1) }}%</TableCell>
                          <TableCell class="break-words whitespace-normal text-muted-foreground">
                            {{ mapCoverageRange(item.component, item.source) }}
                          </TableCell>
                          <TableCell class="whitespace-normal text-right">
                            {{ item.energy_coverage_pct.toFixed(1) }}%
                          </TableCell>
                        </TableRow>
                      </TableBody>
                    </Table>
                  </CardContent>
                </Card>
              </div>

              <Card>
                <CardHeader>
                  <CardTitle>未完整覆盖的主要工况点</CardTitle>
                  <CardDescription>
                    最多列出 20 个点，按轮边机械能从高到低排序，并标明缺失部件。
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <Alert v-if="powertrainEvaluation.out_of_map_points.length === 0">
                    <CheckCircle2Icon />
                    <AlertTitle>没有未覆盖点</AlertTitle>
                    <AlertDescription>三部分效率数据完整覆盖当前牵引需求。</AlertDescription>
                  </Alert>
                  <Table v-else>
                    <TableHeader>
                      <TableRow>
                        <TableHead>时间</TableHead>
                        <TableHead>车速</TableHead>
                        <TableHead>电机转速</TableHead>
                        <TableHead>电机转矩</TableHead>
                        <TableHead>缺失部件</TableHead>
                        <TableHead>原因</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      <TableRow
                        v-for="point in powertrainEvaluation.out_of_map_points"
                        :key="`${point.time_s}-${point.missing_components.join('-')}`"
                      >
                        <TableCell>{{ point.time_s.toFixed(0) }} s</TableCell>
                        <TableCell>{{ point.speed_kmh.toFixed(1) }} km/h</TableCell>
                        <TableCell>{{ point.motor_speed_rpm.toFixed(0) }} rpm</TableCell>
                        <TableCell>{{ point.motor_torque_nm.toFixed(2) }} N·m</TableCell>
                        <TableCell>{{ point.missing_components.join('、') }}</TableCell>
                        <TableCell>{{ point.reason }}</TableCell>
                      </TableRow>
                    </TableBody>
                  </Table>
                </CardContent>
                <CardFooter class="flex flex-col items-start gap-3 text-sm text-muted-foreground">
                  <Separator />
                  <p>
                    综合效率 = 轮边机械能 ÷ 直流侧输入能量；三部分损失之和等于二者之差。
                    当前结果是牵引能量链评价，不能直接作为整车电池电耗或续航结果。
                  </p>
                </CardFooter>
              </Card>
            </div>
          </section>
        </section>

        <RatioOptimizationView
          v-show="activeStage === 'ratio'"
          :cycle="cycle"
          :vehicle="vehicle"
          :motor-map="motorMap"
          @apply-ratio="applyOptimizedRatio"
          @go-to-stage="activeStage = $event"
        />
      </div>
    </SidebarInset>
  </SidebarProvider>
</template>
