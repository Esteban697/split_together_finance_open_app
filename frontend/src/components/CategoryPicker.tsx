import { useState } from 'react'

import { useI18n } from '../i18n'
import { cn } from '../lib/cn'
import { EXPENSE_CATEGORIES, categoryLabel } from '../lib/format'
import { CategoryIcon } from './CategoryIcon'
import { ChevronDownIcon, SparklesIcon } from './icons'
import { Button, Dialog } from './ui'

export function CategoryPicker({
  value,
  onChange,
  suggested,
}: {
  value: string
  onChange: (category: string) => void
  suggested?: string | null
}) {
  const { t } = useI18n()
  const [open, setOpen] = useState(false)

  function choose(category: string) {
    onChange(category)
    setOpen(false)
  }

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="flex min-h-[4.5rem] w-full min-w-0 items-center gap-3 rounded-2xl border border-white/10 bg-night-900 p-3 text-left transition hover:border-mint-400/30 hover:bg-white/[0.06]"
      >
        <CategoryIcon category={value} className="size-12" />
        <span className="min-w-0 flex-1">
          <span className="block text-xs font-semibold uppercase tracking-wide text-slate-400">
            {t('expenses.form.categoryLabel')}
          </span>
          <span className="mt-0.5 block truncate text-sm font-medium text-white">
            {categoryLabel(value, t)}
          </span>
        </span>
        {suggested && suggested !== value ? (
          <span className="flex items-center gap-1 rounded-full bg-mint-400/15 px-2 py-1 text-[10px] font-semibold uppercase tracking-wide text-mint-200">
            <SparklesIcon className="size-3" />
            {t('categories.suggested')}
          </span>
        ) : null}
        <ChevronDownIcon className="size-4 shrink-0 text-slate-500" />
      </button>

      <Dialog
        open={open}
        onClose={() => setOpen(false)}
        title={t('categories.choose')}
      >
        <div className="max-h-[65svh] overflow-y-auto pr-1">
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
            {EXPENSE_CATEGORIES.map((category) => {
              const selected = category === value
              const isSuggested = category === suggested
              return (
                <button
                  key={category}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => choose(category)}
                  className={cn(
                    'relative flex flex-col items-center gap-2 rounded-2xl border p-3 text-center transition',
                    selected
                      ? 'border-mint-400/60 bg-mint-400/10'
                      : 'border-white/10 bg-white/[0.03] hover:bg-white/[0.07]',
                  )}
                >
                  <CategoryIcon category={category} className="size-14" />
                  <span className="text-xs font-medium text-slate-200">
                    {categoryLabel(category, t)}
                  </span>
                  {isSuggested ? (
                    <span className="absolute right-2 top-2 flex items-center gap-1 rounded-full bg-mint-400/20 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-mint-200">
                      <SparklesIcon className="size-2.5" />
                      {t('categories.suggested')}
                    </span>
                  ) : null}
                </button>
              )
            })}
          </div>
        </div>
        <div className="mt-4 flex justify-end">
          <Button variant="ghost" onClick={() => setOpen(false)}>
            {t('common.close')}
          </Button>
        </div>
      </Dialog>
    </>
  )
}
