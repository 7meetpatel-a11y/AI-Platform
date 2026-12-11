import { useEffect, useState } from 'react'
import { NavLink, Navigate, Route, Routes, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { FileText, Home, ImageIcon, LogOut, MessageSquare, Moon, Settings as SettingsIcon, Sun } from 'lucide-react'
import { api, errText } from './api'
import { useApp } from './store'
import Chat from './pages/Chat'
import Dashboard from './pages/Dashboard'
import Settings from './pages/Settings'
import Documents from './pages/Documents'
import Images from './pages/Images'

function Auth() {
  const { login, toast } = useApp()
  const [mode, setMode] = useState<'login' | 'register' | 'forgot'>('login')
  const [f, setF] = useState({ name: '', email: '', password: '' }), [busy, setBusy] = useState(false)
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true)
    try {
      if (mode === 'forgot') { await api('/api/auth/forgot-password', { body: { email: f.email } }); toast('If that email has an account, a reset link is on its way.'); setMode('login') }
      else { const r = await api(`/api/auth/${mode}`, { body: mode === 'login' ? { email: f.email, password: f.password } : f }); login(r.access_token, r.user) }
    }
    catch (err) { toast(errText(err), 'err') } finally { setBusy(false) }
  }
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value })
  return (
    <main className="grid min-h-full place-items-center p-4">
      <form onSubmit={submit} className="w-full max-w-sm space-y-3 rounded-lg border border-line bg-panel p-6">
        <h1 className="font-serif text-3xl">Atlas</h1>
        <p className="text-sm text-mute">Chat, read documents and make images in one place.</p>
        {mode === 'register' && <input className="input" placeholder="Name" required value={f.name} onChange={set('name')} aria-label="Name" />}
        <input className="input" type="email" placeholder="Email" required value={f.email} onChange={set('email')} aria-label="Email" />
        {mode !== 'forgot' && <input className="input" type="password" placeholder="Password (8+ characters)" minLength={8} maxLength={72} required value={f.password} onChange={set('password')} aria-label="Password" />}
        <button className="btn btn-primary w-full" disabled={busy}>{busy ? 'Please wait…' : mode === 'login' ? 'Log in' : mode === 'forgot' ? 'Send reset link' : 'Create account'}</button>
        <button type="button" className="w-full text-sm text-mute underline" onClick={() => setMode(mode === 'login' ? 'register' : 'login')}>
          {mode === 'login' ? 'New here? Create an account' : 'Have an account? Log in'}</button>
        {mode === 'login' && <button type="button" className="w-full text-sm text-mute underline" onClick={() => setMode('forgot')}>Forgot password?</button>}
      </form>
    </main>)
}

function Reset() {
  const [sp] = useSearchParams(), nav = useNavigate(), toast = useApp(s => s.toast)
  const [pw, setPw] = useState(''), [busy, setBusy] = useState(false)
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true)
    try { await api('/api/auth/reset-password', { body: { token: sp.get('token'), password: pw } }); toast('Password updated. Log in with your new password.'); nav('/') }
    catch (err) { toast(errText(err), 'err') } finally { setBusy(false) }
  }
  return (
    <main className="grid min-h-full place-items-center p-4">
      <form onSubmit={submit} className="w-full max-w-sm space-y-3 rounded-lg border border-line bg-panel p-6">
        <h1 className="font-serif text-2xl">Choose a new password</h1>
        <input className="input" type="password" minLength={8} maxLength={72} required placeholder="New password (8+ characters)" aria-label="New password" value={pw} onChange={e => setPw(e.target.value)} />
        <button className="btn btn-primary w-full" disabled={busy}>{busy ? 'Saving…' : 'Update password'}</button>
      </form>
    </main>)
}

