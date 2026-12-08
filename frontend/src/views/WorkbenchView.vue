<template>
  <section class="page" :data-module="meta.key">
    <header class="page-head">
      <div>
        <h2>{{ meta.name }}</h2>
        <p class="page-desc">{{ meta.desc }}</p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="open-create" type="button" @click="openCreate">
          登记{{ meta.entity }}
        </button>
        <button class="btn" data-testid="export" type="button" @click="exportRows">
          导出{{ meta.name }}清单
        </button>
      </div>
    </header>

    <div class="stat-row">
      <article v-for="item in stats" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>

    <!-- 人工研判页：摘录接收端（纯文本受理 + 富文本草稿 + 甲乙编排 + 恢复核对） -->
    <ReviewIntakePanel v-if="meta.key === 'review'" @changed="reload" />

    <p class="status-legend">
      <span v-for="item in statusSummary" :key="item.status" class="legend-item">
        {{ item.status }}：{{ item.count }}
      </span>
    </p>

    <form class="filter-bar" @submit.prevent="reload">
      <label v-for="field in filterFields" :key="field" class="filter-item">
        <span>{{ field }}</span>
        <input v-model="filters[field]" :data-testid="`filter-${field}`" :placeholder="`按${field}检索`" />
      </label>
      <button class="btn" data-testid="query" type="submit">查询</button>
      <button class="btn ghost" data-testid="reset" type="button" @click="resetFilters">重置条件</button>
    </form>

    <div class="table-scroll"><table class="data-table">
      <thead>
        <tr>
          <th v-for="column in meta.fields" :key="column">{{ column }}</th>
          <th>当前状态</th>
          <th>可执行动作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="String(row.id)" :data-testid="`row-${row.id}`" :data-status="String(row.status)">
          <td v-for="column in meta.fields" :key="column" :class="{ 'preserve-cell': isLongField(column) }">{{ row[column] ?? '—' }}</td>
          <td>{{ row.status }}</td>
          <td class="row-actions">
            <template v-if="meta.key === 'feedback'">
              <button
                class="link copy-link"
                type="button"
                :data-testid="`copy-feedback-${row.id}`"
                :data-record-id="row.id"
                @click="copyFeedback(row)"
              >
                复制原文
              </button>
              <button
                class="link"
                type="button"
                :data-testid="`open-feedback-${row.id}`"
                @click="openFeedbackDetail(row)"
              >
                打开原文
              </button>
              <span
                v-if="copyStates[Number(row.id)]?.message"
                class="row-copy-state"
                :class="copyStates[Number(row.id)]?.ok ? 'copy-ok' : copyStates[Number(row.id)]?.showFallback ? 'copy-warn' : 'copy-info'"
                :data-testid="`row-copy-status-${row.id}`"
                :data-record-id="row.id"
              >
                {{ copyStates[Number(row.id)]?.message }}
              </span>
              <div
                v-if="copyStates[Number(row.id)]?.showFallback && copyStates[Number(row.id)]?.fallbackText"
                class="row-fallback"
                :data-testid="`row-copy-fallback-${row.id}`"
              >
                <textarea
                  class="row-fallback-text preserve-lines"
                  readonly
                  rows="5"
                  :value="copyStates[Number(row.id)]?.fallbackText"
                  :data-testid="`row-copy-fallback-text-${row.id}`"
                  aria-label="本笔反馈的备用纯文本"
                ></textarea>
                <div class="row-fallback-actions">
                  <button
                    class="btn small"
                    type="button"
                    :data-testid="`row-copy-select-${row.id}`"
                    @click="selectRowFallback(Number(row.id))"
                  >
                    全选本笔文本
                  </button>
                  <button
                    class="btn small primary"
                    type="button"
                    :data-testid="`row-copy-retry-${row.id}`"
                    @click="copyFeedback(row)"
                  >
                    重试复制
                  </button>
                </div>
              </div>
            </template>
            <button
              v-for="action in meta.actions"
              :key="action"
              class="link"
              type="button"
              :data-testid="`action-${row.id}-${action}`"
              @click="runAction(action, row)"
            >
              {{ action }}
            </button>
          </td>
        </tr>
        <tr v-if="!rows.length">
          <td :colspan="meta.fields.length + 2" class="empty-state">
            暂无{{ meta.name }}数据，可先登记{{ meta.entity }}
          </td>
        </tr>
      </tbody>
    </table></div>

    <!-- 标注反馈页：复制结果同步到摘录清单，回执指向本次编号 -->
    <ExcerptRegistry v-if="meta.key === 'feedback'" surface="feedback-workbench" />

    <div v-if="showCreate" class="modal-backdrop" data-testid="create-modal">
      <form class="modal" @submit.prevent="submitCreate">
        <h3>登记{{ meta.entity }}</h3>
        <label v-for="field in meta.fields" :key="field" class="create-field">
          <span>{{ field }}</span>
          <textarea
            v-if="isLongField(field)"
            v-model="createValues[field]"
            rows="3"
            :data-testid="`create-${field}`"
            :required="meta.fields.slice(0, 3).includes(field)"
          ></textarea>
          <input
            v-else
            v-model="createValues[field]"
            :data-testid="`create-${field}`"
            :required="meta.fields.slice(0, 3).includes(field)"
          />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" data-testid="submit-create" type="submit" :disabled="creating">
            {{ creating ? '提交中…' : meta.key === 'review' ? '提交研判记录' : '确认登记' }}
          </button>
        </div>
      </form>
    </div>

    <!-- 反馈原文详情：按选中反馈复制，真实文字与段落，不含控件/复核信息 -->
    <div
      v-if="detailRow"
      class="modal-backdrop"
      data-testid="feedback-detail-modal"
      @click.self="closeDetail"
    >
      <div class="modal feedback-detail-modal" role="dialog" aria-modal="true" :aria-label="`反馈原文 ${rowLabel(detailRow)}`">
        <h3>反馈原文 · {{ rowLabel(detailRow) }}</h3>
        <p class="detail-meta">
          {{ detailRow['舆情编号'] || '—' }} ｜ 标注人：{{ detailRow['标注人'] || '—' }} ｜
          {{ detailRow['标注日期'] || '' }}
        </p>
        <pre class="feedback-original preserve-lines" data-testid="feedback-detail-text">{{ rowOriginalText(detailRow) }}</pre>

        <div
          class="copy-state"
          :class="{ 'state-ok': detailState?.ok, 'state-warn': detailState?.showFallback }"
          role="status"
          aria-live="polite"
          :data-testid="`copy-status-${detailRow.id}`"
          :data-record-id="detailRow.id"
        >
          <template v-if="detailState?.phase === 'copying'">正在复制 {{ rowLabel(detailRow) }}…</template>
          <template v-else-if="detailState?.message">{{ detailState.message }}</template>
          <template v-else>点击下方按钮，按本条反馈复制纯文本原文（保留段落换行，不含页面控件与复核信息）。</template>
        </div>

        <div
          v-if="detailState?.showFallback && detailState.fallbackText"
          class="fallback-box"
          :data-testid="`copy-fallback-${detailRow.id}`"
        >
          <p class="fallback-title">
            剪贴板授权被拒绝或自动复制不可用：以下仅为{{ rowLabel(detailRow) }}的本笔文本备用操作，
            不包含其他反馈的回执。
          </p>
          <textarea
            ref="fallbackArea"
            class="fallback-textarea preserve-lines"
            readonly
            rows="8"
            :value="detailState.fallbackText"
            :data-testid="`copy-fallback-text-${detailRow.id}`"
          ></textarea>
          <div class="fallback-actions">
            <button class="btn" type="button" :data-testid="`copy-fallback-select-${detailRow.id}`" @click="selectFallbackText">
              全选本笔文本
            </button>
            <button class="btn" type="button" :data-testid="`copy-fallback-copy-${detailRow.id}`" @click="fallbackExecCopy">
              用备用通道复制
            </button>
            <button class="btn primary" type="button" :data-testid="`copy-retry-${detailRow.id}`" @click="copyFeedback(detailRow)">
              重试复制
            </button>
          </div>
        </div>

        <div class="page-actions modal-actions">
          <button class="btn primary" type="button" data-testid="detail-copy-button" @click="copyFeedback(detailRow)">
            按选中反馈复制原文
          </button>
          <button class="btn" type="button" data-testid="detail-close" @click="closeDetail">关闭</button>
        </div>
      </div>
    </div>

    <footer class="page-foot">
      <span>共 {{ total }} 条{{ meta.name }}记录</span>
      <span v-if="errorMessage" class="error-text">{{ errorMessage }}</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import {
  createEntry,
  downloadEntries,
  listEntries,
  moduleMeta,
  runAction as applyAction,
} from '@/api/backend-service'
import { syncCopy } from '@/api/excerpts'
import { reloadBoard } from '@/composables/useExcerptBoard'
import { copyPlainText, legacyCopyPlainText, type PlainCopyResult } from '@/utils/clipboard'
import type { EntryRow } from '@/data/types'
import ExcerptRegistry from '@/components/ExcerptRegistry.vue'
import ReviewIntakePanel from '@/components/ReviewIntakePanel.vue'

