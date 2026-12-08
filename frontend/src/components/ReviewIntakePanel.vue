<template>
  <section class="review-intake" data-testid="review-intake">
    <header class="intake-header">
      <h3>摘录收稿工作台</h3>
      <p>
        接收研判台按条复制的纯文本摘录：拿到的是真实段落，不是控件或复核信息。
        只有点击「提交研判记录」才落库收稿；在下方普通富文本编辑器里手动粘贴只算草稿，不计入平台收稿。
      </p>
    </header>

    <!-- 甲的已签段 / 乙的更正段：同案独立证据，系统编排唯一正式引用 -->
    <div
      v-for="entry in board?.cases ?? []"
      :key="entry.case_id"
      class="case-card"
      :data-testid="`case-card-${entry.case_id}`"
    >
      <div class="case-head">
        <div>
          <strong>{{ entry.title }}</strong>
          <span class="case-ref">{{ entry.case_id }}<template v-if="entry.inbox_ref"> · {{ entry.inbox_ref }}</template></span>
        </div>
        <span v-if="entry.formal_review_id" class="badge badge-ok" data-testid="case-cited">
          已正式引用 → 研判记录 #{{ entry.formal_review_id }}
        </span>
      </div>

      <div class="evidence-grid">
        <article
          v-for="material in entry.materials"
          :key="material.id"
          class="evidence-card"
          :class="{ selected: selectedMaterialId === material.id, cited: !!material.formal_review_id }"
          :data-testid="`evidence-${material.id}`"
          @click="selectMaterial(material.id)"
        >
          <div class="evidence-head">
            <label class="evidence-pick" @click.stop>
              <input
                v-model="selectedMaterialId"
                type="radio"
                name="formal-citation"
                :value="material.id"
                :data-testid="`cite-radio-${material.id}`"
              />
              <span>{{ material.version_label }}</span>
            </label>
            <span class="source-number" data-testid="evidence-source">{{ material.source_label }}</span>
            <span class="badge" :class="badgeClass(material.status)">{{ material.status }}</span>
          </div>
          <pre class="evidence-text preserve-lines" data-testid="evidence-text">{{ material.text }}</pre>
          <ul v-if="material.supplements && material.supplements.length" class="supplement-list">
            <li v-for="item in material.supplements" :key="item.id">
              补校·{{ item.author || '值班员' }}：{{ item.text }}
            </li>
          </ul>
          <div class="supplement-row" @click.stop>
            <input
              v-model="supplementDrafts[material.id]"
              class="supplement-input"
              :data-testid="`supplement-input-${material.id}`"
              placeholder="本段未被正式引用时，作者仍可补校/更正…"
            />
            <button
              class="btn small"
              type="button"
              :data-testid="`supplement-btn-${material.id}`"
              :disabled="supplementingId === material.id"
              @click="doSupplement(material)"
            >
              提交补校
            </button>
          </div>
        </article>
      </div>

      <div class="case-actions">
        <button
          class="btn primary"
          type="button"
          data-testid="continue-case"
          title="签回人只触发继续；系统在沿用旧签与新版接手续办之间自动安排"
          :disabled="continuingCase === entry.case_id"
          @click="doContinue(entry.case_id)"
        >
          {{ continuingCase === entry.case_id ? '系统编排中…' : '继续收稿' }}
        </button>
        <span
          v-if="arrangements[entry.case_id]"
          class="arrangement"
          :class="{ recovered: arrangementsRecovered[entry.case_id] }"
          data-testid="case-arrangement"
        >
          {{ arrangements[entry.case_id] }}
        </span>
      </div>
    </div>

    <!-- 未归入甲/乙案件的其他摘录材料（格式标记样例、相同原文两笔等） -->
    <div v-if="ungroupedMaterials.length" class="card material-library" data-testid="material-library">
      <h4>其他摘录材料（选中后可载入纯文本入口，作为唯一正式引用）</h4>
      <div class="material-library-list">
        <label
          v-for="material in ungroupedMaterials"
          :key="material.id"
          class="library-item"
          :data-testid="`library-item-${material.id}`"
        >
          <input
            v-model="selectedMaterialId"
            type="radio"
            name="formal-citation"
            :value="material.id"
            :data-testid="`cite-radio-${material.id}`"
          />
          <span class="source-number">{{ material.source_label }}</span>
          <span class="badge" :class="badgeClass(material.status)">{{ material.status }}</span>
          <pre class="library-text preserve-lines" data-testid="library-text">{{ material.text }}</pre>
        </label>
      </div>
    </div>

    <!-- 现有研判意见输入框对应的纯文本受理入口 -->
    <div class="intake-form card" data-testid="plain-intake-card">
      <h4>纯文本摘录受理入口</h4>
      <label class="field-label" for="review-plain-textarea">
        <span>研判意见（纯文本，保留段落换行；提交后原文写入研判记录）</span>
        <textarea
          id="review-plain-textarea"
          v-model="intakeText"
          rows="8"
          data-testid="review-plain-textarea"
          placeholder="点击「载入选中摘录」，或把研判台复制的反馈原文粘贴到这里…"
        ></textarea>
      </label>
      <div class="intake-options">
        <label class="option-field"><span>研判人</span>
          <input v-model="reviewer" data-testid="reviewer-input" placeholder="值班员" />
        </label>
        <label class="option-field"><span>研判标签</span>
          <input v-model="labelValue" data-testid="review-label-input" placeholder="待复核" />
        </label>
        <label class="option-field"><span>舆情编号</span>
          <input v-model="inboxRef" data-testid="review-inbox-input" placeholder="INBOX-0007" />
        </label>
      </div>
      <div class="intake-actions">
        <button class="btn" type="button" data-testid="load-selected-excerpt" @click="loadSelected">
          载入选中摘录到纯文本框
        </button>
        <button
          class="btn primary"
          type="button"
          data-testid="review-submit-record"
          :disabled="submitting"
          @click="doSubmitIntake"
        >
          {{ submitting ? '提交中…' : '提交研判记录' }}
        </button>
      </div>
      <p
        v-if="intakeMessage"
        class="intake-message"
        :class="{ error: intakeError }"
        role="status"
        aria-live="polite"
        data-testid="intake-message"
      >
        {{ intakeMessage }}
      </p>
      <div v-if="lastKey" class="recovery-box" data-testid="intake-recovery">
        <span>本次提交归属编号（幂等令牌）：<code data-testid="intake-key">{{ lastKey }}</code></span>
        <span class="recovery-links">
          <button class="link" type="button" data-testid="recover-intake" @click="recoverLast">从收稿入口恢复回执</button>
          <button class="link" type="button" data-testid="refresh-review-entry" @click="refreshReviewEntries">从研判记录列表核对</button>
          <button class="link" type="button" data-testid="refresh-board-entry" @click="reloadBoard()">从摘录清单核对</button>
        </span>
      </div>
    </div>

    <!-- 普通可编辑富文本区域：手动粘贴草稿，不连接收稿 -->
    <div class="rich-card card" data-testid="rich-editor-card">
      <h4>普通编辑器（可编辑富文本 · 手动粘贴草稿）</h4>
      <p class="hint">
        值班员仍可把同一段粘到这里继续排版；该区域不调用收稿接口，
        任何粘贴都按纯文本插入（字面格式标记不会被渲染、执行或导航），也不能认作本平台收稿。
      </p>
      <div
        ref="richEditor"
        class="rich-editor preserve-lines"
        contenteditable="true"
        role="textbox"
        aria-multiline="true"
        data-testid="review-rich-editor"
        @paste="onRichPaste"
        @input="onRichInput"
      ></div>
      <div class="rich-actions">
        <button class="btn ghost small" type="button" data-testid="rich-clear" @click="clearRich">清空草稿</button>
        <span class="rich-state" data-testid="rich-state">{{ richLength }} 字 · 仅本地草稿，未提交收稿</span>
      </div>
    </div>

    <!-- 恢复入口之一：实际落库的研判记录 -->
    <div class="review-records card" data-testid="intake-review-records">
      <div class="records-head">
        <h4>研判记录落库核对</h4>
        <button class="btn ghost small" type="button" data-testid="reload-intake-reviews" @click="loadReviewRows">刷新研判列表</button>
      </div>
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr><th>编号</th><th>舆情编号</th><th>研判人</th><th>研判意见（采用文字）</th><th>正式引用</th><th>状态</th></tr>
          </thead>
          <tbody>
            <tr v-for="row in reviewRows" :key="String(row.id)" :data-testid="`intake-review-row-${row.id}`">
              <td>#{{ row.id }}</td>
              <td>{{ row['舆情编号'] ?? '—' }}</td>
              <td>{{ row['研判人'] ?? '—' }}</td>
              <td class="opinion-cell preserve-lines" data-testid="intake-review-opinion">{{ row['研判意见'] ?? '—' }}</td>
              <td>{{ row['引用摘录编号'] || '—' }}</td>
              <td>{{ row.status }}</td>
            </tr>
            <tr v-if="!reviewRows.length"><td colspan="6" class="empty-state">暂无研判记录</td></tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { listEntries } from '@/api/backend-service'
