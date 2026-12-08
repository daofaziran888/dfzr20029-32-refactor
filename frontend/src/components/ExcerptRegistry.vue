<template>
  <section class="excerpt-registry" data-testid="excerpt-registry" :data-surface="surface">
    <header class="registry-head">
      <div>
        <h3>摘录清单</h3>
        <p class="registry-sub">每笔复制/收稿回执都标注来源编号；不同编号的相同原文分别登记，绝不串单。</p>
      </div>
      <button class="btn ghost" type="button" data-testid="registry-refresh" :disabled="loading" @click="reload">
        {{ loading ? '刷新中…' : '刷新清单' }}
      </button>
    </header>

    <p v-if="boardError" class="error-text" data-testid="registry-error">{{ boardError }}</p>

    <div v-if="board" class="registry-grid">
      <article
        v-for="material in board.materials"
        :key="material.id"
        class="registry-item"
        :class="{ 'is-cited': material.formal_review_id }"
        :data-testid="`excerpt-item-${material.id}`"
        :data-source-ref="material.source_ref"
      >
        <div class="registry-item-head">
          <span class="excerpt-id" data-testid="excerpt-id">{{ material.id }}</span>
          <span class="source-number" data-testid="excerpt-source">{{ material.source_label }}</span>
          <span class="badge" :class="badgeClass(material.status)" data-testid="excerpt-status">{{ material.status }}</span>
        </div>
        <p class="registry-text preserve-lines" data-testid="excerpt-text">{{ material.text }}</p>
        <div class="registry-meta">
          <span>作者：{{ material.author || '—' }}</span>
          <span>版本：{{ material.version_label || material.version_kind }}</span>
          <span>复制 {{ material.copy_count }} 次</span>
          <span v-if="material.formal_review_id" class="cited-link" data-testid="excerpt-cited-review">
            已正式引用 → 研判记录 #{{ material.formal_review_id }}
          </span>
        </div>
        <ul v-if="material.supplements && material.supplements.length" class="registry-supplements">
          <li v-for="item in material.supplements" :key="item.id">
            <strong>补校·{{ item.author || '值班员' }}：</strong>{{ item.text }}
          </li>
        </ul>
      </article>
    </div>
    <p v-else class="empty-state">摘录清单加载中…</p>

    <details v-if="board && board.receipts.length" class="receipt-log" open data-testid="copy-receipt-log">
      <summary>复制回执日志（{{ board.receipts.length }}，含编号归属与请求令牌）</summary>
      <ul>
        <li
          v-for="receipt in board.receipts.slice(0, 30)"
          :key="receipt.id"
          :data-testid="`copy-receipt-${receipt.id}`"
        >
          <span class="receipt-outcome" :class="`outcome-${receipt.outcome}`">{{ receipt.outcome }}</span>
          <span class="receipt-ref">{{ receipt.source_label || receipt.source_ref }}</span>
          <span class="receipt-token">令牌 {{ receipt.request_token || '—' }}</span>
          <span class="receipt-time">{{ receipt.created_at }}</span>
        </li>
      </ul>
    </details>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { excerptBoard, boardError, reloadBoard } from '@/composables/useExcerptBoard'

withDefaults(defineProps<{ surface?: string }>(), { surface: 'registry' })

const board = excerptBoard
const loading = ref(false)

async function reload() {
  loading.value = true
  try {
    await reloadBoard()
  } finally {
    loading.value = false
  }
}

function badgeClass(status: string): string {
  if (status === '已正式引用') return 'badge-ok'
  if (status === '留存证据' || status === '已补校') return 'badge-warn'
  return 'badge-muted'
}

onMounted(reload)
</script>

<style scoped>
.excerpt-registry {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 16px;
  margin: 16px 0;
}
.registry-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
.registry-head h3 { margin: 0; font-size: 17px; }
.registry-sub { margin: 4px 0 0; color: var(--muted); font-size: 12px; }
.registry-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 12px; margin-top: 12px; }
.registry-item { border: 1px solid var(--border); border-radius: 8px; padding: 12px; background: #fbfcfd; }
.registry-item.is-cited { border-color: #86b7a3; background: #f2f8f5; }
.registry-item-head { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 12px; }
.excerpt-id { font-family: 'IBM Plex Mono', monospace; background: #eef2f7; border-radius: 4px; padding: 1px 6px; color: #334155; }
.source-number { font-weight: 700; color: #173c32; }
.badge { margin-left: auto; border-radius: 999px; padding: 1px 10px; font-size: 12px; white-space: nowrap; }
.badge-ok { background: #dcfce7; color: #166534; }
.badge-warn { background: #fef3c7; color: #92400e; }
.badge-muted { background: #e5e7eb; color: #4b5563; }
.registry-text {
  margin: 8px 0;
  font-size: 13px;
  line-height: 1.7;
  max-height: 180px;
  overflow: auto;
  background: #fff;
  border: 1px dashed var(--border);
  border-radius: 6px;
  padding: 8px 10px;
}
.preserve-lines { white-space: pre-wrap; word-break: break-word; }
.registry-meta { display: flex; flex-wrap: wrap; gap: 10px; font-size: 12px; color: var(--muted); }
.cited-link { color: #166534; font-weight: 700; }
.registry-supplements { margin: 8px 0 0; padding-left: 18px; font-size: 12px; color: #7c2d12; }
.receipt-log { margin-top: 12px; font-size: 12px; }
.receipt-log ul { list-style: none; margin: 8px 0 0; padding: 0; display: grid; gap: 4px; }
.receipt-log li { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; border-top: 1px solid #eef1f4; padding: 4px 0; }
.receipt-outcome { border-radius: 4px; padding: 0 6px; font-weight: 700; }
.outcome-success { background: #dcfce7; color: #166534; }
.outcome-denied, .outcome-unavailable { background: #fee2e2; color: #991b1b; }
.receipt-ref { font-weight: 700; color: #173c32; }
.receipt-token, .receipt-time { color: var(--muted); font-family: monospace; }
</style>
