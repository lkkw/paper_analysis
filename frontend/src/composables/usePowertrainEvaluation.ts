import {
  parseControllerMapFile,
  parseMotorMapFile,
  parseReducerMapFile,
  runMotorEvaluation,
  runPowertrainEvaluation,
} from '@/api/client'
import { useAnalysisStore } from '@/composables/useAnalysisStore'

let motorMapUploadRequestId = 0
let motorEvaluationRequestId = 0
let controllerMapUploadRequestId = 0
let reducerMapUploadRequestId = 0
let powertrainEvaluationRequestId = 0

/**
 * Stage 2 + Stage 3A operations: MAP uploads and evaluations.
 */
export function usePowertrainEvaluation() {
  const store = useAnalysisStore()

  // ── Motor MAP (Stage 2) ──

  function onMotorMapFileChange(event: Event) {
    motorMapUploadRequestId += 1
    motorEvaluationRequestId += 1
    powertrainEvaluationRequestId += 1
    store.mapUploading.value = false
    store.mapEvaluating.value = false
    store.powertrainEvaluating.value = false
    const input = event.target as HTMLInputElement
    store.selectedMotorMapFile.value = input.files?.[0] ?? null
    store.motorMap.value = null
    store.motorEvaluation.value = null
    store.powertrainEvaluation.value = null
    store.clearError('motor')
  }

  async function uploadMotorMap() {
    if (!store.selectedMotorMapFile.value) return
    const selectedFile = store.selectedMotorMapFile.value
    const requestId = ++motorMapUploadRequestId
    store.mapUploading.value = true
    store.clearError('motor')
    try {
      const motorMap = await parseMotorMapFile(selectedFile)
      if (
        requestId !== motorMapUploadRequestId
        || store.selectedMotorMapFile.value !== selectedFile
      ) return
      store.motorMap.value = motorMap
      store.motorEvaluation.value = null
      store.powertrainEvaluation.value = null
    } catch (error) {
      if (
        requestId !== motorMapUploadRequestId
        || store.selectedMotorMapFile.value !== selectedFile
      ) return
      store.motorMap.value = null
      if (store.activeStage.value === 'motor') {
        store.setError('motor', store.readableError(error))
      }
    } finally {
      if (requestId === motorMapUploadRequestId) {
        store.mapUploading.value = false
      }
    }
  }

  async function evaluateMotor() {
    if (!store.result.value || !store.motorMap.value) return
    const demandResult = store.result.value
    const motorMap = store.motorMap.value
    const requestId = ++motorEvaluationRequestId
    store.mapEvaluating.value = true
    store.clearError('motor')
    try {
      const evaluation = await runMotorEvaluation(demandResult.points, motorMap)
      if (
        requestId !== motorEvaluationRequestId
        || store.result.value !== demandResult
        || store.motorMap.value !== motorMap
      ) return
      store.motorEvaluation.value = evaluation
      requestAnimationFrame(() => {
        document.querySelector('#motor-evaluation-results')?.scrollIntoView({
          behavior: 'smooth',
          block: 'start',
        })
      })
    } catch (error) {
      if (
        requestId !== motorEvaluationRequestId
        || store.result.value !== demandResult
        || store.motorMap.value !== motorMap
      ) return
      store.motorEvaluation.value = null
      if (store.activeStage.value === 'motor') {
        store.setError('motor', store.readableError(error))
      }
    } finally {
      if (requestId === motorEvaluationRequestId) {
        store.mapEvaluating.value = false
      }
    }
  }

  // ── Controller MAP (Stage 3A) ──

  function onControllerMapFileChange(event: Event) {
    controllerMapUploadRequestId += 1
    powertrainEvaluationRequestId += 1
    store.controllerMapUploading.value = false
    store.powertrainEvaluating.value = false
    const input = event.target as HTMLInputElement
    store.selectedControllerMapFile.value = input.files?.[0] ?? null
    store.controllerMap.value = null
    store.powertrainEvaluation.value = null
    store.clearError('powertrain')
  }

  async function uploadControllerMap() {
    if (!store.selectedControllerMapFile.value) return
    const selectedFile = store.selectedControllerMapFile.value
    const requestId = ++controllerMapUploadRequestId
    store.controllerMapUploading.value = true
    store.clearError('powertrain')
    try {
      const controllerMap = await parseControllerMapFile(selectedFile)
      if (
        requestId !== controllerMapUploadRequestId
        || store.selectedControllerMapFile.value !== selectedFile
      ) return
      store.controllerMap.value = controllerMap
      store.powertrainEvaluation.value = null
    } catch (error) {
      if (
        requestId !== controllerMapUploadRequestId
        || store.selectedControllerMapFile.value !== selectedFile
      ) return
      store.controllerMap.value = null
      if (store.activeStage.value === 'powertrain') {
        store.setError('powertrain', store.readableError(error))
      }
    } finally {
      if (requestId === controllerMapUploadRequestId) {
        store.controllerMapUploading.value = false
      }
    }
  }

  // ── Reducer MAP (Stage 3A) ──

  function onReducerMapFileChange(event: Event) {
    reducerMapUploadRequestId += 1
    powertrainEvaluationRequestId += 1
    store.reducerMapUploading.value = false
    store.powertrainEvaluating.value = false
    const input = event.target as HTMLInputElement
    store.selectedReducerMapFile.value = input.files?.[0] ?? null
    store.reducerMap.value = null
    store.powertrainEvaluation.value = null
    store.clearError('powertrain')
  }

  async function uploadReducerMap() {
    if (!store.selectedReducerMapFile.value) return
    const selectedFile = store.selectedReducerMapFile.value
    const requestId = ++reducerMapUploadRequestId
    store.reducerMapUploading.value = true
    store.clearError('powertrain')
    try {
      const reducerMap = await parseReducerMapFile(selectedFile)
      if (
        requestId !== reducerMapUploadRequestId
        || store.selectedReducerMapFile.value !== selectedFile
      ) return
      store.reducerMap.value = reducerMap
      store.powertrainEvaluation.value = null
    } catch (error) {
      if (
        requestId !== reducerMapUploadRequestId
        || store.selectedReducerMapFile.value !== selectedFile
      ) return
      store.reducerMap.value = null
      if (store.activeStage.value === 'powertrain') {
        store.setError('powertrain', store.readableError(error))
      }
    } finally {
      if (requestId === reducerMapUploadRequestId) {
        store.reducerMapUploading.value = false
      }
    }
  }

  function removeReducerMap() {
    reducerMapUploadRequestId += 1
    powertrainEvaluationRequestId += 1
    store.reducerMapUploading.value = false
    store.powertrainEvaluating.value = false
    store.selectedReducerMapFile.value = null
    store.reducerMap.value = null
    store.reducerInputKey.value += 1
    store.powertrainEvaluation.value = null
    store.clearError('powertrain')
  }

  // ── Powertrain evaluation (Stage 3A) ──

  async function evaluatePowertrain() {
    if (!store.result.value || !store.motorMap.value || !store.controllerMap.value) return
    const demandResult = store.result.value
    const motorMap = store.motorMap.value
    const controllerMap = store.controllerMap.value
    const reducerMap = store.reducerMap.value
    const gearRatio = store.vehicle.gear_ratio
    const baselineReducerEfficiency = store.vehicle.reducer_efficiency
    const reducerEfficiency = store.powertrainReducerEfficiency.value
    const requestId = ++powertrainEvaluationRequestId
    store.powertrainEvaluating.value = true
    store.clearError('powertrain')
    try {
      const evaluation = await runPowertrainEvaluation(
        demandResult.points,
        motorMap,
        controllerMap,
        gearRatio,
        baselineReducerEfficiency,
        reducerEfficiency,
        reducerMap,
      )
      if (
        requestId !== powertrainEvaluationRequestId
        || store.result.value !== demandResult
        || store.motorMap.value !== motorMap
        || store.controllerMap.value !== controllerMap
        || store.reducerMap.value !== reducerMap
        || store.vehicle.gear_ratio !== gearRatio
        || store.vehicle.reducer_efficiency !== baselineReducerEfficiency
        || store.powertrainReducerEfficiency.value !== reducerEfficiency
      ) return
      store.powertrainEvaluation.value = evaluation
      requestAnimationFrame(() => {
        document.querySelector('#powertrain-evaluation-results')?.scrollIntoView({
          behavior: 'smooth',
          block: 'start',
        })
      })
    } catch (error) {
      if (
        requestId !== powertrainEvaluationRequestId
        || store.result.value !== demandResult
        || store.motorMap.value !== motorMap
        || store.controllerMap.value !== controllerMap
        || store.reducerMap.value !== reducerMap
        || store.vehicle.gear_ratio !== gearRatio
        || store.vehicle.reducer_efficiency !== baselineReducerEfficiency
        || store.powertrainReducerEfficiency.value !== reducerEfficiency
      ) return
      store.powertrainEvaluation.value = null
      if (store.activeStage.value === 'powertrain') {
        store.setError('powertrain', store.readableError(error))
      }
    } finally {
      if (requestId === powertrainEvaluationRequestId) {
        store.powertrainEvaluating.value = false
      }
    }
  }

  return {
    // motor
    onMotorMapFileChange,
    uploadMotorMap,
    evaluateMotor,
    // controller
    onControllerMapFileChange,
    uploadControllerMap,
    // reducer
    onReducerMapFileChange,
    uploadReducerMap,
    removeReducerMap,
    // powertrain
    evaluatePowertrain,
  }
}
