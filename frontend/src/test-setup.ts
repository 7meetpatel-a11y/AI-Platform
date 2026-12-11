// jsdom has no matchMedia; the store reads it at import time
Object.defineProperty(window, 'matchMedia', { value: (q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {} }) })