import {
  continueCase,
  fetchIntakeOperation,
  submitIntake,
  supplementMaterial,
  type ExcerptMaterial,
  type IntakeResult,
} from '@/api/excerpts'
import type { EntryRow } from '@/data/types'
import { excerptBoard, reloadBoard } from '@/composables/useExcerptBoard'

const emit = defineEmits<{ (event: 'changed'): void }>()

const board = excerptBoard

// 未分组材料（如字面格式标记样例、相同原文两笔）也能在纯文本入口被选为唯一引用。
const ungroupedMaterials = computed<ExcerptMaterial[]>(() =>
  (board.value?.materials ?? []).filter((material) => !material.case_id),
)

const selectedMaterialId = ref('')
const intakeText = ref('')
const reviewer = ref('值班员')
const labelValue = ref('待复核')
const inboxRef = ref('')
const submitting = ref(false)
const intakeMessage = ref('')
const intakeError = ref(false)
const lastKey = ref('')

const continuingCase = ref('')
const arrangements = ref<Record<string, string>>({})
const arrangementsRecovered = ref<Record<string, boolean>>({})

const supplementDrafts = ref<Record<string, string>>({})
const supplementingId = ref('')

const richEditor = ref<HTMLDivElement | null>(null)
const richLength = ref(0)

