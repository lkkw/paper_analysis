<script setup lang="ts">
import { computed, defineAsyncComponent, reactive, ref, watch } from 'vue'
import {
  AlertTriangleIcon,
  CheckCircle2Icon,
  GaugeIcon,
  SearchIcon,
  SlidersHorizontalIcon,
} from '@lucide/vue'

import { runRatioOptimization } from '@/api/client'
import { useAnalysisStore } from '@/composables/useAnalysisStore'
import {
  Alert,
  AlertAction,
  AlertDescription,
  AlertTitle,
} from '@/components/ui/alert'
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
  FieldError,
  FieldGroup,
  FieldLabel,
} from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Spinner } from '@/components/ui/spinner'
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
  MotorMapSummary,
  RatioOptimizationResponse,
  RatioOptimizationSettings,
  VehicleParameters,
} from '@/types/analysis'

const RatioEfficiencyChart = defineAsyncComponent(
  () => import('@/components/charts/RatioEfficiencyChart.vue'),
)

const props = defineProps<{
  cycle: CycleSummary | null
  vehicle: VehicleParameters
  motorMap: MotorMapSummary | null
}>()

const emit = defineEmits<{
  applyRatio: [ratio: number]
  goToStage: [stage: 'demand' | 'motor']
}>()

const { backendReady, validVehicleParameters } = useAnalysisStore()

const settings = reactive<RatioOptimizationSettings>({
  min_ratio: 5,
  max_ratio: 12,
  ratio_step: 0.1,
  min_energy_coverage_pct: 100,
  max_motor_speed_rpm: 1,
  max_motor_torque_nm: 1,
})
const result = ref<RatioOptimizationResponse | null>(null)
const optimizing = ref(false)
const errorMessage = ref('')
const showAllCandidates = ref(false)
let optimizationRequestId = 0

const candidateCount = computed(() => {
  if (
    !Number.isFinite(settings.min_ratio)
    || !Number.isFinite(settings.max_ratio)
    || !Number.isFinite(settings.ratio_step)
    || settings.ratio_step <= 0
    || settings.max_ratio < settings.min_ratio
  ) {
    return 0
  }
  return Math.floor(
    (settings.max_ratio - settings.min_ratio) / settings.ratio_step + 1e-9,
  ) + 1
})

const fieldErrors = computed<Partial<Record<keyof RatioOptimizationSettings, string>>>(() => {
  const errors: Partial<Record<keyof RatioOptimizationSettings, string>> = {}
  if (!Number.isFinite(settings.min_ratio) || settings.min_ratio <= 0 || settings.min_ratio > 100) {
    errors.min_ratio = '最小减速比必须大于 0 且不超过 100。'
  }
  if (!Number.isFinite(settings.max_ratio) || settings.max_ratio <= 0 || settings.max_ratio > 100) {
    errors.max_ratio = '最大减速比必须大于 0 且不超过 100。'
  } else if (settings.max_ratio < settings.min_ratio) {
    errors.max_ratio = '最大减速比不能小于最小减速比。'
  }
  if (!Number.isFinite(settings.ratio_step) || settings.ratio_step <= 0 || settings.ratio_step > 10) {
    errors.ratio_step = '扫描步长必须大于 0 且不超过 10。'
  } else if (candidateCount.value > 201) {
    errors.ratio_step = '候选数量不能超过 201 个，请增大步长或缩小范围。'
  }
  if (
    !Number.isFinite(settings.min_energy_coverage_pct)
    || settings.min_energy_coverage_pct < 0
    || settings.min_energy_coverage_pct > 100
  ) {
    errors.min_energy_coverage_pct = '最低 MAP 能量覆盖率必须处于 0～100%。'
  }
  if (
    !Number.isFinite(settings.max_motor_speed_rpm)
    || settings.max_motor_speed_rpm <= 0
    || settings.max_motor_speed_rpm > 200_000
  ) {
    errors.max_motor_speed_rpm = '电机最高允许转速必须大于 0 且不超过 200000 rpm。'
  }
  if (
    !Number.isFinite(settings.max_motor_torque_nm)
    || settings.max_motor_torque_nm <= 0
    || settings.max_motor_torque_nm > 100_000
  ) {
    errors.max_motor_torque_nm = '电机峰值允许转矩必须大于 0 且不超过 100000 N·m。'
  }
  return errors
})

const settingsError = computed(() => {
  return Object.values(fieldErrors.value)[0] ?? ''
})

