import { api } from './api'
import type { Group } from './types'

const inFlight = new Map<string, Promise<boolean>>()

export function groupIconKey(group: Group): string {
  return `${group.id}:${group.name}:${group.description ?? ''}`
}

export function ensureGroupIcon(token: string, group: Group): Promise<boolean> {
  if (group.icon || group.my_role !== 'admin' || group.archived_at) {
    return Promise.resolve(false)
  }
  const existing = inFlight.get(group.id)
  if (existing) {
    return existing
  }
  const request = api
    .suggestGroupIcon(token, group.id)
    .then(() => true)
    .catch(() => false)
    .finally(() => {
      inFlight.delete(group.id)
    })
  inFlight.set(group.id, request)
  return request
}
