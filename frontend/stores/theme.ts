import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'

export type ThemeMode = 'light' | 'dark' | 'system'

const STORAGE_KEY = 'tradehub-theme'

/**
 * Theme state.
 *
 * The visual work happens entirely in CSS: `style.css` defines every semantic
 * token twice (under `:root` and under `.dark`). All this store does is decide
 * which one is in force, by toggling the `dark` class on <html>.
 */
export const useThemeStore = defineStore('theme', () => {
  const mode = ref<ThemeMode>(readStoredMode())

  const prefersDark = ref(
    typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia('(prefers-color-scheme: dark)').matches
      : false,
  )

  /** Whether the dark token set is currently in force. */
  const isDark = computed(() =>
    mode.value === 'system' ? prefersDark.value : mode.value === 'dark',
  )

  if (typeof window !== 'undefined' && typeof window.matchMedia === 'function') {
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', (event) => {
      prefersDark.value = event.matches
    })
  }

  watch(
    isDark,
    (dark) => {
      document.documentElement.classList.toggle('dark', dark)
    },
    { immediate: true },
  )

  watch(mode, (next) => {
    try {
      localStorage.setItem(STORAGE_KEY, next)
    } catch {
      /* storage unavailable (private mode) — fall back to in-memory only */
    }
  })

  function setMode(next: ThemeMode) {
    mode.value = next
  }

  /** Flip between explicit light and dark, leaving `system` behind. */
  function toggle() {
    mode.value = isDark.value ? 'light' : 'dark'
  }

  return { mode, isDark, setMode, toggle }
})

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
