<script setup lang="ts">
import { AlertTriangleIcon } from '@lucide/vue'
import { useAnalysisStore } from '@/composables/useAnalysisStore'
import AppSidebar from '@/components/AppSidebar.vue'
import RatioOptimizationView from '@/components/RatioOptimizationView.vue'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Separator } from '@/components/ui/separator'
import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from '@/components/ui/sidebar'
import DemandView from '@/views/DemandView.vue'
import MotorView from '@/views/MotorView.vue'
import PowertrainView from '@/views/PowertrainView.vue'

const {
  activeStage,
  currentStageMeta,
  errorMessage,
  cycle,
  vehicle,
  motorMap,
  applyOptimizedRatio,
} = useAnalysisStore()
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

        <DemandView v-if="activeStage === 'demand'" />
        <MotorView v-else-if="activeStage === 'motor'" />
        <PowertrainView v-else-if="activeStage === 'powertrain'" />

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