const ready = computed(() =>
  Boolean(
    props.cycle
    && props.motorMap
    && !settingsError.value
    && validVehicleParameters.value
    && backendReady.value,
  ),
)
const recommended = computed(
  () => result.value?.candidates.find((candidate) => candidate.rank === 1) ?? null,
)
const visibleCandidates = computed(() => {
  const candidates = result.value?.candidates ?? []
  return showAllCandidates.value ? candidates : candidates.slice(0, 10)
})
const inputEnergySavingPct = computed(() => {
  const baselineEnergy = result.value?.baseline.covered_input_energy_kwh ?? 0
  const recommendedEnergy = recommended.value?.covered_input_energy_kwh ?? 0
  if (
    !result.value?.baseline.feasible
    || !recommended.value
    || baselineEnergy <= 0
    || result.value.baseline.energy_coverage_pct < 99.999
    || recommended.value.energy_coverage_pct < 99.999
  ) {
    return null
  }
  return (baselineEnergy - recommendedEnergy) / baselineEnergy * 100
})

function readableError(error: unknown): string {
  return error instanceof Error ? error.message : '减速比扫描失败，请检查后端服务。'
}

async function optimize() {
  if (!ready.value || !props.cycle || !props.motorMap) return
  const cycle = props.cycle
  const motorMap = props.motorMap
  const vehicle = { ...props.vehicle }
  const vehicleSignature = JSON.stringify(vehicle)
  const optimizationSettings = { ...settings }
  const settingsSignature = JSON.stringify(optimizationSettings)
  const requestId = ++optimizationRequestId
  optimizing.value = true
  errorMessage.value = ''
  showAllCandidates.value = false
  try {
    const optimization = await runRatioOptimization(
      cycle.points,
      vehicle,
      motorMap,
      optimizationSettings,
    )
    if (
      requestId !== optimizationRequestId
      || props.cycle !== cycle
      || props.motorMap !== motorMap
      || JSON.stringify(props.vehicle) !== vehicleSignature
      || JSON.stringify(settings) !== settingsSignature
    ) return
    result.value = optimization
  } catch (error) {
    if (
      requestId !== optimizationRequestId
      || props.cycle !== cycle
      || props.motorMap !== motorMap
      || JSON.stringify(props.vehicle) !== vehicleSignature
      || JSON.stringify(settings) !== settingsSignature
    ) return
    result.value = null
    errorMessage.value = readableError(error)
  } finally {
    if (requestId === optimizationRequestId) {
      optimizing.value = false
    }
  }
}

function invalidateOptimization() {
  optimizationRequestId += 1
  optimizing.value = false
  result.value = null
  errorMessage.value = ''
  showAllCandidates.value = false
}

watch(
  () => props.motorMap,
  (motorMap) => {
    invalidateOptimization()
    if (!motorMap) return
    settings.max_motor_speed_rpm = motorMap.speed_axis_rpm.at(-1) ?? 1
    settings.max_motor_torque_nm = motorMap.torque_axis_nm.at(-1) ?? 1
  },
  { immediate: true },
)

watch(
  [
    () => props.cycle,
    () => ({ ...props.vehicle }),
  ],
  () => {
    invalidateOptimization()
  },
)

watch(
  settings,
  () => {
    invalidateOptimization()
  },
  { deep: true },
)
</script>

