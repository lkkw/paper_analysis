<script setup lang="ts">
import { defineAsyncComponent } from 'vue'
import {
  AlertTriangleIcon,
  CheckCircle2Icon,
  CpuIcon,
  MapIcon,
  UploadIcon,
} from '@lucide/vue'
import { useAnalysisStore } from '@/composables/useAnalysisStore'
import { usePowertrainEvaluation } from '@/composables/usePowertrainEvaluation'
import ProcessingNotices from '@/components/ProcessingNotices.vue'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import {
  Empty,
  EmptyContent,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from '@/components/ui/empty'
import {
  Field,
  FieldDescription,
  FieldGroup,
  FieldLabel,
} from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Separator } from '@/components/ui/separator'
import { Spinner } from '@/components/ui/spinner'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'

const MotorEfficiencyMapChart = defineAsyncComponent(
  () => import('@/components/charts/MotorEfficiencyMapChart.vue'),
)

const {
  result, cycle, motorMap, motorEvaluation, selectedMotorMapFile,
  mapUploading, mapEvaluating, motorSummaryCards, activeStage, backendReady,
} = useAnalysisStore()
const { onMotorMapFileChange, uploadMotorMap, evaluateMotor } = usePowertrainEvaluation()
</script>

<template>
  <section class="flex flex-col gap-6">
    <Alert>
      <MapIcon />
      <AlertTitle>第二阶段计算边界</AlertTitle>
      <AlertDescription>
        将第一阶段的牵引运行点叠加到电机效率 MAP，只评价驱动效率与输入能量；
        制动回收不套用这张牵引 MAP。
      </AlertDescription>
    </Alert>

    <div class="grid items-stretch gap-6 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle class="flex items-center gap-2">
            <MapIcon />
            1. 上传电机效率 MAP
          </CardTitle>
          <CardDescription>
            支持三列长表和二维矩阵 MAP；矩阵中的空白单元格会作为有效运行包络外区域。
          </CardDescription>
        </CardHeader>
        <CardContent class="flex flex-col gap-5">
          <FieldGroup>
            <Field :data-disabled="mapUploading || mapEvaluating || !backendReady ? true : undefined">
              <FieldLabel for="motor-map-file">电机效率 MAP 文件</FieldLabel>
              <Input
                id="motor-map-file"
                class="h-20 py-6"
                type="file"
                :disabled="mapUploading || mapEvaluating || !backendReady"
                accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                @change="onMotorMapFileChange"
              />
              <FieldDescription>
                CSV 使用 motor_speed_rpm、motor_torque_nm、efficiency 三列；
                XLSX 还支持首行为转速、首列为转矩、内部为效率的矩阵格式，并读取首个工作表。
              </FieldDescription>
            </Field>
          </FieldGroup>

          <Alert v-if="motorMap">
            <CheckCircle2Icon />
            <AlertTitle>{{ motorMap.file_name }}</AlertTitle>
            <AlertDescription>
              已读取 {{ motorMap.point_count }} 个网格点；转速
              {{ motorMap.speed_axis_rpm[0]?.toFixed(0) }}～{{ motorMap.speed_axis_rpm.at(-1)?.toFixed(0) }} rpm，
              转矩 {{ motorMap.torque_axis_nm[0]?.toFixed(1) }}～{{ motorMap.torque_axis_nm.at(-1)?.toFixed(1) }} N·m，
              效率 {{ (motorMap.min_efficiency * 100).toFixed(1) }}%～{{ (motorMap.max_efficiency * 100).toFixed(1) }}%。
            </AlertDescription>
          </Alert>

          <ProcessingNotices
            :notices="motorMap?.warnings ?? []"
            title="MAP 数据处理提示"
          />
        </CardContent>
        <CardFooter class="mt-auto">
          <Button
            class="w-full"
            :disabled="!selectedMotorMapFile || mapUploading || mapEvaluating || !backendReady"
            @click="uploadMotorMap"
          >
            <Spinner v-if="mapUploading" data-icon="inline-start" />
            <UploadIcon v-else data-icon="inline-start" />
            {{ mapUploading ? '正在解析 MAP' : '上传并校验 MAP' }}
          </Button>
        </CardFooter>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle class="flex items-center gap-2">
            <CpuIcon />
            2. 确认评价条件
          </CardTitle>
          <CardDescription>
            评价使用当前第一阶段结果和当前已上传的效率 MAP。
          </CardDescription>
        </CardHeader>
        <CardContent class="flex flex-col gap-4">
          <div class="flex items-start justify-between gap-4 rounded-lg border p-4">
            <div class="flex flex-col gap-1">
              <p class="font-medium">工况需求结果</p>
              <p class="text-sm text-muted-foreground">
                {{ result
                  ? `${cycle?.file_name ?? '当前工况'} · ${result.points.length} 个采样点`
                  : '尚未完成第一阶段计算' }}
              </p>
            </div>
            <Badge :variant="result ? 'secondary' : 'outline'">
              {{ result ? '已就绪' : '缺少' }}
            </Badge>
          </div>

          <div class="flex items-start justify-between gap-4 rounded-lg border p-4">
            <div class="flex flex-col gap-1">
              <p class="font-medium">电机效率 MAP</p>
              <p class="text-sm text-muted-foreground">
                {{ motorMap ? `${motorMap.file_name} · ${motorMap.point_count} 个网格点` : '尚未上传有效 MAP' }}
              </p>
            </div>
            <Badge :variant="motorMap ? 'secondary' : 'outline'">
              {{ motorMap ? '已就绪' : '缺少' }}
            </Badge>
          </div>
        </CardContent>
        <CardFooter class="mt-auto flex flex-col gap-3">
          <Button
            v-if="!result"
            variant="outline"
            class="w-full"
            @click="activeStage = 'demand'"
          >
            返回第一阶段计算
          </Button>
          <Button
            class="w-full"
            :disabled="!result || !motorMap || mapEvaluating || mapUploading || !backendReady"
            @click="evaluateMotor"
          >
            <Spinner v-if="mapEvaluating" data-icon="inline-start" />
            <CpuIcon v-else data-icon="inline-start" />
            {{ mapEvaluating ? '正在评价电机方案' : '开始电机方案评价' }}
          </Button>
        </CardFooter>
      </Card>
    </div>

    <section id="motor-evaluation-results" class="scroll-mt-6">
      <Empty v-if="!motorEvaluation" class="border bg-background py-16">
        <EmptyHeader class="max-w-md">
          <EmptyMedia variant="icon">
            <MapIcon />
          </EmptyMedia>
          <EmptyTitle class="text-xl">等待电机方案评价</EmptyTitle>
          <EmptyDescription class="text-base mt-2 text-wrap">
            先完成第一阶段工况需求计算，再上传电机效率 MAP；两项就绪后即可开始评价。
          </EmptyDescription>
        </EmptyHeader>
        <EmptyContent class="flex-row flex-wrap justify-center gap-3 mt-4">
          <Badge :variant="result ? 'secondary' : 'outline'" class="text-sm px-4 py-1">
            工况需求：{{ result ? '已就绪' : '未就绪' }}
          </Badge>
          <Badge :variant="motorMap ? 'secondary' : 'outline'" class="text-sm px-4 py-1">
            效率 MAP：{{ motorMap ? '已就绪' : '未就绪' }}
          </Badge>
        </EmptyContent>
      </Empty>

      <div v-else-if="motorMap" class="flex flex-col gap-6">
        <div class="flex flex-col gap-2">
          <p class="text-sm font-medium text-primary">评价完成</p>
          <h2 class="text-2xl font-semibold tracking-tight">电机方案评价结果</h2>
          <p class="text-sm text-muted-foreground">{{ motorEvaluation.scope }}</p>
        </div>

        <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <Card v-for="item in motorSummaryCards" :key="item.label">
            <CardHeader>
              <CardDescription>{{ item.label }}</CardDescription>
              <CardTitle class="text-3xl">
                {{ item.value }}
                <span class="text-sm font-normal text-muted-foreground">{{ item.unit }}</span>
              </CardTitle>
            </CardHeader>
          </Card>
        </div>

        <Alert v-if="motorEvaluation.summary.energy_coverage_pct < 99.999" variant="destructive">
          <AlertTriangleIcon />
          <AlertTitle>MAP 未覆盖全部牵引需求</AlertTitle>
          <AlertDescription>
            仅有 {{ motorEvaluation.summary.energy_coverage_pct.toFixed(1) }}% 的牵引机械能可计算效率，
            因此"已覆盖输入能量"不能视为整个工况的完整电耗。
          </AlertDescription>
        </Alert>
        <Alert v-else>
          <CheckCircle2Icon />
          <AlertTitle>牵引需求已完整覆盖</AlertTitle>
          <AlertDescription>
            当前 MAP 覆盖全部牵引机械能，可据此评价该工况下的电机驱动效率。
          </AlertDescription>
        </Alert>

        <Card>
          <CardHeader>
            <CardTitle>效率 MAP 与工况运行点</CardTitle>
            <CardDescription>
              填色与白色等高线表示电机效率，黑色虚线为有效转矩包络；
              蓝色圆点为已覆盖牵引点，红色菱形为超出 MAP 的点。
              每个标记对应一个牵引采样点。
            </CardDescription>
          </CardHeader>
          <CardContent>
            <MotorEfficiencyMapChart
              :motor-map="motorMap"
              :points="motorEvaluation.points"
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>超出 MAP 的主要工况点</CardTitle>
            <CardDescription>
              最多列出 20 个点，并按牵引机械能从高到低排序，优先检查对结果影响最大的缺口。
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Alert v-if="motorEvaluation.out_of_map_points.length === 0">
              <CheckCircle2Icon />
              <AlertTitle>没有超出 MAP 的牵引点</AlertTitle>
              <AlertDescription>当前电机效率网格完整覆盖该工况的牵引需求。</AlertDescription>
            </Alert>
            <Table v-else>
              <TableHeader>
                <TableRow>
                  <TableHead>时间</TableHead>
                  <TableHead>车速</TableHead>
                  <TableHead>电机转速</TableHead>
                  <TableHead>电机转矩</TableHead>
                  <TableHead>机械功率</TableHead>
                  <TableHead>超出原因</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                <TableRow
                  v-for="point in motorEvaluation.out_of_map_points"
                  :key="`${point.time_s}-${point.reason}`"
                >
                  <TableCell>{{ point.time_s.toFixed(0) }} s</TableCell>
                  <TableCell>{{ point.speed_kmh.toFixed(1) }} km/h</TableCell>
                  <TableCell>{{ point.motor_speed_rpm.toFixed(0) }} rpm</TableCell>
                  <TableCell>{{ point.motor_torque_nm.toFixed(2) }} N·m</TableCell>
                  <TableCell>{{ point.mechanical_power_kw.toFixed(2) }} kW</TableCell>
                  <TableCell>{{ point.reason }}</TableCell>
                </TableRow>
              </TableBody>
            </Table>
          </CardContent>
          <CardFooter class="flex flex-col items-start gap-3 text-sm text-muted-foreground">
            <Separator />
            <p>
              平均效率采用能量加权算法：已覆盖牵引机械能 ÷ 已覆盖电机输入能量。
              高效区定义为插值效率不低于 90%。
            </p>
          </CardFooter>
        </Card>
      </div>
    </section>
  </section>
</template>
