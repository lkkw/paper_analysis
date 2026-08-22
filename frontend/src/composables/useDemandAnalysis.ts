import {
  parseCycleFile,
  runDemandAnalysis,
} from '@/api/client'
import { useAnalysisStore } from '@/composables/useAnalysisStore'

/**
 * Stage 1 operations: cycle file upload and demand analysis.
 */
export function useDemandAnalysis() {
  const store = useAnalysisStore()

  function onFileChange(event: Event) {
    const input = event.target as HTMLInputElement
    store.selectedFile.value = input.files?.[0] ?? null
    store.cycle.value = null
    store.clearDemandResults()
    store.errorMessage.value = ''
  }

  async function uploadCycle() {
    if (!store.selectedFile.value) return
    store.uploading.value = true
    store.errorMessage.value = ''
    try {
      store.cycle.value = await parseCycleFile(store.selectedFile.value)
      store.clearDemandResults()
    } catch (error) {
      store.cycle.value = null
      store.errorMessage.value = store.readableError(error)
    } finally {
      store.uploading.value = false
    }
  }

  async function analyze() {
    if (!store.cycle.value) return
    store.analyzing.value = true
    store.errorMessage.value = ''
    try {
      store.result.value = await runDemandAnalysis(
        store.cycle.value.points,
        { ...store.vehicle },
      )
      store.motorEvaluation.value = null
      store.powertrainEvaluation.value = null
      requestAnimationFrame(() => {
        document.querySelector('#analysis-results')?.scrollIntoView({
          behavior: 'smooth',
          block: 'start',
        })
      })
    } catch (error) {
      store.clearDemandResults()
      store.errorMessage.value = store.readableError(error)
    } finally {
      store.analyzing.value = false
    }
  }

  return {
    onFileChange,
    uploadCycle,
    analyze,
  }
}
