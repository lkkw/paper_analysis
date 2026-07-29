<script setup lang="ts">
import { CheckCircle2Icon } from '@lucide/vue'

import {
  Alert,
  AlertAction,
  AlertDescription,
  AlertTitle,
} from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogDescription,
  DialogHeader,
  DialogScrollContent,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog'

withDefaults(defineProps<{
  notices: string[]
  title?: string
}>(), {
  title: '数据处理提示',
})
</script>

<template>
  <Alert v-if="notices.length">
    <CheckCircle2Icon />
    <AlertTitle class="flex flex-wrap items-center gap-2">
      {{ title }}
      <Badge variant="secondary">{{ notices.length }} 项</Badge>
    </AlertTitle>
    <AlertDescription>
      {{ notices.length === 1 ? notices[0] : `已完成 ${notices.length} 项自动识别或格式处理。` }}
    </AlertDescription>

    <AlertAction v-if="notices.length > 1">
      <Dialog>
        <DialogTrigger as-child>
          <Button variant="ghost" size="sm">
            查看全部
          </Button>
        </DialogTrigger>
        <DialogScrollContent class="sm:max-w-xl">
          <DialogHeader>
            <DialogTitle>{{ title }}</DialogTitle>
            <DialogDescription>
              以下记录说明系统在读取文件时完成的自动识别和格式转换。
            </DialogDescription>
          </DialogHeader>

          <ol class="flex flex-col gap-3">
            <li
              v-for="(notice, index) in notices"
              :key="notice"
              class="flex items-start gap-3 rounded-lg border p-3"
            >
              <Badge variant="outline">{{ index + 1 }}</Badge>
              <p class="text-sm leading-relaxed">{{ notice }}</p>
            </li>
          </ol>
        </DialogScrollContent>
      </Dialog>
    </AlertAction>
  </Alert>
</template>
