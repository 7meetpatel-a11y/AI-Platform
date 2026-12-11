import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { FileText, ImageIcon, MessageSquare } from 'lucide-react'
import { api } from '../api'
import { useApp } from '../store'
import { AuthImg } from '../ui'

const cards = [
  { to: '/chat', title: 'Chat', text: 'Ask anything, with optional web search and sources.', Icon: MessageSquare },
  { to: '/documents', title: 'Documents', text: 'Upload files, ask questions, make summaries and study notes.', Icon: FileText },
  { to: '/images', title: 'Images', text: 'Turn a description into pictures.', Icon: ImageIcon },
]

export default function Dashboard() {
  const user = useApp(s => s.user)
  const [convs, setConvs] = useState<any[]>([]), [docs, setDocs] = useState<any[]>([]), [imgs, setImgs] = useState<any[]>([])
  useEffect(() => {
    api('/api/chat/history').then(x => setConvs(x.slice(0, 5))).catch(() => {})
    api('/api/documents').then(x => setDocs(x.slice(0, 5))).catch(() => {})
    api('/api/images/gallery?limit=6').then(setImgs).catch(() => {})
  }, [])
  const List = ({ title, items, empty }: { title: string; items: { key: number; to: string; label: string }[]; empty: string }) => (
    <section><h2 className="mb-2 text-sm font-semibold">{title}</h2>
      {items.length ? <ul className="space-y-1">{items.map(i => <li key={i.key}><Link className="block truncate rounded-md px-2 py-1.5 text-sm hover:bg-panel" to={i.to}>{i.label}</Link></li>)}</ul>
        : <p className="text-sm text-mute">{empty}</p>}</section>)
  return (
    <main className="h-full overflow-y-auto p-6">
      <div className="mx-auto max-w-5xl space-y-8">
        <h1 className="font-serif text-3xl">Welcome back{user?.name ? `, ${user.name.split(' ')[0]}` : ''}</h1>
        <div className="grid gap-3 md:grid-cols-3">
          {cards.map(({ to, title, text, Icon }) => (
            <Link key={to} to={to} className="rounded-lg border border-line bg-panel p-4 hover:border-accent">
              <Icon size={18} className="text-accent" /><p className="mt-3 font-semibold">{title}</p><p className="mt-1 text-sm text-mute">{text}</p></Link>))}
        </div>
        <div className="grid gap-6 md:grid-cols-2">
          <List title="Recent conversations" empty="No conversations yet." items={convs.map(c => ({ key: c.id, to: `/chat?c=${c.id}`, label: c.title }))} />
          <List title="Recent documents" empty="No documents yet." items={docs.map(d => ({ key: d.id, to: `/documents?d=${d.id}`, label: d.filename }))} />
        </div>
        <section><h2 className="mb-2 text-sm font-semibold">Recent images</h2>
          {imgs.length ? <ul className="grid grid-cols-3 gap-2 md:grid-cols-6">{imgs.map(i => <li key={i.id}><Link to="/images"><AuthImg path={i.url} alt={i.prompt} className="aspect-square w-full rounded-md border border-line object-cover" /></Link></li>)}</ul>
            : <p className="text-sm text-mute">No images yet.</p>}</section>
      </div>
    </main>)
}