const reviewRows = ref<EntryRow[]>([])

function badgeClass(status: string): string {
  if (status === '已正式引用') return 'badge-ok'
  if (status === '留存证据' || status === '已补校') return 'badge-warn'
  return 'badge-muted'
}

function selectMaterial(id: string) {
  selectedMaterialId.value = id
}

function loadSelected() {
  const material = board.value?.materials.find((item) => item.id === selectedMaterialId.value)
  if (!material) {
    intakeError.value = true
    intakeMessage.value = '请先在上方选择一段摘录（甲的已签段或乙的更正段）'
    return
  }
  intakeText.value = material.text
  if (!inboxRef.value) inboxRef.value = material.inbox_ref || ''
  intakeError.value = false
  intakeMessage.value = `已载入 ${material.source_label} 的原文（${material.text.split('\n').length} 段），核对无误后点击「提交研判记录」`
}

function makeKey(prefix: string): string {
  return `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`
}

async function loadReviewRows() {
  try {
    const page = await listEntries('review')
    reviewRows.value = page.items.slice().sort((a, b) => Number(b.id) - Number(a.id)).slice(0, 20)
  } catch {
    // 列表读取失败不阻塞收稿；页脚通用表格仍会展示错误。
  }
}

function refreshReviewEntries() {
  emit('changed')
  void loadReviewRows()
  void reloadBoard()
}

async function refreshAfterCommit(result: IntakeResult) {
  await Promise.all([reloadBoard(), loadReviewRows()])
  emit('changed')
  if (result.material?.id) selectedMaterialId.value = result.material.id
}

async function tryRecover(key: string, manual = false): Promise<IntakeResult | null> {
  try {
    const operation = await fetchIntakeOperation(key)
    const result = operation.operation.response
    intakeError.value = false
    intakeMessage.value = `已从收稿入口恢复该提交（归属编号 ${key}）：${result.message}`
    await refreshAfterCommit(result)
    return result
  } catch {
    if (manual) {
      intakeError.value = true
      intakeMessage.value = `未查到幂等编号 ${key} 的回执，请用「研判记录列表」或「摘录清单」两个入口核对实际落库文字`
    }
    return null
  }
}

