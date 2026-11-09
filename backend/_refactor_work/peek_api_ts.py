# -*- coding: utf-8 -*-
from pathlib import Path

api = Path(r"E:\codex\alei-quant\frontend\src\api.ts")
text = api.read_text(encoding="utf-8")
old = '''export async function api<T = any>(path: string, method = 'GET', body?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch('/api' + path, {
      method,
      headers: { 'Content-Type': 'application/json', 'X-Stock-Local': '1' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new Error('本机服务暂时未响应，请确认后台运行后重试。')
  }
  const value = await response.json()
  if (!response.ok) throw new Error(typeof value.detail === 'string' ? value.detail : JSON.stringify(value.detail ?? value))
  return value
}
'''
# Read exact content - may have different Chinese period
print(repr(text[:500]))
