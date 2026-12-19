import { translateApiError } from '../i18n'
import type { Translate } from '../i18n/translations'
import type {
  AlertItem,
  Expense,
  ExpensePage,
  ExpensePreview,
  ExpenseSuggestions,
  ExpenseWrite,
  Group,
  GroupBalances,
  GroupCreate,
  GroupIcon,
  GroupIntelligence,
  GroupInvitation,
  GroupInvitationStatus,
  GroupRecap,
  GroupUpdate,
  InvitationAccepted,
  InvitationCreated,
  InvitationRevoked,
  InviteCandidate,
  Me,
  MeUpdate,
  Member,
  MyInvitation,
  Settlement,
  SettlementCreate,
  SettlementPage,
  SettlementSuggestions,
  SplitInput,
  SplitPreset,
  TelegramLinkStart,
  TelegramLinkStatus,
} from './types'

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? '/api/v1'

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: Array<Record<string, unknown>>

  constructor(
    status: number,
    code: string,
    message: string,
    details: Array<Record<string, unknown>>,
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

interface ErrorEnvelope {
  error?: {
    code?: string
    message?: string
    details?: Array<Record<string, unknown>>
  }
}

interface RequestOptions {
  token?: string
  method?: string
  body?: unknown
  headers?: Record<string, string>
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = {}
  if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json'
  }
  if (options.token) {
    headers.Authorization = `Bearer ${options.token}`
  }
  Object.assign(headers, options.headers)

  const response = await fetch(`${API_BASE}${path}`, {
    method: options.method ?? 'GET',
    headers,
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
  })

  const payload = (await response.json().catch(() => null)) as
    | { data?: T }
    | ErrorEnvelope
    | null

  if (!response.ok) {
    const error = (payload as ErrorEnvelope | null)?.error
    throw new ApiError(
      response.status,
      error?.code ?? 'HTTP_ERROR',
      error?.message ?? `Request failed with status ${response.status}.`,
      error?.details ?? [],
    )
  }

  if (payload === null || !('data' in payload)) {
    throw new ApiError(502, 'INVALID_RESPONSE', 'The API returned an unexpected response.', [])
  }
  return payload.data as T
}

function queryString(params: Record<string, string | number | null | undefined>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== null && value !== undefined && value !== '') {
      search.set(key, String(value))
    }
  }
  const encoded = search.toString()
  return encoded ? `?${encoded}` : ''
}

export interface ExpenseListParams {
  limit?: number
  cursor?: string | null
  category?: string
  from_date?: string
  to_date?: string
  q?: string
  payer_id?: string
  participant_id?: string
}

