// 研判台复制工具：剪贴板只交付 text/plain 真实文字，绝不携带 HTML。
export function newCopyToken(prefix = 'copy') {
  const rand =
    typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
      ? crypto.randomUUID()
      : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
  return `${prefix}-${rand}`;
}

// 传统备用通道：textarea 选中文本后 execCommand('copy')，载荷仍是纯文本。
export function legacyCopyPlainText(text) {
  let ta = null;
  try {
    ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.top = '-1000px';
    ta.style.left = '-1000px';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.focus();
    ta.select();
    ta.setSelectionRange(0, ta.value.length);
    return document.execCommand('copy');
  } catch {
    return false;
  } finally {
    if (ta && ta.parentNode) ta.parentNode.removeChild(ta);
  }
}

// 返回 { ok, outcome: 'success'|'denied'|'unavailable', channel, token, reason }
export async function copyPlainText(text) {
  const token = newCopyToken();
  if (
    typeof navigator !== 'undefined' &&
    navigator.clipboard &&
    typeof navigator.clipboard.writeText === 'function' &&
    window.isSecureContext !== false
  ) {
    try {
      await navigator.clipboard.writeText(text);
      return { ok: true, outcome: 'success', channel: 'clipboard-api', token };
    } catch (error) {
      const name = error instanceof DOMException ? error.name : '';
      if (name === 'NotAllowedError' || name === 'SecurityError') {
        return {
          ok: false,
          outcome: 'denied',
          channel: 'clipboard-api',
          token,
          reason: error instanceof Error ? error.message : '剪贴板授权被拒绝',
        };
      }
      // 其他异常落到传统通道。
    }
  }
  if (legacyCopyPlainText(text)) {
    return { ok: true, outcome: 'success', channel: 'exec-command', token };
  }
  return {
    ok: false,
    outcome: 'unavailable',
    channel: 'manual',
    token,
    reason: '浏览器阻止了自动复制，请手动选择备用文本复制',
  };
}
