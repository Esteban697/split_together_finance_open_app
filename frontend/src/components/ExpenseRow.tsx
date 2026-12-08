import { Link } from 'react-router-dom'

import { useI18n } from '../i18n'
import { categoryLabel, formatDate, formatMoney } from '../lib/format'
import type { Expense } from '../lib/types'
import { ReceiptIcon } from './icons'

export function ExpenseRow({
  expense,
  memberNames,
  meId,
  to,
  groupName,
}: {
  expense: Expense
  memberNames: Map<string, string>
  meId: string | null
  to: string
  groupName?: string
}) {
  const { locale, t } = useI18n()
  const singlePayer =
    expense.payer_allocations.length === 1 ? expense.payer_allocations[0] : null
  const payerName = singlePayer
    ? (memberNames.get(singlePayer.user_id) ?? t('common.memberFallback'))
    : null
  const myShare = meId
    ? expense.allocations.find((allocation) => allocation.user_id === meId)?.amount_minor
    : undefined

  return (
    <Link
      to={to}
      className="flex items-center gap-3 rounded-xl border border-white/10 bg-white/5 p-3 transition hover:border-mint-400/30 hover:bg-white/[0.07]"
    >
      <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-white/5 text-slate-300">
        <ReceiptIcon className="size-4" />
      </span>

      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-white">{expense.description}</p>
        <p className="mt-0.5 line-clamp-2 text-xs text-slate-500">
          {formatDate(expense.expense_date, locale)} · {categoryLabel(expense.category, t)}
          {payerName ? ` · ${t('expenses.paidBy', { name: payerName })}` : ''}
          {groupName ? ` · ${groupName}` : ''}
        </p>
      </div>

      <div className="shrink-0 text-right">
        <p className="text-sm font-medium text-white">
          {formatMoney(expense.amount_minor, expense.currency, locale)}
        </p>
        {myShare !== undefined ? (
          <p className="text-xs text-slate-500">
            {t('expenses.yourShare', {
              amount: formatMoney(myShare, expense.currency, locale),
            })}
          </p>
        ) : null}
      </div>
    </Link>
  )
}
