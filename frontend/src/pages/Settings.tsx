import { useEffect, useState } from 'react'
import { api, errText } from '../api'
import { useApp } from '../store'

type Prefs = { theme: string; preferred_model: string | null; preferences: Record<string, any> }

export default function Settings() {
  const { user, toast, setTheme } = useApp()
  const [s, setS] = useState<Prefs | null>(null), [models, setModels] = useState<{ id: string; name: string; provider: string }[]>([])
  const [instr, setInstr] = useState(''), [pw, setPw] = useState({ current_password: '', new_password: '' })
  useEffect(() => {
    api('/api/settings').then((x: Prefs) => { setS(x); setInstr(x.preferences.instructions ?? '') }).catch(e => toast(errText(e), 'err'))
    api('/api/chat/models').then(setModels).catch(() => {})
  }, [])
  const save = async (patch: object, msg = 'Saved') => {
    try { setS(await api('/api/settings', { method: 'PATCH', body: patch })); toast(msg) } catch (e) { toast(errText(e), 'err') }
  }
  const changeTheme = (t: string) => {
    if (t === 'system') setTheme(matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'); else setTheme(t as 'light' | 'dark')
    save({ theme: t })
  }
  const changePw = async (e: React.FormEvent) => {
    e.preventDefault()
    try { await api('/api/auth/change-password', { body: pw }); setPw({ current_password: '', new_password: '' }); toast('Password changed') } catch (err) { toast(errText(err), 'err') }
  }
  const Section = ({ title, children }: { title: string; children: React.ReactNode }) => (
    <section className="space-y-3 rounded-lg border border-line bg-panel p-4"><h2 className="font-semibold">{title}</h2>{children}</section>)
  return (
    <main className="h-full overflow-y-auto p-6"><div className="mx-auto max-w-xl space-y-5">
      <h1 className="font-serif text-3xl">Settings</h1>
      {!s ? <p className="text-sm text-mute">Loading…</p> : <>
        <Section title="Appearance and model">
          <label className="block text-sm">Theme
            <select className="input mt-1" value={s.theme} onChange={e => changeTheme(e.target.value)}><option value="system">Match my device</option><option value="light">Light</option><option value="dark">Dark</option></select></label>
          <label className="block text-sm">Default chat model
            <select className="input mt-1" value={s.preferred_model ?? ''} onChange={e => save({ preferred_model: e.target.value || null })}>
              <option value="">First available</option>{models.map(m => <option key={m.id} value={m.id}>{m.name} — {m.provider}</option>)}</select></label>
        </Section>
        <Section title="Custom instructions">
          <p className="text-sm text-mute">Added to every chat, for example your preferred tone, language or background. Stored only in your account.</p>
          <textarea className="input min-h-[7rem]" maxLength={1500} placeholder="Explain things simply. I'm a first-year engineering student." value={instr} onChange={e => setInstr(e.target.value)} aria-label="Custom instructions" />
          <div className="flex items-center justify-between"><span className="text-xs text-mute">{instr.length}/1500</span>
            <button className="btn btn-primary" onClick={() => save({ preferences: { ...s.preferences, instructions: instr.trim() } }, 'Instructions saved')}>Save instructions</button></div>
        </Section>
        <Section title="Account">
          <p className="text-sm">{user?.name} · {user?.email} · {user?.email_verified ? 'verified' : 'not verified'}</p>
          <form className="space-y-2" onSubmit={changePw}>
            <input className="input" type="password" required maxLength={72} placeholder="Current password" aria-label="Current password" value={pw.current_password} onChange={e => setPw({ ...pw, current_password: e.target.value })} />
            <input className="input" type="password" required minLength={8} maxLength={72} placeholder="New password (8+ characters)" aria-label="New password" value={pw.new_password} onChange={e => setPw({ ...pw, new_password: e.target.value })} />
            <button className="btn">Change password</button>
          </form>
        </Section></>}
    </div></main>)
}
