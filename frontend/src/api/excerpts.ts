/** 摘录清单 / 收稿流转接口封装。 */
import { request } from './client'
import type { EntryRow } from '@/data/types'

export interface ExcerptSupplement {
  id: string
  material_id: string
  author: string | null
  text: string
  review_id: number | null
  created_at: string
}

export interface ExcerptMaterial {
  id: string
  case_id: string | null
  source_surface: string
  source_module: string
  source_ref: string
  source_label: string
  inbox_ref: string | null
  author: string | null
  version_kind: string
  version_label: string | null
  version_no: number
  title: string | null
  text: string
  paragraphs: string[]
  status: string
  disposition: string
  formal_review_id: number | null
  review_label: string | null
  can_supplement: boolean
  supplement_owners: string[]
  copy_count: number
  last_receipt_id: string | null
  created_at: string
  updated_at: string
  supplements?: ExcerptSupplement[]
}

export interface ExcerptCase {
  case_id: string
  title: string
  inbox_ref: string | null
  created_at: string
  formal_review_id: number | null
  materials: ExcerptMaterial[]
}

export interface CopyReceipt {
  id: string
  material_id: string | null
  source_ref: string
  source_label: string | null
  request_token: string | null
  outcome: string
  channel: string | null
  surface: string | null
  detail: string | null
  created_at: string
}

export interface ExcerptBoard {
  materials: ExcerptMaterial[]
  cases: ExcerptCase[]
  receipts: CopyReceipt[]
}

export interface CopySyncInput {
  source_ref: string
  text: string
  source_label?: string
  source_surface?: string
  source_module?: string
  inbox_ref?: string
  author?: string
  version_kind?: string
  version_label?: string
  case_id?: string
  title?: string
  receipt_id?: string
  request_token?: string
  outcome?: string
  channel?: string
  detail?: string
}

export interface IntakeInput {
  material_id?: string
  text?: string
  opinion?: string
  reviewer?: string
  label?: string
  inbox_ref?: string
  case_id?: string
  escalate?: string
  idempotency_key?: string
  request_token?: string
}

export interface SupplementableItem {
  id: string
  source_label: string
  author?: string | null
}

export interface IntakeResult {
  ok: boolean
  message: string
  review?: EntryRow
  material?: ExcerptMaterial
  recovered?: boolean
  decision?: string
  arrangement?: string
  retained_material_ids?: string[]
  retained_materials?: ExcerptMaterial[]
  supplementable?: SupplementableItem[]
  idempotency_key?: string | null
}

async function readJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await request(path, init)
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = body && typeof body === 'object' && 'detail' in body ? String((body as { detail: unknown }).detail) : ''
    throw new Error(detail || `接口返回 ${response.status}，操作未完成`)
  }
  return body as T
}

export function fetchBoard(): Promise<ExcerptBoard> {
  return readJson<ExcerptBoard>('/api/excerpts')
}

export function syncCopy(input: CopySyncInput): Promise<{ ok: boolean; material: ExcerptMaterial; receipt: CopyReceipt }> {
  return readJson('/api/excerpts/copy-sync', { method: 'POST', body: JSON.stringify(input) })
}

export function submitIntake(input: IntakeInput): Promise<IntakeResult> {
  return readJson<IntakeResult>('/api/excerpts/intake', { method: 'POST', body: JSON.stringify(input) })
}

export function continueCase(
  caseId: string,
  operator = '签回人',
  idempotencyKey?: string,
): Promise<IntakeResult> {
  return readJson<IntakeResult>(`/api/excerpts/cases/${encodeURIComponent(caseId)}/continue`, {
    method: 'POST',
    body: JSON.stringify({ operator, idempotency_key: idempotencyKey }),
  })
}

export function supplementMaterial(
  materialId: string,
  text: string,
  author = '值班员',
): Promise<{ ok: boolean; message: string; material: ExcerptMaterial }> {
  return readJson(`/api/excerpts/materials/${encodeURIComponent(materialId)}/supplement`, {
    method: 'POST',
    body: JSON.stringify({ text, author }),
  })
}

export function fetchIntakeOperation(key: string): Promise<{
  ok: boolean
  operation: { idempotency_key: string; review_id: number | null; material_id: string | null; response: IntakeResult }
}> {
  return readJson(`/api/excerpts/intake/${encodeURIComponent(key)}`)
}
