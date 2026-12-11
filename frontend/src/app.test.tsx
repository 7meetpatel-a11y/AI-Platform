import { render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from './api'
import { useApp } from './store'
import { Empty, Md } from './ui'

const reply = (status: number, body: unknown) => vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } }))
beforeEach(() => { localStorage.clear(); useApp.setState({ token: null, user: null }) })
afterEach(() => vi.unstubAllGlobals())

describe('api', () => {
  it('sends the login token and parses JSON', async () => {
    const f = reply(200, { ok: 1 }); vi.stubGlobal('fetch', f); useApp.setState({ token: 'abc' })
    expect(await api('/api/x')).toEqual({ ok: 1 })
    expect((f.mock.calls[0][1].headers as any).Authorization).toBe('Bearer abc')
  })
  it('turns server errors into readable messages', async () => {
    vi.stubGlobal('fetch', reply(400, { detail: { rejected: [{ filename: 'a.exe', reason: 'Unsupported type .exe' }] } }))
    await expect(api('/api/documents/upload', { form: new FormData() })).rejects.toThrow('a.exe: Unsupported type .exe')
    vi.stubGlobal('fetch', reply(422, { detail: [{ msg: 'Prompt must be at least 3 characters' }] }))
    await expect(api('/api/images/generate', { body: {} })).rejects.toBeInstanceOf(ApiError)
  })
  it('logs the user out on 401', async () => {
    useApp.setState({ token: 'old' }); vi.stubGlobal('fetch', reply(401, { detail: 'Invalid or expired token' }))
    await expect(api('/api/auth/me')).rejects.toThrow()
    expect(useApp.getState().token).toBeNull()
  })
})

describe('store', () => {
  it('toggles the dark class and remembers the choice', () => {
    const before = useApp.getState().theme; useApp.getState().toggleTheme()
    expect(document.documentElement.classList.contains('dark')).toBe(before === 'light')
    expect(localStorage.getItem('theme')).not.toBe(before)
  })
})

describe('ui', () => {
  it('renders markdown tables and never raw HTML', () => {
    const { container } = render(<Md text={'| a | b |\n|---|---|\n| 1 | 2 |\n\n<script>alert(1)</script>'} />)
    expect(container.querySelector('table')).not.toBeNull()
    expect(container.querySelector('script')).toBeNull()
  })
  it('shows empty states', () => {
    render(<Empty title="No documents yet" hint="Upload a file" />)
    expect(screen.getByText('No documents yet')).toBeTruthy()
  })
})