async function doSubmitIntake() {
  intakeError.value = false
  intakeMessage.value = ''
  const text = intakeText.value
  if (!text.trim()) {
    intakeError.value = true
    intakeMessage.value = '纯文本框为空：请先载入选中摘录，或粘贴反馈原文后再提交'
    return
  }
  const key = makeKey('intake')
  lastKey.value = key
  submitting.value = true
  try {
    const result = await submitIntake({
      material_id: selectedMaterialId.value || undefined,
      text,
      reviewer: reviewer.value || '值班员',
      label: labelValue.value || '待复核',
      inbox_ref: inboxRef.value || undefined,
      idempotency_key: key,
    })
    intakeMessage.value = `${result.message}${result.recovered ? '（按同一编号恢复，未重复落库）' : ''}`
    intakeText.value = ''
    selectedMaterialId.value = ''
    await refreshAfterCommit(result)
  } catch (error) {
    // 发送端未见回执时，可能提交已经落库：先用幂等键恢复，再让两个列表入口可核对。
    const recovered = await tryRecover(key)
    if (!recovered) {
      intakeError.value = true
      intakeMessage.value = `提交未确认：${error instanceof Error ? error.message : '网络异常'}。可点「从收稿入口恢复回执」，或刷新研判记录/摘录清单核对。`
    }
  } finally {
    submitting.value = false
  }
}

async function recoverLast() {
  if (!lastKey.value) {
    intakeError.value = true
    intakeMessage.value = '还没有本次提交的归属编号'
    return
  }
  await tryRecover(lastKey.value, true)
}

async function doContinue(caseId: string) {
  continuingCase.value = caseId
  const key = makeKey('continue')
  try {
    const result = await continueCase(caseId, '签回人', key)
    arrangements.value[caseId] = result.arrangement || result.message
    arrangementsRecovered.value[caseId] = !!result.recovered
    intakeError.value = false
    intakeMessage.value = result.message
    if (result.review?.id) {
      lastKey.value = result.idempotency_key || key
    }
    await refreshAfterCommit(result)
  } catch (error) {
    arrangements.value[caseId] = `继续收稿失败：${error instanceof Error ? error.message : '请重试'}`
    arrangementsRecovered.value[caseId] = false
  } finally {
    continuingCase.value = ''
  }
}

async function doSupplement(material: ExcerptMaterial) {
  const text = (supplementDrafts.value[material.id] || '').trim()
  if (!text) return
  supplementingId.value = material.id
  try {
    const result = await supplementMaterial(material.id, text, material.author || '值班员')
    supplementDrafts.value[material.id] = ''
    await reloadBoard()
    intakeMessage.value = result.message
    intakeError.value = false
  } catch (error) {
    intakeError.value = true
    intakeMessage.value = `补校失败：${error instanceof Error ? error.message : '请重试'}`
  } finally {
    supplementingId.value = ''
  }
}

/** 富文本区域粘贴：拦截默认 HTML 解析，只插入 text/plain 原文。 */
function onRichPaste(event: ClipboardEvent) {
  event.preventDefault()
  const plain = event.clipboardData?.getData('text/plain') ?? ''
  const editor = richEditor.value
  if (!editor) return
  editor.focus()
  const selection = window.getSelection()
  if (selection && selection.rangeCount > 0) {
    const range = selection.getRangeAt(0)
    range.deleteContents()
    const node = document.createTextNode(plain)
    range.insertNode(node)
    range.setStartAfter(node)
    range.collapse(true)
    selection.removeAllRanges()
    selection.addRange(range)
  } else {
    editor.appendChild(document.createTextNode(plain))
  }
  richLength.value = (editor.innerText ?? editor.textContent ?? '').length
}

function onRichInput() {
  const editor = richEditor.value
  richLength.value = (editor?.innerText ?? editor?.textContent ?? '').length
}

function clearRich() {
  if (richEditor.value) richEditor.value.textContent = ''
  richLength.value = 0
}

onMounted(() => {
  void reloadBoard()
  void loadReviewRows()
})
</script>

