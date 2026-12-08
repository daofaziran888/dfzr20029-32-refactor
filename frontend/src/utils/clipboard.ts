/**
 * 复制工具：交付给剪贴板的永远只有 text/plain 真实文字。
 *
 * - 优先使用 Async Clipboard API 的 writeText（规范上只写 text/plain，
 *   不会把含 <script>/<img onerror>/javascript: 的反馈当成 HTML 携带）。
 * - 授权被拒绝（NotAllowedError/SecurityError）时返回 denied，由调用方
 *   展示“本笔文本备用操作”，绝不谎报复制成功。
 * - 无 Clipboard API 时退到 textarea + execCommand('copy')，同样只复制纯文本。
 *
 * 每次调用带独立 token；调用方按记录编号隔离回执，旧请求晚完成也不会
 * 把别的编号的回执显示到当前反馈上。
 */

export type CopyChannel = 'clipboard-api' | 'exec-command' | 'manual'
export type CopyOutcome = 'success' | 'denied' | 'unavailable'

export interface PlainCopyResult {
  ok: boolean
  outcome: CopyOutcome
  channel: CopyChannel
  token: string
  reason?: string
}

let tokenSeq = 0

export function newCopyToken(prefix = 'copy'): string {
  tokenSeq += 1
  const rand =
    typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
      ? crypto.randomUUID()
      : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`
  return `${prefix}-${rand}-${tokenSeq}`
}

/** 传统备用复制：把文本放进只读 textarea 选中后执行 copy，载荷仍为纯文本。 */
export function legacyCopyPlainText(text: string): boolean {
  let textarea: HTMLTextAreaElement | null = null
  try {
    textarea = document.createElement('textarea')
    textarea.value = text
    textarea.setAttribute('readonly', '')
    textarea.setAttribute('aria-hidden', 'true')
    textarea.style.position = 'fixed'
    textarea.style.top = '-1000px'
    textarea.style.left = '-1000px'
    textarea.style.opacity = '0'
    document.body.appendChild(textarea)
    textarea.focus()
    textarea.select()
    textarea.setSelectionRange(0, text.length)
    return document.execCommand('copy')
  } catch {
    return false
  } finally {
    if (textarea && textarea.parentNode) textarea.parentNode.removeChild(textarea)
  }
}

export async function copyPlainText(text: string): Promise<PlainCopyResult> {
  const token = newCopyToken()

  if (
    typeof navigator !== 'undefined' &&
    navigator.clipboard &&
    typeof navigator.clipboard.writeText === 'function' &&
    typeof window !== 'undefined' &&
    window.isSecureContext !== false
  ) {
    try {
      await navigator.clipboard.writeText(text)
      return { ok: true, outcome: 'success', channel: 'clipboard-api', token }
    } catch (error) {
      const name = error instanceof DOMException ? error.name : ''
      if (name === 'NotAllowedError' || name === 'SecurityError') {
        // 授权被拒：不尝试伪装成功，交给界面提供本笔文本备用操作。
        return {
          ok: false,
          outcome: 'denied',
          channel: 'clipboard-api',
          token,
          reason: error instanceof Error ? error.message : '剪贴板授权被拒绝',
        }
      }
      // 其他异常（如文档失焦）落入传统通道重试一次。
    }
  }

  if (legacyCopyPlainText(text)) {
    return { ok: true, outcome: 'success', channel: 'exec-command', token }
  }
  return {
    ok: false,
    outcome: 'unavailable',
    channel: 'manual',
    token,
    reason: '浏览器阻止了自动复制，请在备用文本框中手动选择复制',
  }
}
