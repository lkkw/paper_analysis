<script setup lang="ts">
import {
  ActivityIcon,
  Building2Icon,
  CpuIcon,
  GaugeIcon,
  SearchIcon,
  WaypointsIcon,
} from '@lucide/vue'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog'
import { Separator } from '@/components/ui/separator'
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
  useSidebar,
} from '@/components/ui/sidebar'

export type AnalysisStage = 'demand' | 'motor' | 'ratio' | 'powertrain'

defineProps<{
  activeStage: AnalysisStage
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
            </SidebarMenuItem>

            <SidebarMenuItem>
              <SidebarMenuButton
                tooltip="减速比寻优"
                :is-active="activeStage === 'ratio'"
                :aria-current="activeStage === 'ratio' ? 'page' : undefined"
                @click="selectStage('ratio')"
              >
                <SearchIcon />
                <span>减速比寻优</span>
              </SidebarMenuButton>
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
            </SidebarMenuItem>
          </SidebarMenu>
        </SidebarGroupContent>
      </SidebarGroup>
    </SidebarContent>

    <SidebarFooter>
      <SidebarMenu>
        <Dialog>
          <SidebarMenuItem>
            <DialogTrigger as-child>
              <SidebarMenuButton tooltip="电驱系统研究所">
                <Building2Icon />
                <span>电驱系统研究所</span>
              </SidebarMenuButton>
            </DialogTrigger>
          </SidebarMenuItem>

          <DialogContent class="sm:max-w-3xl">
            <DialogHeader>
              <div class="flex flex-wrap items-center gap-2">
                <DialogTitle>整车工况动力总成分析软件</DialogTitle>
                <Badge variant="secondary">
                  阶段 1 至 3A + 寻优
                </Badge>
              </div>
              <DialogDescription>
                面向电驱系统方案研究，从整车时间—车速工况出发，逐步完成机械需求、
                电机效率匹配与动力总成能量链评价。
              </DialogDescription>
            </DialogHeader>

            <div class="grid gap-3 md:grid-cols-2">
              <Card>
                <CardHeader>
                  <div class="flex items-center justify-between gap-3">
                    <CardTitle>工况需求分析</CardTitle>
                    <Badge variant="outline">阶段 1</Badge>
                  </div>
                  <CardDescription>
                    上传时间—车速 CSV/XLSX，结合整车与传动参数计算机械需求。
                  </CardDescription>
                </CardHeader>
                <CardContent class="text-sm text-muted-foreground">
                  输出轮边和电机转速、转矩、功率、机械能及关键运行点。
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <div class="flex items-center justify-between gap-3">
                    <CardTitle>电机方案评价</CardTitle>
                    <Badge variant="outline">阶段 2</Badge>
                  </div>
                  <CardDescription>
                    支持 CSV/XLSX 电机效率 MAP，并叠加工况牵引运行点。
                  </CardDescription>
                </CardHeader>
                <CardContent class="text-sm text-muted-foreground">
                  输出等高线 MAP、覆盖率、能量加权效率及超出包络点。
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <div class="flex items-center justify-between gap-3">
                    <CardTitle>动力总成评价</CardTitle>
                    <Badge variant="outline">阶段 3A</Badge>
                  </div>
                  <CardDescription>
                    联合减速器、电机和控制器效率，评价牵引能量链。
                  </CardDescription>
                </CardHeader>
                <CardContent class="text-sm text-muted-foreground">
                  输出综合效率、直流侧输入能量、部件损失及各 MAP 覆盖率。
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <div class="flex items-center justify-between gap-3">
                    <CardTitle>减速比寻优</CardTitle>
                    <Badge variant="outline">固定 MAP</Badge>
                  </div>
                  <CardDescription>
                    固定工况、整车参数和电机 MAP，批量扫描候选减速比。
                  </CardDescription>
                </CardHeader>
                <CardContent class="text-sm text-muted-foreground">
                  优先保证 MAP 能量覆盖率，再比较输入能量、峰值转速和峰值转矩约束。
                </CardContent>
              </Card>
            </div>

            <Separator />

            <div class="flex flex-wrap gap-2">
              <Badge variant="secondary">工况 CSV/XLSX</Badge>
              <Badge variant="secondary">效率 MAP CSV/XLSX</Badge>
              <Badge variant="secondary">离线计算</Badge>
              <Badge variant="outline">暂不含电池与续航</Badge>
            </div>

            <DialogFooter>
              <DialogClose as-child>
                <Button type="button">
                  我知道了
                </Button>
              </DialogClose>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </SidebarMenu>
    </SidebarFooter>
    <SidebarRail />
  </Sidebar>
</template>
