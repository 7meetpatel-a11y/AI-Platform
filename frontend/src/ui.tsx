import { useEffect, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { blobUrl } from './api'
export const Md = ({ text }: { text: string }) => <div className="prose-answer"><ReactMarkdown remarkPlugins={[remarkGfm]}>{text}</ReactMarkdown></div>
export function AuthImg({ path, alt, className }: { path: string; alt: string; className?: string }) {
  const [src, setSrc] = useState<string>()
  useEffect(() => { let u: string | undefined; blobUrl(path).then(x => { u = x; setSrc(x) }).catch(() => {}); return () => { if (u) URL.revokeObjectURL(u) } }, [path])
  return src ? <img src={src} alt={alt} className={className} /> : <div className={`${className} animate-pulse bg-line`} aria-label="Loading image" />
}
export const Empty = ({ title, hint }: { title: string; hint: string }) => (
  <div className="m-auto max-w-sm p-8 text-center"><p className="font-semibold">{title}</p><p className="mt-1 text-sm text-mute">{hint}</p></div>)