const props = defineProps<{ moduleKey: string }>()
const meta = moduleMeta(props.moduleKey)
const rows = ref<EntryRow[]>([])
const total = ref(0)
const errorMessage = ref('')
const filters = ref<Record<string, string>>({})
const filterFields = meta.fields.slice(0, 3)
const showCreate = ref(false)
const creating = ref(false)
const createValues = ref<Record<string, string>>({})
const stats = computed(() => [
  { label: meta.metrics[0], value: total.value },
  { label: meta.metrics[1], value: rows.value.filter((row) => row.status === meta.statuses[1]).length },
  {
    label: meta.metrics[2],
    value: rows.value.filter((row) => row.status === (meta.statuses.includes('已确认') ? '已确认' : meta.statuses[meta.statuses.length - 1])).length,
  },
])
const statusSummary = computed(() =>
  meta.statuses.map((status) => ({
    status,
    count: rows.value.filter((row) => String(row.status) === status).length,
  })),
)

// 长文本字段用多行输入，保证带换行的历史原文可以完整登记/编辑。
const LONG_TEXT_FIELDS = new Set([
  '研判意见', '备注', '原始正文', '复核结论', '处理结果', '结论', '判定说明', '例句', '复核原因', '最新动态',
])
function isLongField(field: string): boolean {
  return LONG_TEXT_FIELDS.has(field)
}

