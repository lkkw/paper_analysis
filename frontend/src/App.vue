<script setup lang="ts">
import { defineAsyncComponent, onMounted } from 'vue'
import { AlertTriangleIcon } from '@lucide/vue'
import { useAnalysisStore } from '@/composables/useAnalysisStore'
import AppSidebar from '@/components/AppSidebar.vue'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Separator } from '@/components/ui/separator'
import { Spinner } from '@/components/ui/spinner'
import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from '@/components/ui/sidebar'

const DemandView = defineAsyncComponent(() => import('@/views/DemandView.vue'))
const MotorView = defineAsyncComponent(() => import('@/views/MotorView.vue'))
const PowertrainView = defineAsyncComponent(() => import('@/views/PowertrainView.vue'))
const RatioOptimizationView = defineAsyncComponent(
  () => import('@/components/RatioOptimizationView.vue'),
)

const {
  activeStage,
  currentStageMeta,
  visibleErrorMessage,
  backendStatus,
  backendMessage,
  cycle,
  vehicle,
  motorMap,
  applyOptimizedRatio,
  initializeBackend,
} = useAnalysisStore()

onMounted(() => {
  void initializeBackend()
})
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
            <h1 class="truncate text-sm font-semibold">{{ currentStageMeta.title }}</h1>
            <p class="truncate text-xs text-muted-foreground">{{ currentStageMeta.description }}</p>
          </div>
          <Badge variant="secondary">{{ currentStageMeta.eyebrow }}</Badge>
        </div>
      </header>

      <div class="flex w-full max-w-none flex-1 flex-col gap-6 p-4 md:p-6 xl:p-8">
        <Alert v-if="backendStatus === 'checking'" aria-live="polite">
          <Spinner />
          <AlertTitle>正在确认后端服务</AlertTitle>
          <AlertDescription>完成服务身份检查后即可上传文件并开始计算。</AlertDescription>
        </Alert>

        <Alert
          v-else-if="backendStatus === 'error'"
          variant="destructive"
          aria-live="assertive"
        >
          <AlertTriangleIcon />
          <AlertTitle>后端服务连接异常</AlertTitle>
          <AlertDescription>{{ backendMessage }}</AlertDescription>
        </Alert>

        <Alert
          v-if="visibleErrorMessage"
          variant="destructive"
          aria-live="assertive"
        >
          <AlertTriangleIcon />
          <AlertTitle>操作未完成</AlertTitle>
          <AlertDescription>{{ visibleErrorMessage }}</AlertDescription>
        </Alert>

        <KeepAlive>
          <DemandView v-if="activeStage === 'demand'" />
          <MotorView v-else-if="activeStage === 'motor'" />
          <PowertrainView v-else-if="activeStage === 'powertrain'" />
          <RatioOptimizationView
            v-else
            :cycle="cycle"
            :vehicle="vehicle"
            :motor-map="motorMap"
            @apply-ratio="applyOptimizedRatio"
            @go-to-stage="activeStage = $event"
          />
        </KeepAlive>
      </div>
    </SidebarInset>
  </SidebarProvider>
</template>
