import { Outlet } from 'react-router-dom'
import { Brand } from './Brand'
import { ModeBadge } from './ModeBadge'

export function AppLayout() {
  return (
    <div className="min-h-dvh">
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/90 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6 lg:px-10">
          <Brand />
          <div className="flex items-center gap-3">
            <p className="hidden text-xs text-slate-400 sm:block">㈜에이아이웍스 산학협력 · 종합설계2</p>
            <ModeBadge />
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6 lg:px-10 lg:py-10">
        <Outlet />
      </main>
    </div>
  )
}
