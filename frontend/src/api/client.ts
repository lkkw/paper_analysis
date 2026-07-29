import { createAlova } from 'alova'
import adapterFetch from 'alova/fetch'

import type {
  CycleSummary,
  DemandAnalysisResponse,
  DemandPoint,
  MotorEvaluationResponse,
  MotorMapData,
  MotorMapSummary,
  PowertrainEvaluationResponse,
  RatioOptimizationResponse,
  RatioOptimizationSettings,
  VehicleParameters,
} from '@/types/analysis'

interface ErrorPayload {
  detail?: string | Array<{ msg?: string }>
}

const alova = createAlova({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? '/api',
  requestAdapter: adapterFetch(),
  timeout: 30_000,
  cacheFor: null,
  responded: {
    onSuccess: async (response) => {
      const payload = (await response.json()) as unknown
      if (!response.ok) {
        const errorPayload = payload as ErrorPayload
        const detail = Array.isArray(errorPayload.detail)
          ? errorPayload.detail.map((item) => item.msg).filter(Boolean).join('；')
          : errorPayload.detail
        throw new Error(detail || `请求失败（HTTP ${response.status}）`)
      }
      return payload
    },
  },
})

export async function parseCycleFile(file: File): Promise<CycleSummary> {
  const formData = new FormData()
  formData.append('file', file)
  return await alova.Post<CycleSummary>('/cycles/parse', formData, {
    headers: {
      'Content-Type': undefined,
    },
  })
}

export async function runDemandAnalysis(
  cyclePoints: CycleSummary['points'],
  vehicle: VehicleParameters,
): Promise<DemandAnalysisResponse> {
  return await alova.Post<DemandAnalysisResponse>('/demand-analysis', {
    cycle_points: cyclePoints,
    vehicle,
  })
}

export async function parseMotorMapFile(file: File): Promise<MotorMapSummary> {
  const formData = new FormData()
  formData.append('file', file)
  return await alova.Post<MotorMapSummary>('/motor-maps/parse', formData, {
    headers: {
      'Content-Type': undefined,
    },
  })
}

async function parseComponentMapFile(
  file: File,
  endpoint: '/controller-maps/parse' | '/reducer-maps/parse',
): Promise<MotorMapSummary> {
  const formData = new FormData()
  formData.append('file', file)
  return await alova.Post<MotorMapSummary>(endpoint, formData, {
    headers: {
      'Content-Type': undefined,
    },
  })
}

export async function parseControllerMapFile(
  file: File,
): Promise<MotorMapSummary> {
  return await parseComponentMapFile(file, '/controller-maps/parse')
}

export async function parseReducerMapFile(
  file: File,
): Promise<MotorMapSummary> {
  return await parseComponentMapFile(file, '/reducer-maps/parse')
}

export async function runMotorEvaluation(
  demandPoints: DemandPoint[],
  motorMap: MotorMapData,
): Promise<MotorEvaluationResponse> {
  return await alova.Post<MotorEvaluationResponse>('/motor-evaluations', {
    demand_points: demandPoints,
    motor_map: motorMap,
  })
}

export async function runRatioOptimization(
  cyclePoints: CycleSummary['points'],
  vehicle: VehicleParameters,
  motorMap: MotorMapData,
  settings: RatioOptimizationSettings,
): Promise<RatioOptimizationResponse> {
  return await alova.Post<RatioOptimizationResponse>('/ratio-optimizations', {
    cycle_points: cyclePoints,
    vehicle,
    motor_map: motorMap,
    ...settings,
  })
}

export async function runPowertrainEvaluation(
  demandPoints: DemandPoint[],
  motorMap: MotorMapData,
  controllerMap: MotorMapData,
  gearRatio: number,
  baselineReducerEfficiency: number,
  reducerEfficiency: number,
  reducerMap: MotorMapData | null,
): Promise<PowertrainEvaluationResponse> {
  return await alova.Post<PowertrainEvaluationResponse>(
    '/powertrain-evaluations',
    {
      demand_points: demandPoints,
      motor_map: motorMap,
      controller_map: controllerMap,
      gear_ratio: gearRatio,
      baseline_reducer_efficiency: baselineReducerEfficiency,
      reducer_efficiency: reducerEfficiency,
      reducer_map: reducerMap,
    },
  )
}
