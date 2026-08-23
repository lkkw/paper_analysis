<script setup lang="ts">
import { defineAsyncComponent } from 'vue'
import { useAnalysisStore } from '@/composables/useAnalysisStore'
import { useDemandAnalysis } from '@/composables/useDemandAnalysis'
import { ActivityIcon, FileSpreadsheetIcon, CalculatorIcon, CheckCircle2Icon, UploadIcon } from '@lucide/vue'
import ProcessingNotices from '@/components/ProcessingNotices.vue'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { Field, FieldDescription, FieldError, FieldGroup, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Separator } from '@/components/ui/separator'
import { Spinner } from '@/components/ui/spinner'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'

const CycleDemandChart = defineAsyncComponent(
  () => import('@/components/charts/CycleDemandChart.vue'),
)
const MotorPointChart = defineAsyncComponent(
  () => import('@/components/charts/MotorPointChart.vue'),
)

const {
  selectedFile,
  cycle,
  uploading,
  analyzing,
  vehicle,
  result,
  summaryCards,
  vehicleErrors,
  validVehicleParameters,
  backendReady,
} = useAnalysisStore()
const { onFileChange, uploadCycle, analyze } = useDemandAnalysis()
</script>

<template>
  <section class="flex flex-col gap-6">
    <Alert>
      <ActivityIcon />
      <AlertTitle>第一阶段计算边界</AlertTitle>
      <AlertDescription>
        只计算机械需求、高负荷点和能量集中区域，不需要电机效率 MAP，也不计算电耗或续航。
      </AlertDescription>
    </Alert>

    <div class="grid items-stretch gap-6 lg:grid-cols-[0.9fr_1.1fr]">
      <Card>
        <CardHeader>
          <CardTitle class="flex items-center gap-2">
            <FileSpreadsheetIcon />
            1. 上传工况
          </CardTitle>
          <CardDescription>
            支持英文或中文时间—车速表头，系统会自动识别字段和常见单位。
          </CardDescription>
        </CardHeader>
        <CardContent class="flex flex-col gap-5">
          <FieldGroup>
            <Field :data-disabled="uploading || analyzing || !backendReady ? true : undefined">
              <FieldLabel for="cycle-file">工况 CSV/XLSX 文件</FieldLabel>
              <Input
                id="cycle-file"
                class="h-20 py-6"
                type="file"
                :disabled="uploading || analyzing || !backendReady"
                accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                @change="onFileChange"
              />
              <FieldDescription>
                CSV 或 XLSX 首个工作表：time_s,speed_kmh 或 时间(s),车速(km/h)。
                单文件不超过 5 MB。
              </FieldDescription>
            </Field>
          </FieldGroup>

          <Alert v-if="cycle">
            <CheckCircle2Icon />
            <AlertTitle>{{ cycle.file_name }}</AlertTitle>
            <AlertDescription>
              已读取 {{ cycle.sample_count }} 个点，持续 {{ cycle.duration_s.toFixed(0) }} s，
              行驶 {{ cycle.distance_km.toFixed(3) }} km。
            </AlertDescription>
          </Alert>

          <ProcessingNotices
            :notices="cycle?.warnings ?? []"
            title="工况数据处理提示"
          />
        </CardContent>
        <CardFooter class="mt-auto">
          <Button
            class="w-full"
            :disabled="!selectedFile || uploading || analyzing || !backendReady"
            @click="uploadCycle"
          >
            <Spinner v-if="uploading" data-icon="inline-start" />
            <UploadIcon v-else data-icon="inline-start" />
            {{ uploading ? '正在解析工况' : '上传并校验' }}
          </Button>
        </CardFooter>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle class="flex items-center gap-2">
            <CalculatorIcon />
            2. 整车与传动参数
          </CardTitle>
          <CardDescription>
            默认值为典型示例车型参数，可按当前车型修改。
          </CardDescription>
        </CardHeader>
        <CardContent>
          <FieldGroup class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <Field
              :data-invalid="vehicleErrors.mass_kg ? true : undefined"
              :data-disabled="analyzing || !backendReady ? true : undefined"
            >
              <FieldLabel for="mass">整车质量 (kg)</FieldLabel>
              <Input
                id="mass"
                v-model.number="vehicle.mass_kg"
                type="number"
                min="0.001"
                max="100000"
                step="1"
                :disabled="analyzing || !backendReady"
                :aria-invalid="vehicleErrors.mass_kg ? true : undefined"
              />
              <FieldError v-if="vehicleErrors.mass_kg">{{ vehicleErrors.mass_kg }}</FieldError>
            </Field>
            <Field
              :data-invalid="vehicleErrors.frontal_area_m2 ? true : undefined"
              :data-disabled="analyzing || !backendReady ? true : undefined"
            >
              <FieldLabel for="area">迎风面积 (m²)</FieldLabel>
              <Input
                id="area"
                v-model.number="vehicle.frontal_area_m2"
                type="number"
                min="0.001"
                max="20"
                step="0.001"
                :disabled="analyzing || !backendReady"
                :aria-invalid="vehicleErrors.frontal_area_m2 ? true : undefined"
              />
              <FieldError v-if="vehicleErrors.frontal_area_m2">{{ vehicleErrors.frontal_area_m2 }}</FieldError>
            </Field>
            <Field
              :data-invalid="vehicleErrors.drag_coefficient ? true : undefined"
              :data-disabled="analyzing || !backendReady ? true : undefined"
            >
              <FieldLabel for="drag">空气阻力系数</FieldLabel>
              <Input
                id="drag"
                v-model.number="vehicle.drag_coefficient"
                type="number"
                min="0"
                max="2"
                step="0.001"
                :disabled="analyzing || !backendReady"
                :aria-invalid="vehicleErrors.drag_coefficient ? true : undefined"
              />
              <FieldError v-if="vehicleErrors.drag_coefficient">{{ vehicleErrors.drag_coefficient }}</FieldError>
            </Field>
            <Field
              :data-invalid="vehicleErrors.rolling_resistance_coefficient ? true : undefined"
              :data-disabled="analyzing || !backendReady ? true : undefined"
            >
              <FieldLabel for="rolling">滚动阻力系数</FieldLabel>
              <Input
                id="rolling"
                v-model.number="vehicle.rolling_resistance_coefficient"
                type="number"
                min="0"
                max="0.2"
                step="0.0001"
                :disabled="analyzing || !backendReady"
                :aria-invalid="vehicleErrors.rolling_resistance_coefficient ? true : undefined"
              />
              <FieldError v-if="vehicleErrors.rolling_resistance_coefficient">{{ vehicleErrors.rolling_resistance_coefficient }}</FieldError>
            </Field>
            <Field
              :data-invalid="vehicleErrors.wheel_radius_m ? true : undefined"
              :data-disabled="analyzing || !backendReady ? true : undefined"
            >
              <FieldLabel for="radius">轮胎滚动半径 (m)</FieldLabel>
              <Input
                id="radius"
                v-model.number="vehicle.wheel_radius_m"
                type="number"
                min="0.001"
                max="2"
                step="0.001"
                :disabled="analyzing || !backendReady"
                :aria-invalid="vehicleErrors.wheel_radius_m ? true : undefined"
              />
              <FieldError v-if="vehicleErrors.wheel_radius_m">{{ vehicleErrors.wheel_radius_m }}</FieldError>
            </Field>
            <Field
              :data-invalid="vehicleErrors.gear_ratio ? true : undefined"
              :data-disabled="analyzing || !backendReady ? true : undefined"
            >
              <FieldLabel for="ratio">减速比</FieldLabel>
              <Input
                id="ratio"
                v-model.number="vehicle.gear_ratio"
                type="number"
                min="0.001"
                max="100"
                step="0.001"
                :disabled="analyzing || !backendReady"
                :aria-invalid="vehicleErrors.gear_ratio ? true : undefined"
              />
              <FieldError v-if="vehicleErrors.gear_ratio">{{ vehicleErrors.gear_ratio }}</FieldError>
            </Field>
            <Field
              :data-invalid="vehicleErrors.reducer_efficiency ? true : undefined"
              :data-disabled="analyzing || !backendReady ? true : undefined"
            >
              <FieldLabel for="efficiency">减速器机械效率</FieldLabel>
              <Input
                id="efficiency"
                v-model.number="vehicle.reducer_efficiency"
                type="number"
                min="0.001"
                max="1"
                step="0.001"
                :disabled="analyzing || !backendReady"
                :aria-invalid="vehicleErrors.reducer_efficiency ? true : undefined"
              />
              <FieldError v-if="vehicleErrors.reducer_efficiency">{{ vehicleErrors.reducer_efficiency }}</FieldError>
            </Field>
            <Field
              :data-invalid="vehicleErrors.road_grade_pct ? true : undefined"
              :data-disabled="analyzing || !backendReady ? true : undefined"
            >
              <FieldLabel for="grade">道路坡度 (%)</FieldLabel>
              <Input
                id="grade"
                v-model.number="vehicle.road_grade_pct"
                type="number"
                min="-50"
                max="50"
                step="0.1"
                :disabled="analyzing || !backendReady"
                :aria-invalid="vehicleErrors.road_grade_pct ? true : undefined"
              />
              <FieldError v-if="vehicleErrors.road_grade_pct">{{ vehicleErrors.road_grade_pct }}</FieldError>
            </Field>
            <Field
              :data-invalid="vehicleErrors.rotating_mass_factor ? true : undefined"
              :data-disabled="analyzing || !backendReady ? true : undefined"
            >
              <FieldLabel for="rotating">旋转质量系数</FieldLabel>
              <Input
                id="rotating"
                v-model.number="vehicle.rotating_mass_factor"
                type="number"
                min="1"
                max="2"
                step="0.01"
                :disabled="analyzing || !backendReady"
                :aria-invalid="vehicleErrors.rotating_mass_factor ? true : undefined"
              />
              <FieldError v-if="vehicleErrors.rotating_mass_factor">{{ vehicleErrors.rotating_mass_factor }}</FieldError>
            </Field>
          </FieldGroup>
        </CardContent>
        <CardFooter class="mt-auto">
          <Button
            class="w-full"
            :disabled="!cycle || analyzing || uploading || !validVehicleParameters || !backendReady"
            @click="analyze"
          >
            <Spinner v-if="analyzing" data-icon="inline-start" />
            <CalculatorIcon v-else data-icon="inline-start" />
            {{ analyzing ? '正在计算' : '开始工况需求分析' }}
          </Button>
        </CardFooter>
      </Card>
    </div>

    <section id="analysis-results" class="scroll-mt-6">
      <Empty v-if="!result" class="border bg-background py-16">
        <EmptyHeader class="max-w-md">
          <EmptyMedia variant="icon">
            <ActivityIcon />
          </EmptyMedia>
          <EmptyTitle class="text-xl">等待工况需求计算</EmptyTitle>
          <EmptyDescription class="text-base mt-2 text-wrap">
            上传有效 CSV 并确认整车参数后，计算结果将在这里显示。
          </EmptyDescription>
        </EmptyHeader>
      </Empty>

      <div v-else class="flex flex-col gap-6">
        <div class="flex flex-col gap-2">
          <p class="text-sm font-medium text-primary">分析完成</p>
          <h2 class="text-2xl font-semibold tracking-tight">工况需求分析结果</h2>
          <p class="text-sm text-muted-foreground">{{ result.scope }}</p>
        </div>

        <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card v-for="item in summaryCards" :key="item.label">
            <CardHeader>
              <CardDescription>{{ item.label }}</CardDescription>
              <CardTitle class="text-3xl">
                {{ item.value }}
                <span class="text-sm font-normal text-muted-foreground">{{ item.unit }}</span>
              </CardTitle>
            </CardHeader>
          </Card>
        </div>

        <div class="grid gap-6 xl:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>车速与电机机械功率</CardTitle>
              <CardDescription>功率为负表示车辆处于机械制动需求状态。</CardDescription>
            </CardHeader>
            <CardContent>
              <CycleDemandChart :points="result.points" />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
            <CardTitle>电机需求运行点</CardTitle>
            <CardDescription>
                每个圆点代表一个逐秒采样；颜色区分驱动与制动状态，
                重叠越密集表示该运行区域出现越频繁。
            </CardDescription>
            </CardHeader>
            <CardContent>
              <MotorPointChart :points="result.points" />
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>主要机械能耗工况点</CardTitle>
            <CardDescription>
              按每个时间区间的牵引机械能排序，用于识别电机应重点覆盖的区域。
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>时间</TableHead>
                  <TableHead>车速</TableHead>
                  <TableHead>电机转速</TableHead>
                  <TableHead>电机转矩</TableHead>
                  <TableHead>机械能</TableHead>
                  <TableHead class="text-right">占比</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                <TableRow v-for="point in result.top_energy_points" :key="point.time_s">
                  <TableCell>{{ point.time_s.toFixed(0) }} s</TableCell>
                  <TableCell>{{ point.speed_kmh.toFixed(1) }} km/h</TableCell>
                  <TableCell>{{ point.motor_speed_rpm.toFixed(0) }} rpm</TableCell>
                  <TableCell>{{ point.motor_torque_nm.toFixed(2) }} N·m</TableCell>
                  <TableCell>{{ point.energy_kwh.toFixed(5) }} kWh</TableCell>
                  <TableCell class="text-right">{{ point.share_pct.toFixed(2) }}%</TableCell>
                </TableRow>
              </TableBody>
            </Table>
          </CardContent>
          <CardFooter class="flex flex-col items-start gap-3 text-sm text-muted-foreground">
            <Separator />
            <p>
              当前牵引机械能 {{ result.summary.traction_mechanical_energy_kwh.toFixed(3) }} kWh；
              可用制动机械能 {{ result.summary.braking_mechanical_energy_kwh.toFixed(3) }} kWh。
              接入效率 MAP 后才能换算电机输入能量。
            </p>
          </CardFooter>
        </Card>
      </div>
    </section>
  </section>
</template>
