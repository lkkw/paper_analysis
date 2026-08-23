import { computed, reactive, ref, shallowRef, watch } from 'vue'
import { checkBackendService } from '@/api/client'
import type { AnalysisStage } from '@/components/AppSidebar.vue'
import {
  isValidReducerEfficiency,
  validateVehicleParameters,
} from '@/lib/validation'
import type {
  CycleSummary,
  DemandAnalysisResponse,
  MotorEvaluationResponse,
  MotorMapSummary,
  PowertrainEvaluationResponse,
  VehicleParameters,
} from '@/types/analysis'

// ── Stage navigation ──
const activeStage = ref<AnalysisStage>('demand')

// ── Stage 1: Cycle + Demand ──
const selectedFile = ref<File | null>(null)
const cycle = shallowRef<CycleSummary | null>(null)
const result = shallowRef<DemandAnalysisResponse | null>(null)
const uploading = ref(false)
const analyzing = ref(false)

// ── Stage 2: Motor MAP ──
const selectedMotorMapFile = ref<File | null>(null)
const motorMap = shallowRef<MotorMapSummary | null>(null)
const motorEvaluation = shallowRef<MotorEvaluationResponse | null>(null)
const mapUploading = ref(false)
const mapEvaluating = ref(false)

// ── Stage 3A: Controller + Reducer + Powertrain ──
const selectedControllerMapFile = ref<File | null>(null)
const controllerMap = shallowRef<MotorMapSummary | null>(null)
const controllerMapUploading = ref(false)
const selectedReducerMapFile = ref<File | null>(null)
const reducerInputKey = ref(0)
const reducerMap = shallowRef<MotorMapSummary | null>(null)
const reducerMapUploading = ref(false)
const powertrainReducerEfficiency = ref(0.97)
const powertrainEvaluation = shallowRef<PowertrainEvaluationResponse | null>(null)
const powertrainEvaluating = ref(false)

// ── Shared ──
const errorMessage = ref('')
const errorStage = ref<AnalysisStage | null>(null)
const backendStatus = ref<'idle' | 'checking' | 'ready' | 'error'>('idle')
const backendMessage = ref('')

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

// ── Computed ──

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

const vehicleErrors = computed(() => validateVehicleParameters(vehicle))
const validVehicleParameters = computed(
  () => Object.keys(vehicleErrors.value).length === 0,
)
const validPowertrainReducerEfficiency = computed(() =>
  isValidReducerEfficiency(powertrainReducerEfficiency.value),
)
const backendReady = computed(() => backendStatus.value === 'ready')
const visibleErrorMessage = computed(() =>
  errorStage.value === activeStage.value ? errorMessage.value : '',
)

// ── Utility functions ──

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

function setError(stage: AnalysisStage, message: string) {
  errorStage.value = stage
  errorMessage.value = message
}

function clearError(stage?: AnalysisStage) {
  if (stage && errorStage.value !== stage) return
  errorStage.value = null
  errorMessage.value = ''
}

let backendCheckPromise: Promise<void> | null = null

async function initializeBackend(force = false) {
  if (backendStatus.value === 'ready' && !force) return
  if (backendCheckPromise && !force) return await backendCheckPromise

  backendStatus.value = 'checking'
  backendMessage.value = ''
  backendCheckPromise = (async () => {
    try {
      await checkBackendService()
      backendStatus.value = 'ready'
    } catch (error) {
      backendStatus.value = 'error'
      backendMessage.value = readableError(error)
    } finally {
      backendCheckPromise = null
    }
  })()
  return await backendCheckPromise
}

function clearDemandResults() {
  result.value = null
  motorEvaluation.value = null
  powertrainEvaluation.value = null
}

function applyOptimizedRatio(ratio: number) {
  vehicle.gear_ratio = ratio
  activeStage.value = 'demand'
}

// ── Watchers ──

let _watchersInitialized = false

/**
 * Singleton composable that holds all application state.
 * Every consumer shares the same reactive references.
 */
export function useAnalysisStore() {
  // Register watchers once during the first component setup
  if (!_watchersInitialized) {
    _watchersInitialized = true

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

    watch(activeStage, () => {
      clearError()
    })
  }

  return {
    // navigation
    activeStage,
    // stage 1
    selectedFile,
    cycle,
    result,
    uploading,
    analyzing,
    vehicle,
    // stage 2
    selectedMotorMapFile,
    motorMap,
    motorEvaluation,
    mapUploading,
    mapEvaluating,
    // stage 3A
    selectedControllerMapFile,
    controllerMap,
    controllerMapUploading,
    selectedReducerMapFile,
    reducerInputKey,
    reducerMap,
    reducerMapUploading,
    powertrainReducerEfficiency,
    powertrainEvaluation,
    powertrainEvaluating,
    // shared
    errorMessage,
    backendStatus,
    backendMessage,
    // computed
    currentStageMeta,
    summaryCards,
    motorSummaryCards,
    powertrainSummaryCards,
    validPowertrainReducerEfficiency,
    vehicleErrors,
    validVehicleParameters,
    backendReady,
    visibleErrorMessage,
    // functions
    mapCoverageRange,
    readableError,
    setError,
    clearError,
    initializeBackend,
    clearDemandResults,
    applyOptimizedRatio,
  }
}