<template>
  <section class="flex flex-col gap-6">
    <Alert>
      <GaugeIcon />
      <AlertTitle>固定 MAP 的减速比匹配</AlertTitle>
      <AlertDescription>
        固定当前工况、整车参数和用户上传的电机 MAP，只改变减速比并重新计算全部运行点。
        本页不会移动或生成电机 MAP 高效区。
      </AlertDescription>
    </Alert>

    <div class="grid items-stretch gap-6 xl:grid-cols-[0.85fr_1.15fr]">
      <Card>
        <CardHeader>
          <CardTitle class="flex items-center gap-2">
            <SlidersHorizontalIcon />
            扫描范围
          </CardTitle>
          <CardDescription>
            最多扫描 201 个候选值。转速和转矩约束默认取当前 MAP 坐标上限。
          </CardDescription>
        </CardHeader>
        <CardContent>
          <FieldGroup class="grid gap-4 sm:grid-cols-2">
            <Field
              :data-invalid="fieldErrors.min_ratio ? true : undefined"
              :data-disabled="optimizing || !backendReady ? true : undefined"
            >
              <FieldLabel for="ratio-min">最小减速比</FieldLabel>
              <Input
                id="ratio-min"
                v-model.number="settings.min_ratio"
                type="number"
                min="0.1"
                max="100"
                step="0.1"
                :disabled="optimizing || !backendReady"
                :aria-invalid="fieldErrors.min_ratio ? true : undefined"
              />
              <FieldError v-if="fieldErrors.min_ratio">{{ fieldErrors.min_ratio }}</FieldError>
            </Field>
            <Field
              :data-invalid="fieldErrors.max_ratio ? true : undefined"
              :data-disabled="optimizing || !backendReady ? true : undefined"
            >
              <FieldLabel for="ratio-max">最大减速比</FieldLabel>
              <Input
                id="ratio-max"
                v-model.number="settings.max_ratio"
                type="number"
                min="0.1"
                max="100"
                step="0.1"
                :disabled="optimizing || !backendReady"
                :aria-invalid="fieldErrors.max_ratio ? true : undefined"
              />
              <FieldError v-if="fieldErrors.max_ratio">{{ fieldErrors.max_ratio }}</FieldError>
            </Field>
            <Field
              :data-invalid="fieldErrors.ratio_step ? true : undefined"
              :data-disabled="optimizing || !backendReady ? true : undefined"
            >
              <FieldLabel for="ratio-step">扫描步长</FieldLabel>
              <Input
                id="ratio-step"
                v-model.number="settings.ratio_step"
                type="number"
                min="0.001"
                max="10"
                step="0.01"
                :disabled="optimizing || !backendReady"
                :aria-invalid="fieldErrors.ratio_step ? true : undefined"
              />
              <FieldDescription>当前共 {{ candidateCount }} 个候选值。</FieldDescription>
              <FieldError v-if="fieldErrors.ratio_step">{{ fieldErrors.ratio_step }}</FieldError>
            </Field>
            <Field
              :data-invalid="fieldErrors.min_energy_coverage_pct ? true : undefined"
              :data-disabled="optimizing || !backendReady ? true : undefined"
            >
              <FieldLabel for="minimum-coverage">最低 MAP 能量覆盖率 (%)</FieldLabel>
              <Input
                id="minimum-coverage"
                v-model.number="settings.min_energy_coverage_pct"
                type="number"
                min="0"
                max="100"
                step="0.1"
                :disabled="optimizing || !backendReady"
                :aria-invalid="fieldErrors.min_energy_coverage_pct ? true : undefined"
              />
              <FieldError v-if="fieldErrors.min_energy_coverage_pct">{{ fieldErrors.min_energy_coverage_pct }}</FieldError>
            </Field>
            <Field
              :data-invalid="fieldErrors.max_motor_speed_rpm ? true : undefined"
              :data-disabled="optimizing || !backendReady ? true : undefined"
            >
              <FieldLabel for="maximum-motor-speed">电机最高允许转速 (rpm)</FieldLabel>
              <Input
                id="maximum-motor-speed"
                v-model.number="settings.max_motor_speed_rpm"
                type="number"
                min="1"
                max="200000"
                step="100"
                :disabled="optimizing || !backendReady"
                :aria-invalid="fieldErrors.max_motor_speed_rpm ? true : undefined"
              />
              <FieldError v-if="fieldErrors.max_motor_speed_rpm">{{ fieldErrors.max_motor_speed_rpm }}</FieldError>
            </Field>
            <Field
              :data-invalid="fieldErrors.max_motor_torque_nm ? true : undefined"
              :data-disabled="optimizing || !backendReady ? true : undefined"
            >
              <FieldLabel for="maximum-motor-torque">电机峰值允许转矩 (N·m)</FieldLabel>
              <Input
                id="maximum-motor-torque"
                v-model.number="settings.max_motor_torque_nm"
                type="number"
                min="0.1"
                max="100000"
                step="1"
                :disabled="optimizing || !backendReady"
                :aria-invalid="fieldErrors.max_motor_torque_nm ? true : undefined"
              />
              <FieldError v-if="fieldErrors.max_motor_torque_nm">{{ fieldErrors.max_motor_torque_nm }}</FieldError>
            </Field>
          </FieldGroup>
        </CardContent>
        <CardFooter class="mt-auto flex flex-col items-stretch gap-3">
          <Alert v-if="settingsError" variant="destructive">
            <AlertTriangleIcon />
            <AlertTitle>扫描设置无效</AlertTitle>
            <AlertDescription>{{ settingsError }}</AlertDescription>
          </Alert>
          <Button
            :disabled="!ready || optimizing"
            @click="optimize"
          >
            <Spinner v-if="optimizing" data-icon="inline-start" />
            <SearchIcon v-else data-icon="inline-start" />
            {{ optimizing ? '正在扫描候选减速比' : '开始减速比寻优' }}
          </Button>
        </CardFooter>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>当前固定条件</CardTitle>
          <CardDescription>
            扫描期间除减速比外，其余整车参数、工况和 MAP 均保持不变。
          </CardDescription>
        </CardHeader>
        <CardContent class="flex flex-col gap-4">
          <div class="flex items-start justify-between gap-4 rounded-lg border p-4">
            <div class="flex flex-col gap-1">
              <p class="font-medium">工况文件</p>
              <p class="text-sm text-muted-foreground">
                {{ cycle ? `${cycle.file_name} · ${cycle.sample_count} 个采样点` : '尚未上传有效工况' }}
              </p>
            </div>
            <Badge :variant="cycle ? 'secondary' : 'outline'">
              {{ cycle ? '已固定' : '缺少' }}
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
              {{ motorMap ? '已固定' : '缺少' }}
            </Badge>
          </div>

          <div class="grid gap-3 sm:grid-cols-2">
            <div class="rounded-lg border p-4">
              <p class="text-sm text-muted-foreground">当前基准减速比</p>
              <p class="mt-1 text-2xl font-semibold">{{ vehicle.gear_ratio.toFixed(3) }}</p>
            </div>
            <div class="rounded-lg border p-4">
              <p class="text-sm text-muted-foreground">整车质量</p>
              <p class="mt-1 text-2xl font-semibold">{{ vehicle.mass_kg.toFixed(0) }} kg</p>
            </div>
          </div>
        </CardContent>
        <CardFooter class="mt-auto flex flex-wrap gap-3">
          <Button
            v-if="!cycle"
            variant="outline"
            @click="emit('goToStage', 'demand')"
          >
            前往上传工况
          </Button>
          <Button
            v-if="!motorMap"
            variant="outline"
            @click="emit('goToStage', 'motor')"
          >
            前往上传电机 MAP
          </Button>
        </CardFooter>
      </Card>
    </div>

    <Alert v-if="errorMessage" variant="destructive">
      <AlertTriangleIcon />
      <AlertTitle>寻优未完成</AlertTitle>
      <AlertDescription>{{ errorMessage }}</AlertDescription>
    </Alert>

    <Empty v-if="!result" class="border bg-background py-16">
      <EmptyHeader class="max-w-lg">
        <EmptyMedia variant="icon">
          <GaugeIcon />
        </EmptyMedia>
        <EmptyTitle class="text-xl">等待减速比扫描</EmptyTitle>
        <EmptyDescription class="mt-2 text-wrap text-base">
          工况和电机 MAP 就绪后，设置扫描范围与性能约束，系统将重新计算每个候选速比并生成排名。
        </EmptyDescription>
      </EmptyHeader>
      <EmptyContent class="flex-row flex-wrap justify-center gap-3 mt-4">
        <Badge :variant="cycle ? 'secondary' : 'outline'">
          工况：{{ cycle ? '已就绪' : '未就绪' }}
        </Badge>
        <Badge :variant="motorMap ? 'secondary' : 'outline'">
          电机 MAP：{{ motorMap ? '已就绪' : '未就绪' }}
        </Badge>
      </EmptyContent>
    </Empty>

    <div v-else class="flex flex-col gap-6">
      <div class="flex flex-col gap-2">
        <p class="text-sm font-medium text-primary">扫描完成</p>
        <h2 class="text-2xl font-semibold tracking-tight">减速比候选排名</h2>
        <p class="text-sm text-muted-foreground">{{ result.scope }}</p>
      </div>

      <Alert v-if="recommended" class="has-data-[slot=alert-action]:pr-2.5">
        <CheckCircle2Icon />
        <AlertTitle>推荐减速比 {{ recommended.gear_ratio.toFixed(3) }}</AlertTitle>
        <AlertDescription>
          {{ result.feasible_candidate_count }} / {{ result.candidate_count }} 个候选满足全部约束。
          推荐值在合格候选中优先保证 MAP 能量覆盖率，再比较输入能量；应用后需要重新计算第一阶段及下游结果。
        </AlertDescription>
        <AlertAction class="static col-span-full mt-2 justify-self-start">
          <Button size="sm" :disabled="optimizing" @click="emit('applyRatio', recommended.gear_ratio)">
            <CheckCircle2Icon data-icon="inline-start" />
            应用推荐值
          </Button>
        </AlertAction>
      </Alert>
      <Alert v-else variant="destructive">
        <AlertTriangleIcon />
        <AlertTitle>没有候选值满足全部约束</AlertTitle>
        <AlertDescription>
          请查看候选表中的未通过原因，调整扫描范围或核对 MAP、转速和转矩约束。
        </AlertDescription>
      </Alert>

      <div v-if="recommended" class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card>
          <CardHeader>
            <CardDescription>推荐减速比</CardDescription>
            <CardTitle class="text-3xl">{{ recommended.gear_ratio.toFixed(3) }}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader>
            <CardDescription>已覆盖输入能量</CardDescription>
            <CardTitle class="text-3xl">
              {{ recommended.covered_input_energy_kwh.toFixed(4) }}
              <span class="text-sm font-normal text-muted-foreground">kWh</span>
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader>
            <CardDescription>能量加权平均效率</CardDescription>
            <CardTitle class="text-3xl">
              {{ recommended.average_efficiency === null ? '—' : `${(recommended.average_efficiency * 100).toFixed(2)}%` }}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader>
            <CardDescription>相对基准输入能量</CardDescription>
            <CardTitle class="text-3xl">
              {{ inputEnergySavingPct === null ? '—' : `${inputEnergySavingPct.toFixed(2)}%` }}
            </CardTitle>
          </CardHeader>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>减速比—效率曲线</CardTitle>
          <CardDescription>
            曲线展示效率随减速比的变化；蓝点为合格候选，红点为未通过约束的候选。
          </CardDescription>
        </CardHeader>
        <CardContent>
          <RatioEfficiencyChart
            :candidates="result.candidates"
            :baseline-ratio="result.baseline_ratio"
            :recommended-ratio="result.recommended_ratio"
          />
        </CardContent>
        <CardFooter>
          <p class="text-sm text-muted-foreground">
            平均效率仅基于已覆盖的牵引能量计算；未满足 MAP 覆盖率的候选可用于观察趋势，但不能与完整覆盖结果等同看待。
          </p>
        </CardFooter>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>全部候选结果</CardTitle>
          <CardDescription>
            不满足覆盖率、峰值转速或峰值转矩约束的候选不参与排名，但保留在表中供诊断。
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>排名</TableHead>
                <TableHead>减速比</TableHead>
                <TableHead>状态</TableHead>
                <TableHead>输入能量</TableHead>
                <TableHead>平均效率</TableHead>
                <TableHead>能量覆盖率</TableHead>
                <TableHead>高效区能量占比</TableHead>
                <TableHead>峰值转速</TableHead>
                <TableHead>峰值转矩</TableHead>
                <TableHead>约束说明</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              <TableRow
                v-for="candidate in visibleCandidates"
                :key="candidate.gear_ratio"
              >
                <TableCell>{{ candidate.rank ?? '—' }}</TableCell>
                <TableCell class="font-medium">{{ candidate.gear_ratio.toFixed(3) }}</TableCell>
                <TableCell>
                  <Badge :variant="candidate.feasible ? 'secondary' : 'destructive'">
                    {{ candidate.feasible ? '合格' : '未通过' }}
                  </Badge>
                </TableCell>
                <TableCell>{{ candidate.covered_input_energy_kwh.toFixed(4) }} kWh</TableCell>
                <TableCell>
                  {{ candidate.average_efficiency === null ? '—' : `${(candidate.average_efficiency * 100).toFixed(2)}%` }}
                </TableCell>
                <TableCell>{{ candidate.energy_coverage_pct.toFixed(2) }}%</TableCell>
                <TableCell>{{ candidate.high_efficiency_energy_share_pct.toFixed(2) }}%</TableCell>
                <TableCell>{{ candidate.peak_motor_speed_rpm.toFixed(0) }} rpm</TableCell>
                <TableCell>{{ candidate.peak_motor_torque_nm.toFixed(1) }} N·m</TableCell>
                <TableCell class="min-w-64 text-muted-foreground">
                  {{ candidate.violations.length ? candidate.violations.join('；') : '满足全部约束' }}
                </TableCell>
              </TableRow>
            </TableBody>
          </Table>
        </CardContent>
        <CardFooter class="flex flex-wrap items-center justify-between gap-3">
          <p class="text-sm text-muted-foreground">
            已显示 {{ visibleCandidates.length }} / {{ result.candidates.length }} 条候选结果。
          </p>
          <Button
            v-if="result.candidates.length > 10"
            variant="outline"
            size="sm"
            @click="showAllCandidates = !showAllCandidates"
          >
            {{ showAllCandidates ? '收起至前 10 条' : `查看全部 ${result.candidates.length} 条` }}
          </Button>
        </CardFooter>
      </Card>
    </div>
  </section>
</template>