function resetFilters() {
  filters.value = {}
  void reload()
}

async function exportRows() {
  errorMessage.value = ''
  try {
    await downloadEntries(meta.key, filters.value)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '导出失败'
  }
}

function openCreate() {
  createValues.value = Object.fromEntries(meta.fields.map((field) => [field, '']))
  errorMessage.value = ''
  showCreate.value = true
}

async function submitCreate() {
  creating.value = true
  errorMessage.value = ''
  try {
    const result = await createEntry(meta.key, createValues.value)
    if (!result.ok) throw new Error(result.message)
    showCreate.value = false
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '登记失败'
  } finally {
    creating.value = false
  }
}

async function runAction(action: string, row: EntryRow) {
  errorMessage.value = ''
  try {
    const result = await applyAction(meta.key, Number(row.id), action)
    if (!result.ok) throw new Error(result.message)
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '操作失败'
  }
}

let requestNumber = 0
async function reload() {
  const current = ++requestNumber
  errorMessage.value = ''
  try {
    const payload = await listEntries(meta.key, filters.value)
    if (current !== requestNumber) return
    rows.value = payload.items
    total.value = payload.total
  } catch (error) {
    if (current === requestNumber) errorMessage.value = error instanceof Error ? error.message : '业务列表读取失败'
  }
}

// ---------------------------------------------------------------- 反馈复制
interface RowCopyState {
  phase: 'idle' | 'copying' | 'done'
  ok: boolean
  showFallback: boolean
  message: string
  sourceLabel: string
  token: string
  fallbackText?: string
}

const copyStates = reactive<Record<number, RowCopyState>>({})
const detailRow = ref<EntryRow | null>(null)
const fallbackArea = ref<HTMLTextAreaElement | null>(null)

const detailState = computed<RowCopyState | undefined>(() =>
  detailRow.value ? copyStates[Number(detailRow.value.id)] : undefined,
)

/** 取一条反馈的真实原文：优先专用正文字段，兼容没有新字段的历史记录。 */
function rowOriginalText(row: EntryRow): string {
  const direct = row['反馈原文'] ?? row['原文'] ?? row['反馈内容']
  if (typeof direct === 'string' && direct.trim()) return direct
  const candidates = [row['原始正文'], row['研判意见'], row['备注'], row['人工标注']]
  const found = candidates.find((value) => typeof value === 'string' && value.trim())
  return typeof found === 'string' ? found : ''
}

function rowLabel(row: EntryRow): string {
  return `标注记录 #${Number(row.id)}`
}

function openFeedbackDetail(row: EntryRow) {
  detailRow.value = row
}

function closeDetail() {
  detailRow.value = null
}

async function reportCopySync(row: EntryRow, text: string, label: string, result: PlainCopyResult, outcome: string) {
  try {
    await syncCopy({
      source_ref: `feedback:${Number(row.id)}`,
      source_label: label,
      text,
      source_surface: 'feedback-workbench',
      source_module: 'feedback',
      inbox_ref: typeof row['舆情编号'] === 'string' ? row['舆情编号'] : undefined,
      author: typeof row['标注人'] === 'string' ? row['标注人'] : undefined,
      request_token: result.token,
      outcome,
      channel: result.channel,
    })
    // 清单刷新失败不影响剪贴板结果；回执本身已带编号。
    await reloadBoard()
  } catch {
    /* 同步失败时行内回执仍标明本笔编号 */
  }
}

