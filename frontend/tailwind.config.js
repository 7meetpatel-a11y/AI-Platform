export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'], darkMode: 'class',
  theme: { extend: {
    colors: { bg: 'var(--bg)', panel: 'var(--panel)', ink: 'var(--ink)', mute: 'var(--mute)', line: 'var(--line)', accent: 'var(--accent)', 'accent-ink': 'var(--accent-ink)', mark: 'var(--mark)' },
    fontFamily: { sans: ['"Schibsted Grotesk"', 'system-ui', 'sans-serif'], serif: ['Newsreader', 'Georgia', 'serif'] } } },
}
