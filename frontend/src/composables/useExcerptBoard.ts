/** 摘录清单的共享响应式状态：发送端复制同步与接收端收稿后都刷新同一份清单。 */
import { ref } from 'vue'

import { fetchBoard, type ExcerptBoard } from '@/api/excerpts'

export const excerptBoard = ref<ExcerptBoard | null>(null)
export const boardError = ref('')

let inflight: Promise<void> | null = null

export function reloadBoard(): Promise<void> {
  if (inflight) return inflight
  inflight = fetchBoard()
    .then((data) => {
      excerptBoard.value = data
      boardError.value = ''
    })
    .catch((error: unknown) => {
      boardError.value = error instanceof Error ? error.message : '摘录清单读取失败'
    })
    .finally(() => {
      inflight = null
    })
  return inflight
}
