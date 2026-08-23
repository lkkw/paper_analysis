import {
  parseCycleFile,
  runDemandAnalysis,
} from '@/api/client'
import { useAnalysisStore } from '@/composables/useAnalysisStore'
import { vehicleParameterSignature } from '@/lib/validation'

let cycleUploadRequestId = 0
let demandAnalysisRequestId = 0

/**
 * Stage 1 operations: cycle file upload and demand analysis.
 */
export function useDemandAnalysis() {
  const store = useAnalysisStore()

  function onFileChange(event: Event) {
    cycleUploadRequestId += 1
    demandAnalysisRequestId += 1
    store.uploading.value = false
    store.analyzing.value = false
    const input = event.target as HTMLInputElement
    store.selectedFile.value = input.files?.[0] ?? null
    store.cycle.value = null
    store.clearDemandResults()
    store.clearError('demand')
  }

  async function uploadCycle() {
    if (!store.selectedFile.value) return
    const selectedFile = store.selectedFile.value
    const requestId = ++cycleUploadRequestId
    store.uploading.value = true
    store.clearError('demand')
    try {
      const parsedCycle = await parseCycleFile(selectedFile)
      if (
        requestId !== cycleUploadRequestId
        || store.selectedFile.value !== selectedFile
      ) return
      store.cycle.value = parsedCycle
      store.clearDemandResults()
    } catch (error) {
      if (
        requestId !== cycleUploadRequestId
        || store.selectedFile.value !== selectedFile
      ) return
      store.cycle.value = null
      if (store.activeStage.value === 'demand') {
        store.setError('demand', store.readableError(error))
      }
    } finally {
      if (requestId === cycleUploadRequestId) {
        store.uploading.value = false
      }
    }
  }

  async function analyze() {
    if (!store.cycle.value || !store.validVehicleParameters.value) return
    const cycle = store.cycle.value
    const vehicle = { ...store.vehicle }
    const vehicleSignature = vehicleParameterSignature(vehicle)
    const requestId = ++demandAnalysisRequestId
    store.analyzing.value = true
    store.clearError('demand')
    try {
      const analysis = await runDemandAnalysis(cycle.points, vehicle)
      if (
        requestId !== demandAnalysisRequestId
        || store.cycle.value !== cycle
        || vehicleParameterSignature(store.vehicle) !== vehicleSignature
      ) return
      store.result.value = analysis
      store.motorEvaluation.value = null
      store.powertrainEvaluation.value = null
      requestAnimationFrame(() => {
        document.querySelector('#analysis-results')?.scrollIntoView({
          behavior: 'smooth',
          block: 'start',
        })
      })
    } catch (error) {
      if (
        requestId !== demandAnalysisRequestId
        || store.cycle.value !== cycle
        || vehicleParameterSignature(store.vehicle) !== vehicleSignature
      ) return
      store.clearDemandResults()
      if (store.activeStage.value === 'demand') {
        store.setError('demand', store.readableError(error))
      }
    } finally {
      if (requestId === demandAnalysisRequestId) {
        store.analyzing.value = false
      }
    }
  }

  return {
    onFileChange,
    uploadCycle,
    analyze,
  }
}