<style scoped>
.review-intake { display: grid; gap: 16px; margin: 18px 0; }
.intake-header h3 { margin: 0 0 6px; font-size: 19px; }
.intake-header p { margin: 0; color: var(--muted); font-size: 13px; line-height: 1.7; }
.card, .case-card { background: #fff; border: 1px solid var(--border); border-radius: 12px; padding: 16px; }
.case-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; flex-wrap: wrap; }
.case-head strong { font-size: 15px; }
.case-ref { display: block; color: var(--muted); font-size: 12px; font-family: monospace; margin-top: 2px; }
.evidence-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 12px; margin-top: 12px; }
.evidence-card { border: 1px solid var(--border); border-radius: 10px; padding: 12px; background: #fbfcfd; cursor: pointer; transition: border-color .15s, box-shadow .15s; }
.evidence-card.selected { border-color: var(--brand); box-shadow: 0 0 0 2px rgb(31 111 235 / 18%); }
.evidence-card.cited { background: #f2f8f5; border-color: #86b7a3; }
.evidence-head { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 12px; }
.evidence-pick { display: flex; align-items: center; gap: 6px; font-weight: 700; }
.source-number { color: #173c32; font-weight: 700; }
.badge { margin-left: auto; border-radius: 999px; padding: 1px 10px; font-size: 12px; white-space: nowrap; }
.badge-ok { background: #dcfce7; color: #166534; }
.badge-warn { background: #fef3c7; color: #92400e; }
.badge-muted { background: #e5e7eb; color: #4b5563; }
.evidence-text {
  margin: 8px 0; font-family: inherit; font-size: 13px; line-height: 1.75;
  background: #fff; border: 1px dashed var(--border); border-radius: 6px; padding: 10px;
  max-height: 260px; overflow: auto;
}
.preserve-lines { white-space: pre-wrap; word-break: break-word; }
.supplement-list { margin: 6px 0; padding-left: 18px; font-size: 12px; color: #7c2d12; display: grid; gap: 2px; }
.supplement-row { display: flex; gap: 6px; margin-top: 8px; }
.supplement-input { flex: 1; min-width: 0; font-size: 12px; padding: 6px 8px; border: 1px solid var(--border); border-radius: 6px; }
.btn.small { min-height: 32px; padding: 4px 10px; font-size: 12px; }
.case-actions { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-top: 12px; }
.arrangement { font-size: 13px; color: #173c32; background: #e6ede7; border-radius: 6px; padding: 6px 10px; flex: 1; min-width: 240px; }
.arrangement.recovered { background: #e0f2fe; color: #075985; }
.intake-form h4, .rich-card h4, .records-head h4, .material-library h4 { margin: 0 0 10px; font-size: 15px; }
.material-library-list { display: grid; gap: 8px; }
.library-item {
  display: grid;
  grid-template-columns: auto 1fr auto;
  align-items: center;
  gap: 6px 10px;
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 8px 10px;
  cursor: pointer;
  background: #fbfcfd;
}
.library-item .badge { margin-left: 0; }
.library-text {
  grid-column: 1 / -1;
  margin: 0;
  max-height: 150px;
  overflow: auto;
  font-family: inherit;
  font-size: 12px;
  line-height: 1.7;
  background: #fff;
  border: 1px dashed var(--border);
  border-radius: 6px;
  padding: 6px 10px;
}
.field-label span { display: block; font-size: 12px; color: var(--muted); margin-bottom: 4px; }
.field-label textarea { width: 100%; border: 1px solid #9eafa4; border-radius: 8px; padding: 10px; font: inherit; line-height: 1.7; resize: vertical; }
.intake-options { display: flex; flex-wrap: wrap; gap: 10px; margin: 10px 0; }
.option-field { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--muted); flex: 1; min-width: 160px; }
.option-field input { border: 1px solid #9eafa4; border-radius: 6px; padding: 7px 9px; font: inherit; }
.intake-actions { display: flex; gap: 10px; flex-wrap: wrap; }
.intake-message { margin: 10px 0 0; font-size: 13px; color: #166534; background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 8px; padding: 8px 10px; }
.intake-message.error { color: #b42318; background: #fef3f2; border-color: #fecdca; }
.recovery-box { margin-top: 10px; display: flex; flex-wrap: wrap; gap: 8px 14px; align-items: center; font-size: 12px; color: var(--muted); }
.recovery-box code { background: #eef2f7; padding: 1px 6px; border-radius: 4px; }
.recovery-links { display: flex; gap: 12px; flex-wrap: wrap; }
.hint { font-size: 12px; color: var(--muted); line-height: 1.7; margin: 0 0 10px; }
.rich-editor {
  min-height: 120px; max-height: 320px; overflow: auto;
  border: 1px solid #9eafa4; border-radius: 8px; padding: 10px 12px;
  font-size: 14px; line-height: 1.75; background: #fff; outline: none;
}
.rich-editor:focus { border-color: var(--brand); box-shadow: 0 0 0 2px rgb(31 111 235 / 15%); }
.rich-actions { display: flex; align-items: center; gap: 10px; margin-top: 8px; }
.rich-state { font-size: 12px; color: var(--muted); }
.records-head { display: flex; justify-content: space-between; align-items: center; }
.opinion-cell { max-width: 420px; font-size: 12px; line-height: 1.7; }
.link { border: none; background: none; color: var(--brand); cursor: pointer; padding: 0; font-size: 12px; text-decoration: underline; }
</style>
