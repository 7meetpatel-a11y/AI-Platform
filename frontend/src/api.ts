
import { useApp } from './store'

// Backend API URL
const API = (
  import.meta.env.VITE_API_URL || 'http://localhost:8000'
).replace(/\/+$/, '')

// Build API URLs safely
const apiUrl = (path: string) =>
  `${API}/${path.replace(/^\/+/, '')}`

// API Error
export class ApiError extends Error {
  constructor(public status: number, msg: string) {
    super(msg)
    this.name = 'ApiError'
  }
}

// Authentication headers
const auth = (): Record<string, string> => {
  const token = useApp.getState().token

  return token
    ? { Authorization: `Bearer ${token}` }
    : {}
}

// Handle API errors
async function fail(r: Response): Promise<never> {
  let msg = r.statusText || 'Request failed'

  try {
    const data = await r.json()
    const d = data.detail

    msg =
      typeof d === 'string'
        ? d
        : d?.rejected
          ? d.rejected
              .map((x: any) => `${x.filename}: ${x.reason}`)
              .join('; ')
          : Array.isArray(d)
            ? d.map((e: any) => e.msg).join('; ')
            : data.message || msg
  } catch {
    // Keep default error message
  }

  if (r.status === 401 && useApp.getState().token) {
    useApp.getState().logout()
  }

  throw new ApiError(r.status, msg)
}

// Standard API requests
export async function api<T = any>(
  path: string,
  o: {
    method?: string
    body?: unknown
    form?: FormData
    signal?: AbortSignal
  } = {}
): Promise<T> {
  const r = await fetch(apiUrl(path), {
    method: o.method ?? (o.body || o.form ? 'POST' : 'GET'),
    signal: o.signal,
    headers: {
      ...auth(),
      ...(o.body ? { 'Content-Type': 'application/json' } : {})
    },
    body: o.form ?? (
      o.body ? JSON.stringify(o.body) : undefined
    )
  })

  if (!r.ok) await fail(r)

  return r.status === 204
    ? (undefined as T)
    : r.json()
}

// Streaming chatbot requests
export async function* streamChat(
  body: unknown,
  signal: AbortSignal
): AsyncGenerator<any> {
  const r = await fetch(apiUrl('/api/chat'), {
    method: 'POST',
    signal,
    headers: {
      ...auth(),
      'Content-Type': 'application/json'
    },
    body: JSON.stringify(body)
  })

  if (!r.ok) await fail(r)

  if (!r.body) {
    throw new Error('Streaming response is unavailable')
  }

  const rd = r.body.getReader()
  const dec = new TextDecoder()

  let buf = ''

  for (;;) {
    const { done, value } = await rd.read()

    if (done) break

    buf += dec.decode(value, { stream: true })

    const parts = buf.split('\n\n')
    buf = parts.pop()!

    for (const p of parts) {
      if (p.startsWith('data:')) {
        const content = p.slice(5).trim()

        if (content && content !== '[DONE]') {
          yield JSON.parse(content)
        }
      }
    }
  }

  buf += dec.decode()

  if (buf.trim().startsWith('data:')) {
    const content = buf.trim().slice(5).trim()

    if (content && content !== '[DONE]') {
      yield JSON.parse(content)
    }
  }
}

// Fetch images using authentication
export async function blobUrl(path: string) {
  const r = await fetch(apiUrl(path), {
    headers: auth()
  })

  if (!r.ok) await fail(r)

  return URL.createObjectURL(await r.blob())
}

// Download files
export async function download(
  path: string,
  body: unknown,
  filename: string
) {
  const r = await fetch(apiUrl(path), {
    method: 'POST',
    headers: {
      ...auth(),
      'Content-Type': 'application/json'
    },
    body: JSON.stringify(body)
  })

  if (!r.ok) await fail(r)

  const u = URL.createObjectURL(await r.blob())

  const a = document.createElement('a')
  a.href = u
  a.download = filename

  document.body.appendChild(a)
  a.click()
  a.remove()

  URL.revokeObjectURL(u)
}

// Error message helper
export const errText = (e: unknown) =>
  e instanceof Error
    ? e.message
    : 'Something went wrong'
