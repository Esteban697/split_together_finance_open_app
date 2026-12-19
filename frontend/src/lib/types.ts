export type Role = 'member' | 'admin'
export type MemberStatus = 'invited' | 'active' | 'removed'
export type SplitMethod = 'equal' | 'exact' | 'percentage' | 'weighted' | 'itemized'

export type AvatarColor =
  | 'mint'
  | 'sky'
  | 'violet'
  | 'amber'
  | 'rose'
  | 'lime'
  | 'cyan'
  | 'fuchsia'
  | 'orange'
  | 'emerald'

export interface Me {
  id: string
  email: string | null
  display_name: string
  default_currency: string
  avatar_color: AvatarColor | null
  created_at: string
}

export interface MeUpdate {
  display_name?: string
  default_currency?: string
  avatar_color?: AvatarColor | null
}

export interface TelegramLinkStart {
  token: string
  expires_at: string
}

export interface TelegramLinkStatus {
  linked: boolean
  telegram_id: number | null
  linked_at: string | null
}

export type GroupPulseState =
  | 'archived'
  | 'settled'
  | 'active'
  | 'open_balance'
  | 'quiet'

export interface GroupPulse {
  state: GroupPulseState
  last_activity: string | null
  expense_count: number
  total_spend_minor: number
  settled: boolean
  budget_status:
    | 'budget_only'
    | 'not_started'
    | 'insufficient_data'
    | 'on_track'
    | 'over_budget'
    | 'completed'
    | null
  budget_percent_used: number | null
  budget_remaining_minor: number | null
}

export interface GroupInsight {
  kind: 'category_mix' | 'largest_expense' | 'top_contributor'
  params: Record<string, string | number>
}

export interface GroupIntelligence {
  group_id: string
  currency: string
  generated_at: string
  pulse: GroupPulse
  insights: GroupInsight[]
}

export type AlertType =
  | 'over_budget'
  | 'budget_period_ending'
  | 'inactive_open_balance'
  | 'new_activity'

export interface AlertItem {
  id: string
  type: AlertType
  severity: 'info' | 'warning'
  group_id: string
  group_name: string
  currency: string
  params: Record<string, string | number>
}

export interface RecapCategory {
  category: string
  percent: number
}

export interface RecapContributor {
  display_name: string
  amount_minor: number
}

export interface GroupRecap {
  group_id: string
  currency: string
  generated_at: string
  archived: boolean
  expense_count: number
  total_spend_minor: number
  period_start: string | null
  period_end: string | null
  top_category: RecapCategory | null
  top_contributor: RecapContributor | null
  settled: boolean
  forecast: GroupForecast | null
  narrative: string | null
  narrative_source: 'ai' | null
}

export interface GroupForecast {
  status:
    | 'budget_only'
    | 'not_started'
    | 'insufficient_data'
    | 'on_track'
    | 'over_budget'
    | 'completed'
  budget_minor: number
  spent_minor: number
  remaining_minor: number
  percent_used: number
  start_date: string | null
  end_date: string | null
  elapsed_days: number | null
  total_days: number | null
  average_daily_minor: number | null
  projected_total_minor: number | null
  projected_over_under_minor: number | null
}

export interface DuplicateCandidate {
  id: string
  description: string
  amount_minor: number
  currency: string
  expense_date: string
}

export interface ExpensePresetSuggestion {
  id: string
  name: string
  split: SplitInput
}

export interface ExpenseSuggestions {
  category: string | null
  confidence: number | null
  source: 'ai' | 'rules' | null
  duplicates: DuplicateCandidate[]
  presets: ExpensePresetSuggestion[]
}

export interface Group {
  id: string
  name: string
  description: string | null
  currency: string
  icon: string | null
  budget_minor: number | null
  start_date: string | null
  end_date: string | null
  created_by: string
  created_at: string
  archived_at: string | null
  my_role: Role
  member_count: number
}

export interface GroupIcon {
  icon: string
  source: 'ai' | 'rules'
}

export interface GroupCreate {
  name: string
  description?: string | null
  currency: string
  icon?: string | null
  budget_minor?: number | null
  start_date?: string | null
  end_date?: string | null
}

