export const localAccess = ['localhost', '127.0.0.1', '[::1]'].includes(location.hostname)

export async function api<T = any>(
  path: string,
  method = 'GET',
  body?: unknown,
  signal?: AbortSignal
): Promise<T> {
  let response: Response
  try {
    response = await fetch('/api' + path, {
      method,
      signal,
      headers: { 'Content-Type': 'application/json', 'X-Stock-Local': '1' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch (error) {
    if (signal?.aborted) throw error
    throw new Error('本机服务暂时未响应，请确认后台运行后重试。')
  }
  const raw = await response.text()
  const contentType = response.headers.get('content-type') || ''
  let value: any = null
  if (raw) {
    const looksJson = contentType.includes('application/json') || /^\s*[{\[]/.test(raw)
    if (looksJson) {
      try {
        value = JSON.parse(raw)
      } catch {
        throw new Error(
          response.ok ? '服务返回了无法解析的 JSON。' : `服务错误（HTTP ${response.status}）：${raw.slice(0, 200)}`
        )
      }
    } else if (!response.ok) {
      throw new Error(`服务错误（HTTP ${response.status}）：${raw.slice(0, 200)}`)
    } else {
      throw new Error('服务返回了非 JSON 响应，请检查后台日志。')
    }
  } else if (!response.ok) {
    throw new Error(`服务错误（HTTP ${response.status}），无详细说明。`)
  }
  if (!response.ok) {
    const detail = value?.detail
    if (Array.isArray(detail)) {
      throw new Error(
        detail.map((issue) => [issue.loc?.slice(1).join('.'), issue.msg].filter(Boolean).join(' · ')).join('，')
      )
    }
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail ?? value ?? raw))
  }
  return value as T
}

export const number = (value: unknown, digits = 2) =>
  value === '' || value === null || value === undefined
    ? '—'
    : Number(value).toLocaleString('zh-CN', { minimumFractionDigits: digits, maximumFractionDigits: digits })
export function businessCell(value: unknown, field = '') {
  if (value === '' || value === null || value === undefined) return '—'
  if (
    /(?:date|time|_at)$/i.test(field) ||
    [
      'code',
      'code_name',
      'status',
      'type',
      'tradeStatus',
      'tradestatus',
      'isST',
      'is_trading_day',
      'adjustflag',
      'profitForcastType',
      'statYear',
      'statMonth',
    ].includes(field)
  )
    return value
  const numeric =
    typeof value === 'number' ||
    (typeof value === 'string' && /^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(value.trim()))
  return numeric && Number.isFinite(Number(value)) ? number(value) : value
}
export const percent = (value: unknown) =>
  value === null || value === undefined ? '—' : number(Number(value) * 100) + '%'
export const dateTime = (value: string) =>
  value ? new Date(value).toLocaleString('zh-CN', { hour12: false }) : '—'

// Each independently rendered result owns one request slot.
export function latestRequest() {
  let active: AbortController | undefined
  return async (path: string) => {
    active?.abort()
    const controller = new AbortController()
    active = controller
    try {
      const result = await api(path, 'GET', undefined, controller.signal)
      if (!controller.signal.aborted) return result
    } catch (error) {
      if (!controller.signal.aborted) throw error
    } finally {
      if (active === controller) active = undefined
    }
  }
}
