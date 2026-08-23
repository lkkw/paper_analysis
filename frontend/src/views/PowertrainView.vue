<script setup lang="ts">
import { defineAsyncComponent } from 'vue'
import {
  AlertTriangleIcon,
  CheckCircle2Icon,
  UploadIcon,
  WaypointsIcon,
  ZapIcon,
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
  FieldError,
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

const PowertrainLossChart = defineAsyncComponent(
  () => import('@/components/charts/PowertrainLossChart.vue'),
)

const {
  result, cycle, motorMap, controllerMap, reducerMap,
  powertrainEvaluation, powertrainSummaryCards,
  selectedControllerMapFile, selectedReducerMapFile,
  controllerMapUploading, reducerMapUploading, reducerInputKey,
  powertrainReducerEfficiency, validPowertrainReducerEfficiency,
  powertrainEvaluating, activeStage, mapCoverageRange, backendReady,
} = useAnalysisStore()
const {
  onControllerMapFileChange, onReducerMapFileChange,
  uploadControllerMap, uploadReducerMap, removeReducerMap,
  evaluatePowertrain,
} = usePowertrainEvaluation()
</script>

<template>
  <section class="flex flex-col gap-6">
    <Alert>
      <WaypointsIcon />
      <AlertTitle>第三阶段 A 计算边界</AlertTitle>
      <AlertDescription>
        联合减速器、电机与控制器三部分效率，计算牵引工况的直流侧输入能量和部件损失；
        暂不包含电池损失、附件耗电、制动回收和续航。
      </AlertDescription>
    </Alert>

    <div class="grid items-stretch gap-6 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle class="flex items-center gap-2">
            <ZapIcon />
            1. 配置控制器与减速器
          </CardTitle>
          <CardDescription>
            控制器 MAP 必需；减速器可使用常数效率，也可上传 MAP 覆盖常数设置。
          </CardDescription>
        </CardHeader>
        <CardContent class="flex flex-col gap-5">
          <FieldGroup>
            <Field :data-disabled="controllerMapUploading || powertrainEvaluating || !backendReady ? true : undefined">
              <FieldLabel for="controller-map-file">控制器效率 MAP</FieldLabel>
              <Input
                id="controller-map-file"
                class="h-20 py-6"
                type="file"
                :disabled="controllerMapUploading || powertrainEvaluating || !backendReady"
                accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                @change="onControllerMapFileChange"
              />
              <FieldDescription>
                使用与电机 MAP 相同的转速—转矩—效率长表或二维矩阵格式。
              </FieldDescription>
            </Field>
          </FieldGroup>

          <Button
            class="w-full"
            :disabled="
              !selectedControllerMapFile
              || controllerMapUploading
              || powertrainEvaluating
              || !backendReady
            "
            @click="uploadControllerMap"
          >
            <Spinner v-if="controllerMapUploading" data-icon="inline-start" />
            <UploadIcon v-else data-icon="inline-start" />
            {{ controllerMapUploading ? '正在解析控制器 MAP' : '上传控制器 MAP' }}
          </Button>

          <Alert v-if="controllerMap">
            <CheckCircle2Icon />
            <AlertTitle>{{ controllerMap.file_name }}</AlertTitle>
            <AlertDescription>
              已读取 {{ controllerMap.point_count }} 个有效网格点，效率范围
              {{ (controllerMap.min_efficiency * 100).toFixed(1) }}%～
              {{ (controllerMap.max_efficiency * 100).toFixed(1) }}%。
            </AlertDescription>
          </Alert>

          <ProcessingNotices
            :notices="controllerMap?.warnings ?? []"
            title="控制器 MAP 处理提示"
          />

          <Separator />

          <FieldGroup>
            <Field
              :data-invalid="!reducerMap && !validPowertrainReducerEfficiency ? true : undefined"
              :data-disabled="powertrainEvaluating || Boolean(reducerMap) || !backendReady ? true : undefined"
            >
              <FieldLabel for="powertrain-reducer-efficiency">
                减速器常数效率
              </FieldLabel>
              <Input
                id="powertrain-reducer-efficiency"
                v-model.number="powertrainReducerEfficiency"
                type="number"
                min="0.01"
                max="1"
                step="0.001"
                :disabled="powertrainEvaluating || Boolean(reducerMap) || !backendReady"
                :aria-invalid="!reducerMap && !validPowertrainReducerEfficiency ? true : undefined"
              />
              <FieldDescription>
                未上传减速器 MAP 时使用；例如 0.97 表示 97%。
              </FieldDescription>
              <FieldError v-if="!reducerMap && !validPowertrainReducerEfficiency">
                减速器常数效率必须大于 0 且不超过 1。
              </FieldError>
            </Field>

            <Field :data-disabled="reducerMapUploading || powertrainEvaluating || !backendReady ? true : undefined">
              <FieldLabel for="reducer-map-file">
                减速器效率 MAP（输出轴坐标，可选）
              </FieldLabel>
              <Input
                :key="reducerInputKey"
                id="reducer-map-file"
                class="h-20 py-6"
                type="file"
                :disabled="reducerMapUploading || powertrainEvaluating || !backendReady"
                accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                @change="onReducerMapFileChange"
              />
              <FieldDescription>
                转速轴使用减速器输出轴转速，转矩轴使用输出轴转矩；上传后优先使用 MAP。
              </FieldDescription>
            </Field>
          </FieldGroup>

          <Alert v-if="reducerMap">
            <CheckCircle2Icon />
            <AlertTitle>{{ reducerMap.file_name }}</AlertTitle>
            <AlertDescription>
              本次评价将使用输出轴坐标插值：转速
              {{ reducerMap.speed_axis_rpm[0]?.toFixed(0) }}～
              {{ reducerMap.speed_axis_rpm.at(-1)?.toFixed(0) }} rpm，转矩
              {{ reducerMap.torque_axis_nm[0]?.toFixed(1) }}～
              {{ reducerMap.torque_axis_nm.at(-1)?.toFixed(1) }} N·m；
              不使用上方常数效率。
            </AlertDescription>
          </Alert>
        </CardContent>
        <CardFooter class="mt-auto flex flex-col gap-3 sm:flex-row">
          <Button
            variant="outline"
            class="flex-1"
            :disabled="
              !selectedReducerMapFile
              || reducerMapUploading
              || powertrainEvaluating
              || !backendReady
            "
            @click="uploadReducerMap"
          >
            <Spinner v-if="reducerMapUploading" data-icon="inline-start" />
            <UploadIcon v-else data-icon="inline-start" />
            {{ reducerMapUploading ? '正在解析' : '上传可选 MAP' }}
          </Button>
          <Button
            v-if="reducerMap"
            variant="ghost"
            :disabled="powertrainEvaluating || !backendReady"
            @click="removeReducerMap"
          >
            改用常数效率
          </Button>
        </CardFooter>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle class="flex items-center gap-2">
            <WaypointsIcon />
            2. 确认评价链路
          </CardTitle>
          <CardDescription>
            三项输入齐备即可评价；第二阶段结果不作为第三阶段的前置条件。
          </CardDescription>
        </CardHeader>
        <CardContent class="flex flex-col gap-4">
          <div class="flex items-start justify-between gap-4 rounded-lg border p-4">
            <div class="flex flex-col gap-1">
              <p class="font-medium">工况机械需求</p>
              <p class="text-sm text-muted-foreground">
                {{ result ? `${cycle?.file_name ?? '当前工况'} · ${result.points.length} 个点` : '尚未完成第一阶段' }}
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
                {{ motorMap ? `${motorMap.file_name} · ${motorMap.point_count} 个网格点` : '请在第二阶段上传' }}
              </p>
            </div>
            <Badge :variant="motorMap ? 'secondary' : 'outline'">
              {{ motorMap ? '已就绪' : '缺少' }}
            </Badge>
          </div>

          <div class="flex items-start justify-between gap-4 rounded-lg border p-4">
            <div class="flex flex-col gap-1">
              <p class="font-medium">控制器效率 MAP</p>
              <p class="text-sm text-muted-foreground">
                {{ controllerMap ? `${controllerMap.file_name} · ${controllerMap.point_count} 个网格点` : '尚未上传' }}
              </p>
            </div>
            <Badge :variant="controllerMap ? 'secondary' : 'outline'">
              {{ controllerMap ? '已就绪' : '缺少' }}
            </Badge>
          </div>

          <div class="flex items-start justify-between gap-4 rounded-lg border p-4">
            <div class="flex flex-col gap-1">
              <p class="font-medium">减速器效率</p>
              <p class="text-sm text-muted-foreground">
                {{ reducerMap
                  ? `${reducerMap.file_name} · 效率 MAP`
                  : `常数 ${(powertrainReducerEfficiency * 100).toFixed(1)}%` }}
              </p>
            </div>
            <Badge :variant="validPowertrainReducerEfficiency || reducerMap ? 'secondary' : 'outline'">
              {{ reducerMap ? 'MAP' : validPowertrainReducerEfficiency ? '常数' : '无效' }}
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
            v-else-if="!motorMap"
            variant="outline"
            class="w-full"
            @click="activeStage = 'motor'"
          >
            前往第二阶段上传电机 MAP
          </Button>
          <Button
            class="w-full"
            :disabled="
              !result
              || !motorMap
              || !controllerMap
              || (!reducerMap && !validPowertrainReducerEfficiency)
              || powertrainEvaluating
              || controllerMapUploading
              || reducerMapUploading
              || !backendReady
            "
            @click="evaluatePowertrain"
          >
            <Spinner v-if="powertrainEvaluating" data-icon="inline-start" />
            <WaypointsIcon v-else data-icon="inline-start" />
            {{ powertrainEvaluating ? '正在评价动力总成' : '开始动力总成评价' }}
          </Button>
        </CardFooter>
      </Card>
    </div>

    <section id="powertrain-evaluation-results" class="scroll-mt-6">
      <Empty v-if="!powertrainEvaluation" class="border bg-background py-16">
        <EmptyHeader class="max-w-md">
          <EmptyMedia variant="icon">
            <WaypointsIcon />
          </EmptyMedia>
          <EmptyTitle class="text-xl">等待动力总成评价</EmptyTitle>
          <EmptyDescription class="text-base mt-2 text-wrap">
            工况需求、电机 MAP、控制器 MAP 与减速器效率就绪后，可计算综合效率和损失。
          </EmptyDescription>
        </EmptyHeader>
        <EmptyContent class="flex-row flex-wrap justify-center gap-3 mt-4">
          <Badge :variant="result ? 'secondary' : 'outline'" class="text-sm px-4 py-1">
            工况需求：{{ result ? '已就绪' : '未就绪' }}
          </Badge>
          <Badge :variant="motorMap ? 'secondary' : 'outline'" class="text-sm px-4 py-1">
            电机 MAP：{{ motorMap ? '已就绪' : '未就绪' }}
          </Badge>
          <Badge :variant="controllerMap ? 'secondary' : 'outline'" class="text-sm px-4 py-1">
            控制器 MAP：{{ controllerMap ? '已就绪' : '未就绪' }}
          </Badge>
          <Badge :variant="reducerMap || validPowertrainReducerEfficiency ? 'secondary' : 'outline'" class="text-sm px-4 py-1">
            减速器：{{ reducerMap ? 'MAP' : validPowertrainReducerEfficiency ? '常数效率' : '未就绪' }}
          </Badge>
        </EmptyContent>
      </Empty>

      <div v-else class="flex flex-col gap-6">
        <div class="flex flex-col gap-2">
          <p class="text-sm font-medium text-primary">评价完成</p>
          <h2 class="text-2xl font-semibold tracking-tight">动力总成评价结果</h2>
          <p class="text-sm text-muted-foreground">{{ powertrainEvaluation.scope }}</p>
        </div>

        <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <Card v-for="item in powertrainSummaryCards" :key="item.label">
            <CardHeader>
              <CardDescription>{{ item.label }}</CardDescription>
              <CardTitle class="text-3xl">
                {{ item.value }}
                <span class="text-sm font-normal text-muted-foreground">{{ item.unit }}</span>
              </CardTitle>
            </CardHeader>
          </Card>
        </div>

        <Alert
          v-if="powertrainEvaluation.summary.energy_coverage_pct < 99.999"
          variant="destructive"
        >
          <AlertTriangleIcon />
          <AlertTitle>部件 MAP 未覆盖全部牵引需求</AlertTitle>
          <AlertDescription>
            只有 {{ powertrainEvaluation.summary.energy_coverage_pct.toFixed(1) }}% 的轮边机械能
            同时被三部分覆盖；未覆盖点不会计入直流侧输入能量。
            请结合下方 MAP 范围和超界原因检查数据包络。
          </AlertDescription>
        </Alert>
        <Alert v-else>
          <CheckCircle2Icon />
          <AlertTitle>三部分效率已完整覆盖牵引需求</AlertTitle>
          <AlertDescription>
            当前综合效率和直流侧输入能量覆盖整个牵引工况。
          </AlertDescription>
        </Alert>

        <div class="grid gap-6 xl:grid-cols-[0.75fr_1.25fr]">
          <Card>
            <CardHeader>
              <CardTitle>部件能量损失</CardTitle>
              <CardDescription>
                按能量流向拆分减速器、电机和控制器损失。
              </CardDescription>
            </CardHeader>
            <CardContent>
              <PowertrainLossChart :summary="powertrainEvaluation.summary" />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>各部件 MAP 覆盖情况</CardTitle>
              <CardDescription>
                单独定位是哪一部分的效率数据未覆盖当前运行点。
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Table class="table-fixed">
                <TableHeader>
                  <TableRow>
                    <TableHead class="w-[9%] whitespace-normal">部件</TableHead>
                    <TableHead class="w-[13%] whitespace-normal">效率来源</TableHead>
                    <TableHead class="w-[12%] whitespace-normal">覆盖采样</TableHead>
                    <TableHead class="w-[13%] whitespace-normal">点覆盖率</TableHead>
                    <TableHead class="w-[38%] whitespace-normal">坐标与 MAP 范围</TableHead>
                    <TableHead class="w-[15%] whitespace-normal text-right">能量覆盖率</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  <TableRow
                    v-for="item in powertrainEvaluation.component_coverage"
                    :key="item.component"
                  >
                    <TableCell class="font-medium">{{ item.component }}</TableCell>
                    <TableCell>{{ item.source }}</TableCell>
                    <TableCell>{{ item.covered_sample_count }}</TableCell>
                    <TableCell>{{ item.sample_coverage_pct.toFixed(1) }}%</TableCell>
                    <TableCell class="break-words whitespace-normal text-muted-foreground">
                      {{ mapCoverageRange(item.component, item.source) }}
                    </TableCell>
                    <TableCell class="whitespace-normal text-right">
                      {{ item.energy_coverage_pct.toFixed(1) }}%
                    </TableCell>
                  </TableRow>
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>未完整覆盖的主要工况点</CardTitle>
            <CardDescription>
              最多列出 20 个点，按轮边机械能从高到低排序，并标明缺失部件。
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Alert v-if="powertrainEvaluation.out_of_map_points.length === 0">
              <CheckCircle2Icon />
              <AlertTitle>没有未覆盖点</AlertTitle>
              <AlertDescription>三部分效率数据完整覆盖当前牵引需求。</AlertDescription>
            </Alert>
            <Table v-else>
              <TableHeader>
                <TableRow>
                  <TableHead>时间</TableHead>
                  <TableHead>车速</TableHead>
                  <TableHead>电机转速</TableHead>
                  <TableHead>电机转矩</TableHead>
                  <TableHead>缺失部件</TableHead>
                  <TableHead>原因</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                <TableRow
                  v-for="point in powertrainEvaluation.out_of_map_points"
                  :key="`${point.time_s}-${point.missing_components.join('-')}`"
                >
                  <TableCell>{{ point.time_s.toFixed(0) }} s</TableCell>
                  <TableCell>{{ point.speed_kmh.toFixed(1) }} km/h</TableCell>
                  <TableCell>{{ point.motor_speed_rpm.toFixed(0) }} rpm</TableCell>
                  <TableCell>{{ point.motor_torque_nm.toFixed(2) }} N·m</TableCell>
                  <TableCell>{{ point.missing_components.join('、') }}</TableCell>
                  <TableCell>{{ point.reason }}</TableCell>
                </TableRow>
              </TableBody>
            </Table>
          </CardContent>
          <CardFooter class="flex flex-col items-start gap-3 text-sm text-muted-foreground">
            <Separator />
            <p>
              综合效率 = 轮边机械能 ÷ 直流侧输入能量；三部分损失之和等于二者之差。
              当前结果是牵引能量链评价，不能直接作为整车电池电耗或续航结果。
            </p>
          </CardFooter>
        </Card>
      </div>
    </section>
  </section>
</template>
