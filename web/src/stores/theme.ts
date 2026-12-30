import { create } from 'zustand'

export type ThemeMode = 'light' | 'dark' | 'system'

const STORAGE_KEY = 'tradehub-theme'

function readStoredMode(): ThemeMode {
    if (typeof window === 'undefined') return 'system'
    try {
        const stored = localStorage.getItem(STORAGE_KEY)
        if (stored === 'light' || stored === 'dark' || stored === 'system') return stored
    } catch {
        /* ignore */
    }
    return 'system'
}

function prefersDark(): boolean {
    return typeof window !== 'undefined' && typeof window.matchMedia === 'function'
        ? window.matchMedia('(prefers-color-scheme: dark)').matches
        : false
}

export const isDarkFor = (mode: ThemeMode, systemDark: boolean) =>
    mode === 'system' ? systemDark : mode === 'dark'

const applyDark = (dark: boolean) => {
    if (typeof document !== 'undefined') {
        document.documentElement.classList.toggle('dark', dark)
    }
}

interface ThemeState {
    mode: ThemeMode
    systemDark: boolean
    setMode: (next: ThemeMode) => void
    toggle: () => void
}

export const useTheme = create<ThemeState>((set, get) => ({
    mode: readStoredMode(),
    systemDark: prefersDark(),
    setMode: (next) => {
        set({ mode: next })
        try {
            localStorage.setItem(STORAGE_KEY, next)
        } catch {
            /* storage unavailable (private mode) — fall back to in-memory only */
        }
        applyDark(isDarkFor(next, get().systemDark))
    },
    /** Flip between explicit light and dark, leaving `system` behind. */
    toggle: () => get().setMode(isDarkFor(get().mode, get().systemDark) ? 'light' : 'dark'),
}))

if (typeof window !== 'undefined' && typeof window.matchMedia === 'function') {
    window
        .matchMedia('(prefers-color-scheme: dark)')
        .addEventListener('change', (event) => {
            useTheme.setState({ systemDark: event.matches })
            applyDark(isDarkFor(useTheme.getState().mode, event.matches))
        })
}

// Sync the html class with the boot script's pre-paint decision.
applyDark(isDarkFor(useTheme.getState().mode, useTheme.getState().systemDark))

export const useIsDark = () => useTheme((s) => isDarkFor(s.mode, s.systemDark))
