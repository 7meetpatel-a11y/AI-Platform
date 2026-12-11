import { useEffect, useRef, useState } from 'react'
import { Copy, Globe, Pencil, Plus, Search, Send, Square, Trash2 } from 'lucide-react'
import { api, errText, streamChat } from '../api'
import { useApp } from '../store'
import { Empty, Md } from '../ui'

type Conv = { id: number; title: string }
type Src = { title: string; url: string }
type Msg = { role: 'user' | 'assistant'; content: string; sources?: Src[] | null }
type Model = { id: string; name: string; provider: string; description: string }

export default function Chat() {
  const toast = useApp(s => s.toast)
  const [convs, setConvs] = useState<Conv[]>([]), [active, setActive] = useState<number | null>(null)
  const [msgs, setMsgs] = useState<Msg[]>([]), [models, setModels] = useState<Model[]>([]), [model, setModel] = useState('')
  const [input, setInput] = useState(''), [busy, setBusy] = useState(false), [q, setQ] = useState('')
  const abort = useRef<AbortController | null>(null), end = useRef<HTMLDivElement>(null)
  const [web, setWeb] = useState(false)
  const loadList = (query = q) => api(`/api/chat/history${query ? `?q=${encodeURIComponent(query)}` : ''}`).then(setConvs).catch(e => toast(errText(e), 'err'))
  useEffect(() => {
    Promise.all([api('/api/chat/models'), api('/api/settings').catch(() => null)])
      .then(([m, s]: [Model[], any]) => { setModels(m); setModel(m.find(x => x.id === s?.preferred_model)?.id ?? m[0]?.id ?? '') })
      .catch(e => toast(errText(e), 'err'))
    const c = new URLSearchParams(location.search).get('c'); if (c) open(+c)
  }, [])
  useEffect(() => { const t = setTimeout(() => loadList(q), 250); return () => clearTimeout(t) }, [q])
  useEffect(() => { end.current?.scrollIntoView({ block: 'end' }) }, [msgs])

  const open = async (id: number) => {
    try { const c = await api(`/api/chat/${id}`); setActive(id); setMsgs(c.messages); if (c.model) setModel(c.model) } catch (e) { toast(errText(e), 'err') }
  }
  const fresh = () => { abort.current?.abort(); setActive(null); setMsgs([]) }
  const send = async () => {
    const text = input.trim(); if (!text || busy) return
    setInput(''); setBusy(true); setMsgs(m => [...m, { role: 'user', content: text }, { role: 'assistant', content: '' }])
    abort.current = new AbortController(); let got = false
    try {
      for await (const ev of streamChat({ message: text, conversation_id: active, model, web_search: web }, abort.current.signal)) {
        if (ev.type === 'meta') setActive(ev.conversation_id)
        else if (ev.type === 'sources') setMsgs(m => { const c = [...m]; c[c.length - 1] = { ...c[c.length - 1], sources: ev.sources }; return c })
        else if (ev.type === 'search_error') toast(`${ev.message}. Answering without web results.`, 'err')
        else if (ev.type === 'delta') { got = true; setMsgs(m => { const c = [...m]; c[c.length - 1] = { ...c[c.length - 1], content: c[c.length - 1].content + ev.text }; return c }) }
        else if (ev.type === 'error') toast(ev.message, 'err')
      }
    } catch (e: any) { if (e.name !== 'AbortError') toast(errText(e), 'err') }
    finally { if (!got) setMsgs(m => m.slice(0, -1)); setBusy(false); loadList() }
  }
  const rename = async (c: Conv) => { const title = prompt('Rename conversation', c.title); if (title?.trim()) { await api(`/api/chat/${c.id}`, { method: 'PATCH', body: { title } }).catch(e => toast(errText(e), 'err')); loadList() } }
  const del = async (c: Conv) => { if (!confirm(`Delete “${c.title}”?`)) return; await api(`/api/chat/${c.id}`, { method: 'DELETE' }).catch(e => toast(errText(e), 'err')); if (active === c.id) fresh(); loadList() }

  return (
    <div className="flex h-full">
      <aside className="hidden w-64 shrink-0 flex-col border-r border-line bg-panel p-3 lg:flex">
        <button className="btn btn-primary" onClick={fresh}><Plus size={16} />New chat</button>
        <div className="relative my-3"><Search size={14} className="absolute left-2.5 top-3 text-mute" /><input className="input pl-8" placeholder="Search chats" aria-label="Search chats" value={q} onChange={e => setQ(e.target.value)} /></div>
        <ul className="-mx-1 flex-1 space-y-0.5 overflow-y-auto">
          {convs.map(c => (
            <li key={c.id} className={`group flex items-center rounded-md px-2 py-1.5 text-sm ${c.id === active ? 'bg-bg' : 'hover:bg-bg'}`}>
              <button className="flex-1 truncate text-left" onClick={() => open(c.id)}>{c.title}</button>
              <button className="p-1 opacity-0 focus:opacity-100 group-hover:opacity-100" aria-label="Rename" onClick={() => rename(c)}><Pencil size={13} /></button>
              <button className="p-1 opacity-0 focus:opacity-100 group-hover:opacity-100" aria-label="Delete" onClick={() => del(c)}><Trash2 size={13} /></button>
            </li>))}
          {!convs.length && <li className="px-2 text-sm text-mute">{q ? 'No chats match.' : 'No chats yet.'}</li>}
        </ul>
      </aside>
      <section className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-2 border-b border-line bg-panel px-4 py-2">
          <button className="btn lg:hidden" onClick={fresh} aria-label="New chat"><Plus size={16} /></button>
          <select className="input max-w-xs" value={model} onChange={e => setModel(e.target.value)} aria-label="Model" disabled={!models.length}>
            {models.map(m => <option key={m.id} value={m.id}>{m.name} — {m.provider}</option>)}
          </select>
          <button type="button" className={`btn ${web ? 'border-accent text-accent' : ''}`} aria-pressed={web} onClick={() => setWeb(!web)}><Globe size={16} />Search the web</button>
          {!models.length && <span className="text-sm text-mute">No model configured</span>}
        </header>
        <div className="flex-1 overflow-y-auto px-4 py-6">
          {!msgs.length ? <Empty title="Ask anything" hint={models.length ? 'Answers stream in as they are written. Your chats are saved on the left.' : 'Add GEMINI_API_KEY (or a Mistral/Groq key) to the backend .env, then restart it.'} /> : (
            <div className="mx-auto max-w-3xl space-y-6">
              {msgs.map((m, i) => m.role === 'user'
                ? <div key={i} className="ml-auto w-fit max-w-[85%] whitespace-pre-wrap rounded-lg bg-accent px-3.5 py-2 text-sm text-accent-ink">{m.content}</div>
                : <div key={i} className="group">
                    {m.content ? <Md text={m.content} /> : <span className="text-sm text-mute">{web ? 'Searching and thinking…' : 'Thinking…'}</span>}
                    {!!m.sources?.length && <ol className="mt-2 space-y-0.5 text-xs text-mute" aria-label="Sources">
                      {m.sources.map((s, j) => <li key={j}>[{j + 1}] <a className="text-mark underline" href={s.url} target="_blank" rel="noopener noreferrer">{s.title}</a> <span>· {new URL(s.url).hostname}</span></li>)}
                    </ol>}
                    {m.content && !(busy && i === msgs.length - 1) && <button className="btn mt-1 border-transparent bg-transparent px-1 py-1 text-xs text-mute" onClick={() => { navigator.clipboard.writeText(m.content); toast('Copied') }}><Copy size={13} />Copy</button>}
                  </div>)}
              <div ref={end} />
            </div>)}
        </div>
        <form className="border-t border-line bg-panel p-3" onSubmit={e => { e.preventDefault(); send() }}>
          <div className="mx-auto flex max-w-3xl items-end gap-2">
            <textarea className="input max-h-40 min-h-[2.5rem] resize-none" rows={1} placeholder="Message" aria-label="Message" value={input} onChange={e => setInput(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() } }} />
            {busy ? <button type="button" className="btn" onClick={() => abort.current?.abort()}><Square size={16} />Stop</button>
              : <button className="btn btn-primary" disabled={!input.trim() || !model}><Send size={16} />Send</button>}
          </div>
        </form>
      </section>
    </div>)
}