function Verify() {
  const [sp] = useSearchParams(), nav = useNavigate(), { token, login, toast } = useApp()
  const [state, setState] = useState<'working' | 'ok' | 'bad'>('working')
  useEffect(() => {
    api('/api/auth/verify-email', { body: { token: sp.get('token') } })
      .then(async () => { setState('ok'); if (token) { const me = await api('/api/auth/me'); login(token, me) } })
      .catch(e => { setState('bad'); toast(errText(e), 'err') })
  }, [])
  return (
    <main className="grid min-h-full place-items-center p-4"><div className="max-w-sm space-y-3 text-center">
      <h1 className="font-serif text-2xl">{state === 'working' ? 'Verifying…' : state === 'ok' ? 'Email verified' : 'Link not valid'}</h1>
      {state === 'bad' && <p className="text-sm text-mute">The link may have expired. Log in and choose “Resend” to get a new one.</p>}
      {state !== 'working' && <button className="btn btn-primary" onClick={() => nav('/')}>Continue</button>}
    </div></main>)
}

function VerifyBanner() {
  const toast = useApp(s => s.toast)
  return (
    <div className="flex items-center gap-2 border-b border-line bg-panel px-4 py-2 text-sm">
      <span>Please verify your email address. Check your inbox for the link.</span>
      <button className="underline" onClick={() => api('/api/auth/resend-verification', { method: 'POST', body: {} }).then(() => toast('Verification email sent')).catch(e => toast(errText(e), 'err'))}>Resend</button>
    </div>)
}

const nav = [{ to: '/', label: 'Home', Icon: Home }, { to: '/chat', label: 'Chat', Icon: MessageSquare }, { to: '/documents', label: 'Documents', Icon: FileText }, { to: '/images', label: 'Images', Icon: ImageIcon }, { to: '/settings', label: 'Settings', Icon: SettingsIcon }]

export default function App() {
  const { token, user, logout, theme, toggleTheme, toasts } = useApp()
  const { pathname } = useLocation()
  const setTheme = useApp(s => s.setTheme)
  useEffect(() => { if (token) api('/api/settings').then(s => { if (s.theme !== 'system') setTheme(s.theme) }).catch(() => {}) }, [token])
  const toastHost = (
    <div className="fixed bottom-4 right-4 z-50 space-y-2" role="status" aria-live="polite">
      {toasts.map(t => <div key={t.id} className={`rounded-md border px-3 py-2 text-sm shadow-sm ${t.kind === 'err' ? 'border-red-500 bg-panel text-red-600 dark:text-red-400' : 'border-line bg-panel'}`}>{t.text}</div>)}
    </div>)
  if (pathname === '/reset') return <><Reset />{toastHost}</>
  if (pathname === '/verify') return <><Verify />{toastHost}</>
  if (!token) return <>{<Auth />}{toastHost}</>
  return (
    <div className="flex h-full flex-col md:flex-row">
      <nav className="flex items-center gap-1 border-b border-line bg-panel p-2 md:w-52 md:flex-col md:items-stretch md:border-b-0 md:border-r md:p-3" aria-label="Main">
        <span className="px-2 font-serif text-xl md:pb-3">Atlas</span>
        {nav.map(({ to, label, Icon }) => (
          <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => `flex items-center gap-2 rounded-md px-2 py-2 text-sm ${isActive ? 'bg-accent text-accent-ink' : 'hover:bg-bg'}`}><Icon size={16} />{label}</NavLink>))}
        <div className="ml-auto flex items-center gap-1 md:ml-0 md:mt-auto md:flex-col md:items-stretch">
          <span className="hidden truncate px-2 text-xs text-mute md:block">{user?.email}</span>
          <button className="btn" onClick={toggleTheme} aria-label="Toggle theme">{theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}<span className="hidden md:inline">Theme</span></button>
          <button className="btn" onClick={logout}><LogOut size={16} /><span className="hidden md:inline">Log out</span></button>
        </div>
      </nav>
      <div className="flex min-h-0 flex-1 flex-col">
        {user && !user.email_verified && <VerifyBanner />}
        <div className="min-h-0 flex-1">
        <Routes>
          <Route path="/" element={<Dashboard />} /><Route path="/chat" element={<Chat />} /><Route path="/settings" element={<Settings />} /><Route path="/documents" element={<Documents />} /><Route path="/images" element={<Images />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
        </div>
      </div>
      {toastHost}
    </div>)
}
