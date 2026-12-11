import { useApp } from './store'
const API = import.meta.env.VITE_API_URL ?? ''
export class ApiError extends Error { constructor(public status: number, msg: string) { super(msg) } }
const auth = (): Record<string, string> => { const t = useApp.getState().token; return t ? { Authorization: `Bearer ${t}` } : {} }
async function fail(r: Response): Promise<never> {
  let msg = r.statusText
  try {
    const d = (await r.json()).detail
    msg = typeof d === 'string' ? d : d?.rejected ? d.rejected.map((x: any) => `${x.filename}: ${x.reason}`).join('; ')
      : Array.isArray(d) ? d.map((e: any) => e.msg).join('; ') : msg
  } catch { /* keep status text */ }
  if (r.status === 401 && useApp.getState().token) useApp.getState().logout()
  throw new ApiError(r.status, msg)
}
export async function api<T = any>(path: string, o: { method?: string; body?: unknown; form?: FormData; signal?: AbortSignal } = {}): Promise<T> {
  const r = await fetch(API + path, { method: o.method ?? (o.body || o.form ? 'POST' : 'GET'), signal: o.signal,
    headers: { ...auth(), ...(o.body ? { 'Content-Type': 'application/json' } : {}) }, body: o.form ?? (o.body ? JSON.stringify(o.body) : undefined) })
  if (!r.ok) await fail(r)
  return r.status === 204 ? (undefined as T) : r.json()
}
export async function* streamChat(body: unknown, signal: AbortSignal): AsyncGenerator<any> {
  const r = await fetch(API + '/api/chat', { method: 'POST', signal, headers: { ...auth(), 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  if (!r.ok) await fail(r)
  const rd = r.body!.getReader(), dec = new TextDecoder(); let buf = ''
  for (;;) {
    const { done, value } = await rd.read(); if (done) break
    buf += dec.decode(value, { stream: true }); const parts = buf.split('\n\n'); buf = parts.pop()!
    for (const p of parts) if (p.startsWith('data:')) yield JSON.parse(p.slice(5))
  }
}
export async function blobUrl(path: string) {  // images need the login token, so they are fetched as blobs
  const r = await fetch(API + path, { headers: auth() }); if (!r.ok) await fail(r)
  return URL.createObjectURL(await r.blob())
}
export async function download(path: string, body: unknown, filename: string) {
  const r = await fetch(API + path, { method: 'POST', headers: { ...auth(), 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  if (!r.ok) await fail(r)
  const u = URL.createObjectURL(await r.blob()); const a = document.createElement('a'); a.href = u; a.download = filename; a.click(); URL.revokeObjectURL(u)
}
export const errText = (e: unknown) => (e instanceof Error ? e.message : 'Something went wrong')
