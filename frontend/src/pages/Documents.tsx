import { useEffect, useRef, useState } from 'react'
import { Download, FileText, Loader2, Send, Trash2, Upload } from 'lucide-react'
import { api, download, errText } from '../api'
import { useApp } from '../store'
import { Empty, Md } from '../ui'

type Doc = { id: number; filename: string; processing_status: string; page_count: number; word_count: number; size_bytes: number; note: string | null }
type Cite = { filename: string; page: number; snippet: string }
type QA = { q: string; a?: string; cites?: Cite[] }
const TASKS: [string, string][] = [['summary', 'Summary'], ['executive_summary', 'Executive summary'], ['chapter_summaries', 'Chapter summaries'],
  ['key_points', 'Key points'], ['definitions', 'Key definitions'], ['formulas', 'Formulas'], ['faq', 'FAQs'], ['mcq', 'Multiple-choice questions'],
  ['short_questions', 'Short-answer questions'], ['long_questions', 'Long-answer questions'], ['study_notes', 'Study notes'],
  ['revision_notes', 'Revision notes'], ['tables', 'Tables'], ['action_items', 'Action items']]

export default function Documents() {
  const toast = useApp(s => s.toast)
  const [docs, setDocs] = useState<Doc[]>([]), [sel, setSel] = useState<number | null>(() => Number(new URLSearchParams(location.search).get('d')) || null), [drag, setDrag] = useState(false), [up, setUp] = useState(false)
  const [thread, setThread] = useState<Record<number, QA[]>>({}), [q, setQ] = useState(''), [asking, setAsking] = useState(false)
  const [task, setTask] = useState('summary'), [page, setPage] = useState(''), [lang, setLang] = useState(''), [out, setOut] = useState<Record<number, string>>({}), [running, setRunning] = useState(false)
  const file = useRef<HTMLInputElement>(null)
  const load = () => api('/api/documents').then(setDocs).catch(e => toast(errText(e), 'err'))
  useEffect(() => { load() }, [])
  useEffect(() => { if (!docs.some(d => d.processing_status === 'processing')) return; const t = setInterval(load, 2000); return () => clearInterval(t) }, [docs])
  const doc = docs.find(d => d.id === sel)

  const upload = async (files: FileList | File[]) => {
    if (!files.length) return
    const form = new FormData(); [...files].forEach(f => form.append('files', f)); setUp(true)
    try { const r = await api('/api/documents/upload', { form }); r.rejected.forEach((x: any) => toast(`${x.filename}: ${x.reason}`, 'err')); setSel(r.documents[0]?.id ?? sel) }
    catch (e) { toast(errText(e), 'err') } finally { setUp(false); load() }
  }
  const ask = async () => {
    if (!doc || !q.trim() || asking) return
    const question = q.trim(); setQ(''); setAsking(true); setThread(t => ({ ...t, [doc.id]: [...(t[doc.id] ?? []), { q: question }] }))
    const patch = (p: Partial<QA>) => setThread(t => { const l = [...t[doc.id]]; l[l.length - 1] = { ...l[l.length - 1], ...p }; return { ...t, [doc.id]: l } })
    try { const r = await api(`/api/documents/${doc.id}/ask`, { body: { question } }); patch({ a: r.answer, cites: r.citations }) }
    catch (e) { patch({ a: `Could not get an answer: ${errText(e)}` }) } finally { setAsking(false) }
  }
  const run = async () => {
    if (!doc) return; setRunning(true)
    try { const r = await api(`/api/documents/${doc.id}/summarize`, { body: { task, page: page ? +page : null, language: lang || null } })
      setOut(o => ({ ...o, [doc.id]: r.result + (r.sampled ? '\n\n*Long document: read evenly spaced passages, not every page.*' : '') })) }
    catch (e) { toast(errText(e), 'err') } finally { setRunning(false) }
  }
  const exportAs = async (format: 'docx' | 'pdf' | 'md', content: string, kind: string) => {
    if (!doc) return
    try { await download(`/api/documents/${doc.id}/export`, { format, title: `${kind}: ${doc.filename}`, content }, `${doc.filename.replace(/\.[^.]+$/, '')}-${kind.toLowerCase().replace(/\W+/g, '-')}.${format}`) }
    catch (e) { toast(errText(e), 'err') }
  }
  const qaMarkdown = () => (thread[doc?.id ?? -1] ?? []).filter(t => t.a).map(t => `## ${t.q}\n\n${t.a}\n\nSources: ${(t.cites ?? []).map(c => `${c.filename} p.${c.page}`).join(', ') || 'none'}`).join('\n\n')
  const Export = ({ content, kind }: { content: string; kind: string }) => (
    <div className="flex items-center gap-1 text-xs text-mute"><Download size={13} />Export
      {(['docx', 'pdf', 'md'] as const).map(f => <button key={f} className="btn px-2 py-1 text-xs" onClick={() => exportAs(f, content, kind)}>{f === 'docx' ? 'Word' : f === 'pdf' ? 'PDF' : 'Markdown'}</button>)}</div>)
  const del = async (d: Doc) => { if (!confirm(`Delete “${d.filename}”?`)) return; await api(`/api/documents/${d.id}`, { method: 'DELETE' }).catch(e => toast(errText(e), 'err')); if (sel === d.id) setSel(null); load() }

  return (
    <div className="flex h-full flex-col lg:flex-row">
      <aside className="flex shrink-0 flex-col border-b border-line bg-panel p-3 lg:w-72 lg:border-b-0 lg:border-r">
        <div onDragOver={e => { e.preventDefault(); setDrag(true) }} onDragLeave={() => setDrag(false)} onDrop={e => { e.preventDefault(); setDrag(false); upload(e.dataTransfer.files) }}
          className={`rounded-md border border-dashed p-4 text-center text-sm ${drag ? 'border-accent bg-bg' : 'border-line'}`}>
          <button className="btn btn-primary" onClick={() => file.current?.click()} disabled={up}>{up ? <Loader2 size={16} className="animate-spin" /> : <Upload size={16} />}Upload files</button>
          <p className="mt-2 text-xs text-mute">or drop them here · PDF, Word, PowerPoint, Excel, CSV, text, images · 20 MB each</p>
          <input ref={file} type="file" multiple hidden accept=".pdf,.docx,.pptx,.xlsx,.csv,.txt,.md,.png,.jpg,.jpeg" onChange={e => { if (e.target.files) upload(e.target.files); e.target.value = '' }} />
        </div>
        <ul className="mt-3 max-h-48 flex-1 space-y-0.5 overflow-y-auto lg:max-h-none">
          {docs.map(d => (
            <li key={d.id} className={`group flex items-center rounded-md px-2 py-1.5 text-sm ${d.id === sel ? 'bg-bg' : 'hover:bg-bg'}`}>
              <button className="flex min-w-0 flex-1 items-center gap-2 text-left" onClick={() => setSel(d.id)}>
                {d.processing_status === 'processing' ? <Loader2 size={14} className="shrink-0 animate-spin" /> : <FileText size={14} className={`shrink-0 ${d.processing_status === 'failed' ? 'text-red-500' : 'text-mute'}`} />}
                <span className="truncate">{d.filename}</span></button>
              <button className="p-1 opacity-0 focus:opacity-100 group-hover:opacity-100" aria-label={`Delete ${d.filename}`} onClick={() => del(d)}><Trash2 size={13} /></button>
            </li>))}
        </ul>
      </aside>
      <section className="flex min-h-0 min-w-0 flex-1 flex-col">
        {!doc ? <Empty title={docs.length ? 'Pick a document' : 'No documents yet'} hint={docs.length ? 'Select one on the left to ask questions or make summaries and study material.' : 'Upload a file to ask questions about it. Answers cite the page they came from.'} /> : <>
          <header className="border-b border-line bg-panel px-4 py-3">
            <h1 className="truncate font-semibold">{doc.filename}</h1>
            <p className="text-sm text-mute">{doc.processing_status === 'ready' ? `${doc.page_count} pages · ${doc.word_count.toLocaleString()} words` : doc.processing_status === 'processing' ? 'Reading the document…' : 'Could not be read'}{doc.note ? ` — ${doc.note}` : ''}</p>
          </header>
          {doc.processing_status === 'ready' && <div className="flex min-h-0 flex-1 flex-col xl:flex-row">
            <div className="flex min-h-0 flex-1 flex-col">
              <div className="flex-1 space-y-5 overflow-y-auto p-4">
                {!(thread[doc.id]?.length) && <p className="text-sm text-mute">Ask a question about this document. If the answer isn’t in it, you’ll be told.</p>}
                {thread[doc.id]?.map((t, i) => <div key={i} className="mx-auto max-w-3xl space-y-2">
                  <p className="w-fit rounded-lg bg-accent px-3.5 py-2 text-sm text-accent-ink">{t.q}</p>
                  {t.a === undefined ? <p className="text-sm text-mute">Searching the document…</p> : <Md text={t.a} />}
                  {!!t.cites?.length && <div className="flex flex-wrap gap-1.5">{t.cites.map((c, j) => <span key={j} title={c.snippet} className="rounded border border-line px-1.5 py-0.5 text-xs text-mark">{c.filename}, p.{c.page}</span>)}</div>}
                </div>)}
              </div>
              <form className="flex gap-2 border-t border-line bg-panel p-3" onSubmit={e => { e.preventDefault(); ask() }}>
                <input className="input" placeholder="Ask about this document" aria-label="Question" value={q} onChange={e => setQ(e.target.value)} />
                <button className="btn btn-primary" disabled={!q.trim() || asking}><Send size={16} />Ask</button>
              </form>
            </div>
            <aside className="flex max-h-[45%] shrink-0 flex-col gap-2 overflow-y-auto border-t border-line bg-panel p-3 xl:max-h-none xl:w-96 xl:border-l xl:border-t-0">
              <label className="text-sm font-medium" htmlFor="task">Create from this document</label>
              <select id="task" className="input" value={task} onChange={e => setTask(e.target.value)}>{TASKS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
              <div className="flex gap-2">
                <input className="input" type="number" min={1} max={doc.page_count} placeholder="Page (optional)" aria-label="Page" value={page} onChange={e => setPage(e.target.value)} />
                <input className="input" placeholder="Language (optional)" aria-label="Language" value={lang} onChange={e => setLang(e.target.value)} />
              </div>
              <button className="btn btn-primary" onClick={run} disabled={running}>{running ? <><Loader2 size={16} className="animate-spin" />Working…</> : 'Create'}</button>
              {out[doc.id] && <div className="mt-2 space-y-2 border-t border-line pt-2"><Export content={out[doc.id]} kind={TASKS.find(t => t[0] === task)?.[1] ?? 'Notes'} /><Md text={out[doc.id]} /></div>}
              {!!thread[doc.id]?.some(t => t.a) && <div className="mt-2 border-t border-line pt-2"><p className="mb-1 text-sm font-medium">Your questions and answers</p><Export content={qaMarkdown()} kind="Questions and answers" /></div>}
            </aside>
          </div>}
        </>}
      </section>
    </div>)
}