export interface GroupUpdate {
  name?: string
  description?: string | null
  currency?: string
  icon?: string | null
  budget_minor?: number | null
  start_date?: string | null
  end_date?: string | null
}

export interface Member {
  user_id: string
  display_name: string
  avatar_color: AvatarColor | null
  role: Role
  status: MemberStatus
  joined_at: string
}

export interface MemberBalance {
  user_id: string
  display_name: string
  avatar_color: AvatarColor | null
  status: MemberStatus
  net_minor: number
}

export interface GroupBalances {
  group_id: string
  currency: string
  members: MemberBalance[]
  total_minor: number
}

export interface SettlementSuggestion {
  from_user_id: string
  from_display_name: string
  to_user_id: string
  to_display_name: string
  amount_minor: number
}

export interface SettlementSuggestions {
  group_id: string
  currency: string
  suggestions: SettlementSuggestion[]
  total_minor: number
  strategy: 'optimized' | 'greedy'
  greedy_transfer_count: number
}

export interface Settlement {
  id: string
  group_id: string
  from_user_id: string
  from_display_name: string
  to_user_id: string
  to_display_name: string
  amount_minor: number
  currency: string
  settlement_date: string
  notes: string | null
  created_by: string
  created_at: string
}

export interface SettlementPage {
  items: Settlement[]
  next_cursor: string | null
}

export interface SettlementCreate {
  from_user_id: string
  to_user_id: string
  amount_minor: number
  settlement_date?: string
  notes?: string | null
}

export interface Allocation {
  user_id: string
  amount_minor: number
}

export interface Expense {
  id: string
  group_id: string
  description: string
  amount_minor: number
  currency: string
  category: string
  expense_date: string
  notes: string | null
  split_method: SplitMethod
  created_by: string
  created_at: string
  updated_at: string
  deleted_at: string | null
  payer_allocations: Allocation[]
  allocations: Allocation[]
}

export interface ExpensePage {
  items: Expense[]
  next_cursor: string | null
}

export interface ExpensePreview {
  valid: boolean
  expense: {
    description: string
    amount_minor: number
    currency: string
    category: string
    expense_date: string
  }
  payer_allocations: Allocation[]
  allocations: Allocation[]
  validation: {
    total_shares_minor: number
    remaining_minor: number
  }
  warnings: string[]
}

export type SplitInput =
  | { method: 'equal'; participant_user_ids: string[] }
  | { method: 'exact'; allocations: Allocation[] }
  | {
      method: 'percentage'
      allocations: Array<{ user_id: string; basis_points: number }>
    }
  | { method: 'weighted'; allocations: Array<{ user_id: string; weight: number }> }
  | {
      method: 'itemized'
      items: Array<{
        description: string
        amount_minor: number
        participant_user_ids: string[]
      }>
    }

export interface ExpenseWrite {
  description: string
  amount_minor: number
  currency: string
  category: string
  expense_date?: string
  payer_allocations: Allocation[]
  split: SplitInput
  notes?: string | null
}

export interface SplitPreset {
  id: string
  group_id: string
  name: string
  split: SplitInput
  created_by: string
  created_at: string
  updated_at: string
}

export type InvitationStatus = 'pending' | 'accepted' | 'declined' | 'revoked'

export interface InviteCandidate {
  user_id: string
  display_name: string
  avatar_color: AvatarColor | null
  email_hint: string | null
}

export interface GroupInvitation {
  id: string
  group_id: string
  invited_user_id: string
  invited_display_name: string
  avatar_color: AvatarColor | null
  email_hint: string | null
  status: InvitationStatus
  created_at: string
}

export interface GroupInvitationStatus {
  id: string
  status: InvitationStatus
  responded_at: string | null
}

export interface MyInvitation {
  id: string
  group_id: string
  group_name: string
  group_icon: string | null
  group_currency: string
  invited_by_display_name: string
  created_at: string
}

export interface InvitationCreated {
  id: string
  group_id: string
  token: string
  expires_at: string
  accept_path: string
}

export interface InvitationRevoked {
  id: string
  group_id: string
  revoked_at: string
}

export interface InvitationAccepted {
  group: Group
  member: Member
}