export const api = {
  getMe: (token: string) => request<Me>('/me', { token }),

  getAlerts: (token: string, since?: string) =>
    request<AlertItem[]>(`/alerts${queryString({ since })}`, { token }),

  updateMe: (token: string, body: MeUpdate) =>
    request<Me>('/me', { token, method: 'PATCH', body }),

  listGroups: (token: string, includeArchived = false) =>
    request<Group[]>(`/groups${includeArchived ? '?include_archived=true' : ''}`, { token }),

  createGroup: (token: string, body: GroupCreate) =>
    request<Group>('/groups', { token, method: 'POST', body }),

  getGroup: (token: string, groupId: string) =>
    request<Group>(`/groups/${groupId}`, { token }),

  getGroupIntelligence: (token: string, groupId: string) =>
    request<GroupIntelligence>(`/groups/${groupId}/intelligence`, { token }),

  getGroupRecap: (token: string, groupId: string, language: 'en' | 'es') =>
    request<GroupRecap>(`/groups/${groupId}/recap?language=${language}`, { token }),

  updateGroup: (token: string, groupId: string, body: GroupUpdate) =>
    request<Group>(`/groups/${groupId}`, { token, method: 'PATCH', body }),

  archiveGroup: (token: string, groupId: string) =>
    request<Group>(`/groups/${groupId}/archive`, { token, method: 'POST' }),

  suggestGroupIcon: (token: string, groupId: string) =>
    request<GroupIcon>(`/groups/${groupId}/icon/suggest`, {
      token,
      method: 'POST',
    }),

  listMembers: (token: string, groupId: string) =>
    request<Member[]>(`/groups/${groupId}/members`, { token }),

  removeMember: (token: string, groupId: string, userId: string) =>
    request<Member>(`/groups/${groupId}/members/${userId}`, {
      token,
      method: 'DELETE',
    }),

  createInvitation: (token: string, groupId: string) =>
    request<InvitationCreated>(`/groups/${groupId}/invitations`, {
      token,
      method: 'POST',
      body: {},
    }),

  revokeInvitation: (token: string, groupId: string, invitationId: string) =>
    request<InvitationRevoked>(`/groups/${groupId}/invitations/${invitationId}`, {
      token,
      method: 'DELETE',
    }),

  acceptInvitation: (token: string, invitationToken: string) =>
    request<InvitationAccepted>('/invitations/accept', {
      token,
      method: 'POST',
      body: { token: invitationToken },
    }),

  searchInviteCandidates: (token: string, groupId: string, q: string) =>
    request<InviteCandidate[]>(
      `/groups/${groupId}/invite-candidates${queryString({ q })}`,
      { token },
    ),

  listPendingInvitees: (token: string, groupId: string) =>
    request<GroupInvitation[]>(`/groups/${groupId}/invitees`, { token }),

  createInvitee: (token: string, groupId: string, userId: string) =>
    request<GroupInvitation>(`/groups/${groupId}/invitees`, {
      token,
      method: 'POST',
      body: { user_id: userId },
    }),

  revokeInvitee: (token: string, groupId: string, invitationId: string) =>
    request<GroupInvitationStatus>(
      `/groups/${groupId}/invitees/${invitationId}`,
      { token, method: 'DELETE' },
    ),

  listMyInvitations: (token: string) =>
    request<MyInvitation[]>('/me/invitations', { token }),

  acceptMyInvitation: (token: string, invitationId: string) =>
    request<InvitationAccepted>(`/me/invitations/${invitationId}/accept`, {
      token,
      method: 'POST',
    }),

  declineMyInvitation: (token: string, invitationId: string) =>
    request<GroupInvitationStatus>(`/me/invitations/${invitationId}/decline`, {
      token,
      method: 'POST',
    }),

  listExpenses: (token: string, groupId: string, params: ExpenseListParams = {}) =>
    request<ExpensePage>(`/groups/${groupId}/expenses${queryString({ ...params })}`, {
      token,
    }),

  previewExpense: (token: string, groupId: string, body: ExpenseWrite) =>
    request<ExpensePreview>(`/groups/${groupId}/expenses/preview`, {
      token,
      method: 'POST',
      body,
    }),

  getExpenseSuggestions: (
    token: string,
    groupId: string,
    body: {
      description: string
      amount_minor?: number
      expense_date?: string
      expense_id?: string
    },
  ) =>
    request<ExpenseSuggestions>(`/groups/${groupId}/expenses/suggestions`, {
      token,
      method: 'POST',
      body,
    }),

  createExpense: (
    token: string,
    groupId: string,
    body: ExpenseWrite,
    idempotencyKey?: string,
  ) =>
    request<Expense>(`/groups/${groupId}/expenses`, {
      token,
      method: 'POST',
      body,
      headers: idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : undefined,
    }),

  getExpense: (token: string, expenseId: string) =>
    request<Expense>(`/expenses/${expenseId}`, { token }),

  updateExpense: (token: string, expenseId: string, body: ExpenseWrite) =>
    request<Expense>(`/expenses/${expenseId}`, { token, method: 'PATCH', body }),

  deleteExpense: (token: string, expenseId: string) =>
    request<Expense>(`/expenses/${expenseId}`, { token, method: 'DELETE' }),

  getBalances: (token: string, groupId: string) =>
    request<GroupBalances>(`/groups/${groupId}/balances`, { token }),

  getSettlementSuggestions: (token: string, groupId: string) =>
    request<SettlementSuggestions>(`/groups/${groupId}/settlements/suggestions`, {
      token,
    }),

  listSettlements: (token: string, groupId: string, limit = 25, cursor?: string | null) =>
    request<SettlementPage>(
      `/groups/${groupId}/settlements${queryString({ limit, cursor })}`,
      { token },
    ),

  createSettlement: (token: string, groupId: string, body: SettlementCreate) =>
    request<Settlement>(`/groups/${groupId}/settlements`, {
      token,
      method: 'POST',
      body,
    }),

  listPresets: (token: string, groupId: string) =>
    request<SplitPreset[]>(`/groups/${groupId}/split-presets`, { token }),

  createPreset: (
    token: string,
    groupId: string,
    body: { name: string; split: SplitInput },
  ) =>
    request<SplitPreset>(`/groups/${groupId}/split-presets`, {
      token,
      method: 'POST',
      body,
    }),

  deletePreset: (token: string, groupId: string, presetId: string) =>
    request<SplitPreset>(`/groups/${groupId}/split-presets/${presetId}`, {
      token,
      method: 'DELETE',
    }),

  getTelegramLinkStatus: (token: string) =>
    request<TelegramLinkStatus>('/integrations/telegram/link/status', { token }),

  startTelegramLink: (token: string) =>
    request<TelegramLinkStart>('/integrations/telegram/link/start', {
      token,
      method: 'POST',
    }),

  unlinkTelegram: (token: string) =>
    request<TelegramLinkStatus>('/integrations/telegram/link', {
      token,
      method: 'DELETE',
    }),
}

export function errorMessage(error: unknown, t?: Translate): string {
  if (error instanceof ApiError) {
    if (t) {
      const translated = translateApiError(t, error.code)
      if (translated) {
        return translated
      }
    }
    const first = error.details[0]
    const reason = typeof first?.reason === 'string' ? first.reason : null
    return reason ? `${error.message} (${reason})` : error.message
  }
  if (error instanceof Error) {
    return error.message
  }
  return t ? t('common.genericError') : 'Something went wrong.'
}
