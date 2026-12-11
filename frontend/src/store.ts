import { create } from 'zustand'
export type User = { id: number; name: string; email: string; email_verified?: boolean }
type Toast = { id: number; text: string; kind: 'ok' | 'err' }
interface S {
  token: string | null; user: User | null; theme: 'light' | 'dark'; toasts: Toast[]
  login: (t: string, u: User) => void; logout: () => void; toggleTheme: () => void; setTheme: (t: 'light' | 'dark') => void; toast: (text: string, kind?: 'ok' | 'err') => void
}
const theme0 = (localStorage.getItem('theme') as 'light' | 'dark') ?? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
document.documentElement.classList.toggle('dark', theme0 === 'dark')
export const useApp = create<S>((set, get) => ({
  token: localStorage.getItem('token'), user: JSON.parse(localStorage.getItem('user') ?? 'null'), theme: theme0, toasts: [],
  login: (token, user) => { localStorage.setItem('token', token); localStorage.setItem('user', JSON.stringify(user)); set({ token, user }) },
  logout: () => { localStorage.removeItem('token'); localStorage.removeItem('user'); set({ token: null, user: null }) },
  setTheme: (theme) => { localStorage.setItem('theme', theme); document.documentElement.classList.toggle('dark', theme === 'dark'); set({ theme }) },
  toggleTheme: () => { const theme = get().theme === 'dark' ? 'light' : 'dark'; localStorage.setItem('theme', theme)
    document.documentElement.classList.toggle('dark', theme === 'dark'); set({ theme }) },
  toast: (text, kind = 'ok') => { const id = Date.now() + Math.random(); set(s => ({ toasts: [...s.toasts, { id, text, kind }] }))
    setTimeout(() => set(s => ({ toasts: s.toasts.filter(t => t.id !== id) })), 4500) },
}))
