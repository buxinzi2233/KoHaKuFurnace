/** Typed REST & SSE helper talking to the aiohttp bridge (/api/*). */

export class ApiError extends Error {
  status: number
  payload: unknown
  constructor(message: string, status: number, payload?: unknown) {
    super(message)
    this.status = status
    this.payload = payload
  }
}

export async function apiRequest<T = any>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers: Record<string, string> = {
    ...(options.body ? { 'Content-Type': 'application/json' } : {}),
    ...((options.headers as Record<string, string>) || {}),
  }
  const resp = await fetch(path, { ...options, headers })
  const text = await resp.text()
  let data: any = null
  try {
    data = text ? JSON.parse(text) : {}
  } catch {
    data = { ok: false, error: text || `HTTP ${resp.status}` }
  }
  if (!resp.ok || (data && data.ok === false)) {
    throw new ApiError(
      data?.error || `Request failed (${resp.status})`,
      resp.status,
      data,
    )
  }
  return data as T
}

export const api = {
  get: <T = any>(path: string) => apiRequest<T>(path),
  post: <T = any>(path: string, body?: unknown) =>
    apiRequest<T>(path, {
      method: 'POST',
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }),
  patch: <T = any>(path: string, body?: unknown) =>
    apiRequest<T>(path, {
      method: 'PATCH',
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }),
  del: <T = any>(path: string) => apiRequest<T>(path, { method: 'DELETE' }),
}

export function mediaUrl(relPath: string): string {
  return `/api/media?path=${encodeURIComponent(relPath)}`
}
