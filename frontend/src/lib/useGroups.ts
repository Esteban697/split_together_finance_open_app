import { useEffect, useRef } from 'react'

import { useAuth } from '../auth/context'
import { api } from './api'
import { ensureGroupIcon, groupIconKey } from './groupIcons'
import type { Group, GroupBalances } from './types'
import { useAsync } from './useAsync'

export interface GroupWithBalance {
  group: Group
  balance: GroupBalances | null
}

export function useGroupsWithBalances(includeArchived = false) {
  const { token, me } = useAuth()
  const result = useAsync<GroupWithBalance[]>(async () => {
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
  const attempted = useRef(new Set<string>())
  const { data, reload } = result

  useEffect(() => {
    if (!token || !data) {
      return
    }
    const pending = data
      .map((entry) => entry.group)
      .filter(
        (group) =>
          !group.icon &&
          group.my_role === 'admin' &&
          group.archived_at === null &&
          !attempted.current.has(groupIconKey(group)),
      )
    if (pending.length === 0) {
      return
    }
    for (const group of pending) {
      attempted.current.add(groupIconKey(group))
    }

    let active = true
    void Promise.all(pending.map((group) => ensureGroupIcon(token, group))).then(
      (chosen) => {
        if (active && chosen.some(Boolean)) {
          reload()
        }
      },
    )
    return () => {
      active = false
    }
  }, [token, data, reload])

  return result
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
