export type Theme = 'dark' | 'light'

const preferenceKey = 'chfs-theme'

export function getInitialTheme(): Theme {
  try {
    const saved = window.localStorage.getItem(preferenceKey)

    if (saved === 'light' || saved === 'dark') {
      return saved
    }
  } catch {
    // The theme still works when browser storage is unavailable.
  }

  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

export function applyTheme(theme: Theme) {
  document.documentElement.dataset.theme = theme
}

export function saveTheme(theme: Theme) {
  try {
    window.localStorage.setItem(preferenceKey, theme)
  } catch {
    // Keep the current theme for this session when storage is unavailable.
  }
}
