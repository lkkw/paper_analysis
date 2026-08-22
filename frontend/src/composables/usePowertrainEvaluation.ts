import {
  parseControllerMapFile,
  parseMotorMapFile,
  parseReducerMapFile,
  runMotorEvaluation,
  runPowertrainEvaluation,
} from '@/api/client'
import { useAnalysisStore } from '@/composables/useAnalysisStore'

/**
 * Stage 2 + Stage 3A operations: MAP uploads and evaluations.
 */
export function usePowertrainEvaluation() {
  const store = useAnalysisStore()

  // ── Motor MAP (Stage 2) ──

  function onMotorMapFileChange(event: Event) {
    const input = event.target as HTMLInputElement
    store.selectedMotorMapFile.value = input.files?.[0] ?? null
    store.motorMap.value = null
    store.motorEvaluation.value = null
    store.powertrainEvaluation.value = null
    store.errorMessage.value = ''
  }

  async function uploadMotorMap() {
    if (!store.selectedMotorMapFile.value) return
    store.mapUploading.value = true
    store.errorMessage.value = ''
    try {
      store.motorMap.value = await parseMotorMapFile(
        store.selectedMotorMapFile.value,
      )
      store.motorEvaluation.value = null
      store.powertrainEvaluation.value = null
    } catch (error) {
      store.motorMap.value = null
      store.errorMessage.value = store.readableError(error)
    } finally {
      store.mapUploading.value = false
    }
  }

  async function evaluateMotor() {
    if (!store.result.value || !store.motorMap.value) return
    store.mapEvaluating.value = true
    store.errorMessage.value = ''
    try {
      store.motorEvaluation.value = await runMotorEvaluation(
        store.result.value.points,
        store.motorMap.value,
      )
      requestAnimationFrame(() => {
        document.querySelector('#motor-evaluation-results')?.scrollIntoView({
          behavior: 'smooth',
          block: 'start',
        })
      })
    } catch (error) {
      store.motorEvaluation.value = null
      store.errorMessage.value = store.readableError(error)
    } finally {
      store.mapEvaluating.value = false
    }
  }

  // ── Controller MAP (Stage 3A) ──

  function onControllerMapFileChange(event: Event) {
    const input = event.target as HTMLInputElement
    store.selectedControllerMapFile.value = input.files?.[0] ?? null
    store.controllerMap.value = null
    store.powertrainEvaluation.value = null
    store.errorMessage.value = ''
  }

  async function uploadControllerMap() {
    if (!store.selectedControllerMapFile.value) return
    store.controllerMapUploading.value = true
    store.errorMessage.value = ''
    try {
      store.controllerMap.value = await parseControllerMapFile(
        store.selectedControllerMapFile.value,
      )
      store.powertrainEvaluation.value = null
    } catch (error) {
      store.controllerMap.value = null
      store.errorMessage.value = store.readableError(error)
    } finally {
      store.controllerMapUploading.value = false
    }
  }

  // ── Reducer MAP (Stage 3A) ──

  function onReducerMapFileChange(event: Event) {
    const input = event.target as HTMLInputElement
    store.selectedReducerMapFile.value = input.files?.[0] ?? null
    store.reducerMap.value = null
    store.powertrainEvaluation.value = null
    store.errorMessage.value = ''
  }

  async function uploadReducerMap() {
    if (!store.selectedReducerMapFile.value) return
    store.reducerMapUploading.value = true
    store.errorMessage.value = ''
    try {
      store.reducerMap.value = await parseReducerMapFile(
        store.selectedReducerMapFile.value,
      )
      store.powertrainEvaluation.value = null
    } catch (error) {
      store.reducerMap.value = null
      store.errorMessage.value = store.readableError(error)
    } finally {
      store.reducerMapUploading.value = false
    }
  }

  function removeReducerMap() {
    store.selectedReducerMapFile.value = null
    store.reducerMap.value = null
    store.reducerInputKey.value += 1
    store.powertrainEvaluation.value = null
  }

  // ── Powertrain evaluation (Stage 3A) ──

  async function evaluatePowertrain() {
    if (!store.result.value || !store.motorMap.value || !store.controllerMap.value) return
    store.powertrainEvaluating.value = true
    store.errorMessage.value = ''
    try {
      store.powertrainEvaluation.value = await runPowertrainEvaluation(
        store.result.value.points,
        store.motorMap.value,
        store.controllerMap.value,
        store.vehicle.gear_ratio,
        store.vehicle.reducer_efficiency,
        store.powertrainReducerEfficiency.value,
        store.reducerMap.value,
      )
      requestAnimationFrame(() => {
        document.querySelector('#powertrain-evaluation-results')?.scrollIntoView({
          behavior: 'smooth',
          block: 'start',
        })
      })
    } catch (error) {
      store.powertrainEvaluation.value = null
      store.errorMessage.value = store.readableError(error)
    } finally {
      store.powertrainEvaluating.value = false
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
