import { Moon, Sun } from 'lucide-react'

import { useTheme } from '../hooks/useTheme'

export function ThemeToggle() {
  const { theme, toggle } = useTheme()
  const next = theme === 'dark' ? 'light' : 'dark'
  const Icon = theme === 'dark' ? Sun : Moon

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={`Switch to ${next} theme`}
      title={`Switch to ${next} theme`}
      className="grid h-9 w-9 place-items-center rounded-lg text-muted transition-colors duration-150 ease-soft hover:bg-raised hover:text-text"
    >
      <Icon size={18} strokeWidth={1.5} aria-hidden />
    </button>
  )
}
