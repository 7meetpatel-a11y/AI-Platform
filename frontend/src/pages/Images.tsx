import { useEffect, useState } from 'react'
import { Copy, Download, Loader2, RefreshCw, Sparkles, Trash2, X } from 'lucide-react'
import { api, blobUrl, errText } from '../api'
import { useApp } from '../store'
import { AuthImg, Empty } from '../ui'

type Model = { id: string; name: string; provider: string; aspect_ratios: string[]; max_images: number }
type Img = { id: number; prompt: string; model: string; style: string | null; aspect_ratio: string; quality: string; created_at: string; url: string }
const STYLES = ['photorealistic', 'cinematic', 'anime', 'digital art', '3d rendering', 'watercolor', 'minimalist', 'illustration', 'fantasy', 'architecture']
const RATIOS = ['1:1', '16:9', '9:16', '4:3', '3:2']

export default function Images() {
  const toast = useApp(s => s.toast)
  const [models, setModels] = useState<Model[]>([]), [gallery, setGallery] = useState<Img[]>([]), [view, setView] = useState<Img | null>(null)
  const [f, setF] = useState({ prompt: '', model: '', aspect_ratio: '1:1', style: '', quality: 'standard', n: 1 })
  const [busy, setBusy] = useState(false), [enh, setEnh] = useState(false)
  const m = models.find(x => x.id === f.model)
  const loadGallery = () => api('/api/images/gallery').then(setGallery).catch(e => toast(errText(e), 'err'))
  useEffect(() => { api('/api/images/models').then((r: Model[]) => { setModels(r); setF(x => ({ ...x, model: r[0]?.id ?? '' })) }).catch(e => toast(errText(e), 'err')); loadGallery() }, [])
  const set = (k: string, v: any) => setF(x => ({ ...x, [k]: v }))
  const pickModel = (id: string) => { const nm = models.find(x => x.id === id)!; setF(x => ({ ...x, model: id, aspect_ratio: nm.aspect_ratios.includes(x.aspect_ratio) ? x.aspect_ratio : nm.aspect_ratios[0], n: Math.min(x.n, nm.max_images) })) }

  const generate = async (p = f) => {
    setBusy(true)
    try { const r = await api('/api/images/generate', { body: { ...p, style: p.style || null } }); r.errors.forEach((e: string) => toast(e, 'err')); toast(`${r.images.length} image${r.images.length > 1 ? 's' : ''} ready`) }
    catch (e) { toast(errText(e), 'err') } finally { setBusy(false); loadGallery() }
  }
  const enhance = async () => {
    setEnh(true)
    try { const r = await api('/api/images/enhance', { body: { prompt: f.prompt, style: f.style || null } }); set('prompt', r.enhanced) } catch (e) { toast(errText(e), 'err') } finally { setEnh(false) }
  }
  const download = async (i: Img) => { const u = await blobUrl(i.url); const a = document.createElement('a'); a.href = u; a.download = `image-${i.id}.png`; a.click(); URL.revokeObjectURL(u) }
  const del = async (i: Img) => { if (!confirm('Delete this image?')) return; await api(`/api/images/${i.id}`, { method: 'DELETE' }).catch(e => toast(errText(e), 'err')); setView(null); loadGallery() }
  const regen = (i: Img) => { const p = { prompt: i.prompt, model: i.model, aspect_ratio: i.aspect_ratio, style: i.style ?? '', quality: i.quality, n: 1 }; setF(p); setView(null); generate(p) }

  return (
    <div className="flex h-full flex-col lg:flex-row">
      <form className="shrink-0 space-y-3 overflow-y-auto border-b border-line bg-panel p-4 lg:w-80 lg:border-b-0 lg:border-r" onSubmit={e => { e.preventDefault(); generate() }}>
        <label className="text-sm font-medium" htmlFor="prompt">Describe the image</label>
        <textarea id="prompt" className="input min-h-[6rem]" required minLength={3} maxLength={1000} placeholder="A cinematic mountain landscape at dawn" value={f.prompt} onChange={e => set('prompt', e.target.value)} />
        <button type="button" className="btn w-full" onClick={enhance} disabled={enh || f.prompt.trim().length < 3}>{enh ? <Loader2 size={16} className="animate-spin" /> : <Sparkles size={16} />}Improve prompt</button>
        <select className="input" aria-label="Model" value={f.model} onChange={e => pickModel(e.target.value)} disabled={!models.length}>{models.map(x => <option key={x.id} value={x.id}>{x.name} — {x.provider}</option>)}</select>
        <div className="grid grid-cols-2 gap-2">
          <select className="input" aria-label="Aspect ratio" value={f.aspect_ratio} onChange={e => set('aspect_ratio', e.target.value)}>{RATIOS.map(r => <option key={r} disabled={!!m && !m.aspect_ratios.includes(r)}>{r}</option>)}</select>
          <select className="input" aria-label="Quality" value={f.quality} onChange={e => set('quality', e.target.value)}><option value="standard">Standard</option><option value="high">High</option></select>
          <select className="input" aria-label="Style" value={f.style} onChange={e => set('style', e.target.value)}><option value="">No style</option>{STYLES.map(s => <option key={s}>{s}</option>)}</select>
          <select className="input" aria-label="Number of images" value={f.n} onChange={e => set('n', +e.target.value)}>{Array.from({ length: m?.max_images ?? 1 }, (_, i) => <option key={i + 1} value={i + 1}>{i + 1} image{i ? 's' : ''}</option>)}</select>
        </div>
        <button className="btn btn-primary w-full" disabled={busy || !models.length}>{busy ? <><Loader2 size={16} className="animate-spin" />Generating…</> : 'Generate'}</button>
        {!models.length && <p className="text-sm text-mute">No image provider is set up. Add POLLINATIONS_API_KEY or Cloudflare credentials to the backend .env.</p>}
      </form>
      <section className="min-w-0 flex-1 overflow-y-auto p-4">
        {!gallery.length ? <Empty title="Your gallery is empty" hint="Describe an image and press Generate. Everything you make is saved here." /> :
          <ul className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-4">
            {gallery.map(i => <li key={i.id}><button className="block w-full overflow-hidden rounded-md border border-line" onClick={() => setView(i)} aria-label={`Open: ${i.prompt}`}><AuthImg path={i.url} alt={i.prompt} className="aspect-square w-full object-cover" /></button></li>)}
          </ul>}
      </section>
      {view && <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/70 p-4" role="dialog" aria-modal="true" aria-label="Image preview" onClick={() => setView(null)}>
        <div className="flex max-h-full w-full max-w-4xl flex-col overflow-hidden rounded-lg bg-panel md:flex-row" onClick={e => e.stopPropagation()}>
          <AuthImg path={view.url} alt={view.prompt} className="min-h-0 flex-1 bg-black object-contain" />
          <div className="flex w-full flex-col gap-2 overflow-y-auto p-4 md:w-72">
            <button className="btn self-end border-transparent" onClick={() => setView(null)} aria-label="Close"><X size={16} /></button>
            <p className="text-sm">{view.prompt}</p>
            <p className="text-xs text-mute">{view.model} · {view.aspect_ratio} · {view.style ?? 'no style'} · {new Date(view.created_at).toLocaleString()}</p>
            <button className="btn" onClick={() => { navigator.clipboard.writeText(view.prompt); toast('Prompt copied') }}><Copy size={16} />Copy prompt</button>
            <button className="btn" onClick={() => download(view)}><Download size={16} />Download</button>
            <button className="btn" onClick={() => regen(view)}><RefreshCw size={16} />Regenerate</button>
            <button className="btn text-red-600 dark:text-red-400" onClick={() => del(view)}><Trash2 size={16} />Delete</button>
          </div></div></div>}
    </div>)
}
