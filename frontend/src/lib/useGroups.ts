import { useAuth } from '../auth/context'
import { api } from './api'
import type { Group, GroupBalances } from './types'
import { useAsync } from './useAsync'

export interface GroupWithBalance {
  group: Group
  balance: GroupBalances | null
}

export function useGroupsWithBalances(includeArchived = false) {
  const { token, me } = useAuth()

  return useAsync<GroupWithBalance[]>(async () => {
    if (!token) {
      return []
    }
    const groups = await api.listGroups(token, includeArchived)
    return Promise.all(
      groups.map(async (group) => {
        try {
          return { group, balance: await api.getBalances(token, group.id) }
        } catch {
          return { group, balance: null }
        }
      }),
    )
  }, [token, me?.id, includeArchived])
}

export function myNet(
  balance: GroupBalances | null,
  userId: string | null | undefined,
): number | null {
  if (!balance || !userId) {
    return null
  }
  return balance.members.find((member) => member.user_id === userId)?.net_minor ?? null
}

export function currencyTotals(
  entries: GroupWithBalance[],
  userId: string | null | undefined,
): Map<string, number> {
  const totals = new Map<string, number>()
  for (const entry of entries) {
    const net = myNet(entry.balance, userId)
    if (net === null) {
      continue
    }
    totals.set(entry.group.currency, (totals.get(entry.group.currency) ?? 0) + net)
  }
  return totals
}
