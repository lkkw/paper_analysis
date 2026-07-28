<script setup lang="ts">
import {
  ActivityIcon,
  CpuIcon,
  GaugeIcon,
  Layers3Icon,
  WaypointsIcon,
} from '@lucide/vue'

import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuBadge,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
  useSidebar,
} from '@/components/ui/sidebar'

export type AnalysisStage = 'demand' | 'motor' | 'powertrain'

defineProps<{
  activeStage: AnalysisStage
  demandReady: boolean
  motorReady: boolean
  powertrainReady: boolean
}>()

const emit = defineEmits<{
  selectStage: [stage: AnalysisStage]
}>()

const { isMobile, setOpenMobile } = useSidebar()

function selectStage(stage: AnalysisStage) {
  emit('selectStage', stage)
  if (isMobile.value) setOpenMobile(false)
}
</script>

<template>
  <Sidebar collapsible="icon">
    <SidebarHeader>
      <SidebarMenu>
        <SidebarMenuItem>
          <SidebarMenuButton as="div" size="lg" tooltip="整车工况动力总成分析">
            <div class="flex aspect-square size-8 items-center justify-center rounded-lg bg-sidebar-primary text-sidebar-primary-foreground">
              <GaugeIcon />
            </div>
            <div class="grid flex-1 text-left text-sm leading-tight">
              <span class="truncate font-semibold">动力总成分析</span>
              <span class="truncate text-xs">整车工况评价平台</span>
            </div>
          </SidebarMenuButton>
        </SidebarMenuItem>
      </SidebarMenu>
    </SidebarHeader>

    <SidebarContent>
      <SidebarGroup>
        <SidebarGroupLabel>分析流程</SidebarGroupLabel>
        <SidebarGroupContent>
          <SidebarMenu>
            <SidebarMenuItem>
              <SidebarMenuButton
                tooltip="工况需求分析"
                :is-active="activeStage === 'demand'"
                :aria-current="activeStage === 'demand' ? 'page' : undefined"
                @click="selectStage('demand')"
              >
                <ActivityIcon />
                <span>工况需求分析</span>
              </SidebarMenuButton>
              <SidebarMenuBadge v-if="demandReady">
                完成
              </SidebarMenuBadge>
            </SidebarMenuItem>

            <SidebarMenuItem>
              <SidebarMenuButton
                tooltip="电机方案评价"
                :is-active="activeStage === 'motor'"
                :aria-current="activeStage === 'motor' ? 'page' : undefined"
                @click="selectStage('motor')"
              >
                <CpuIcon />
                <span>电机方案评价</span>
              </SidebarMenuButton>
              <SidebarMenuBadge v-if="motorReady">
                完成
              </SidebarMenuBadge>
            </SidebarMenuItem>

            <SidebarMenuItem>
              <SidebarMenuButton
                tooltip="动力总成评价"
                :is-active="activeStage === 'powertrain'"
                :aria-current="activeStage === 'powertrain' ? 'page' : undefined"
                @click="selectStage('powertrain')"
              >
                <WaypointsIcon />
                <span>动力总成评价</span>
              </SidebarMenuButton>
              <SidebarMenuBadge v-if="powertrainReady">
                完成
              </SidebarMenuBadge>
            </SidebarMenuItem>
          </SidebarMenu>
        </SidebarGroupContent>
      </SidebarGroup>
    </SidebarContent>

    <SidebarFooter>
      <SidebarMenu>
        <SidebarMenuItem>
          <SidebarMenuButton as="div" tooltip="阶段 1 至 3A">
            <Layers3Icon />
            <span>离线分析 · 阶段 1 至 3A</span>
          </SidebarMenuButton>
        </SidebarMenuItem>
      </SidebarMenu>
    </SidebarFooter>
    <SidebarRail />
  </Sidebar>
</template>