async function copyFeedback(row: EntryRow) {
  const id = Number(row.id)
  const label = rowLabel(row)
  const text = rowOriginalText(row)
  if (!text) {
    copyStates[id] = {
      phase: 'done', ok: false, showFallback: false,
      message: `${label} 没有可复制的原文`, sourceLabel: label, token: '',
    }
    return
  }
  // 每个编号一个独立状态槽：旧请求晚完成也只写回它自己的编号，绝不覆盖当前反馈。
  copyStates[id] = {
    phase: 'copying', ok: false, showFallback: false,
    message: `正在复制 ${label}…`, sourceLabel: label, token: '',
  }
  const result = await copyPlainText(text)

  if (result.ok) {
    copyStates[id] = {
      phase: 'done', ok: true, showFallback: false,
      message: `已复制 ${label} 的真实原文（纯文本${result.channel === 'exec-command' ? '·备用通道' : ''}，段落换行保留），可直接粘贴到外部编辑器`,
      sourceLabel: label, token: result.token,
    }
    void reportCopySync(row, text, label, result, 'success')
    return
  }

  // 授权被拒绝或通道不可用：只提供本笔文本备用操作，不显示复制成功。
  copyStates[id] = {
    phase: 'done', ok: false, showFallback: true,
    message:
      result.outcome === 'denied'
        ? `剪贴板授权被拒绝，未能写入剪贴板；已提供 ${label} 的本笔文本备用操作`
        : `自动复制被浏览器阻止；已提供 ${label} 的本笔文本备用操作`,
    sourceLabel: label,
    token: result.token,
    fallbackText: text,
  }
  void reportCopySync(row, text, label, result, result.outcome)
}

function selectFallbackText() {
  const area = fallbackArea.value
  if (!area) return
  area.focus()
  area.select()
  area.setSelectionRange(0, area.value.length)
}

function selectRowFallback(id: number) {
  const area = document.querySelector<HTMLTextAreaElement>(`[data-testid="row-copy-fallback-text-${id}"]`)
  if (!area) return
  area.focus()
  area.select()
  area.setSelectionRange(0, area.value.length)
}

function fallbackExecCopy() {
  const state = detailState.value
  const row = detailRow.value
  if (!state || !state.fallbackText || !row) return
  const ok = legacyCopyPlainText(state.fallbackText)
  const id = Number(row.id)
  if (ok) {
    copyStates[id] = {
      ...state,
      phase: 'done', ok: true, showFallback: true,
      message: `已通过备用通道复制 ${rowLabel(row)} 的本笔原文（纯文本，换行保留）`,
    }
  } else {
    copyStates[id] = {
      ...state,
      phase: 'done', ok: false, showFallback: true,
      message: `备用通道仍被阻止，请在文本框中全选后按 Ctrl+C 复制 ${rowLabel(row)}`,
    }
  }
}

onMounted(reload)
</script>

<style scoped>
.preserve-cell { white-space: pre-wrap; word-break: break-word; min-width: 12em; }
.row-copy-state { flex-basis: 100%; font-size: 12px; line-height: 1.5; }
.copy-ok { color: #166534; }
.copy-warn { color: #b42318; }
.copy-info { color: var(--muted); }
.feedback-detail-modal { width: min(720px, 100%); }
.detail-meta { color: var(--muted); font-size: 12px; margin: 4px 0 12px; }
.feedback-original {
  margin: 0 0 12px;
  max-height: 46vh;
  overflow: auto;
  background: #f8faf9;
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 12px 14px;
  font-family: inherit;
  font-size: 14px;
  line-height: 1.8;
  white-space: pre-wrap;
  word-break: break-word;
}
.copy-state {
  font-size: 13px;
  border-radius: 8px;
  padding: 8px 10px;
  background: #f1f5f9;
  color: #334155;
  margin-bottom: 10px;
}
.copy-state.state-ok { background: #f0fdf4; color: #166534; border: 1px solid #bbf7d0; }
.copy-state.state-warn { background: #fef3f2; color: #b42318; border: 1px solid #fecdca; }
.fallback-box { border: 1px dashed #d97706; background: #fffbeb; border-radius: 8px; padding: 10px; margin-bottom: 12px; }
.fallback-title { margin: 0 0 8px; font-size: 12px; color: #92400e; line-height: 1.6; }
.fallback-textarea {
  width: 100%;
  border: 1px solid #d6b27a;
  border-radius: 6px;
  padding: 8px;
  font: inherit;
  font-size: 13px;
  line-height: 1.7;
  resize: vertical;
  background: #fff;
}
.fallback-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
.modal-actions { justify-content: flex-end; }
.create-field textarea {
  width: 100%;
  box-sizing: border-box;
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 8px;
  font: inherit;
  line-height: 1.6;
  resize: vertical;
}
</style>
