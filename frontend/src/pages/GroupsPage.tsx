import { useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { useAuth } from '../auth/context'
import { useI18n } from '../i18n'
import { errorMessage } from '../lib/api'
import { useGroupsWithBalances } from '../lib/useGroups'
import { CreateGroupDialog, GroupsGrid } from '../components/groups'
import { PendingInvitationsCard } from '../components/PendingInvitationsCard'
import {
  Alert,
  Button,
  EmptyState,
  PageSpinner,
} from '../components/ui'
import { PlusIcon } from '../components/icons'

export function GroupsPage() {
  const { me } = useAuth()
  const { t } = useI18n()
  const navigate = useNavigate()
  const [includeArchived, setIncludeArchived] = useState(false)
  const { data, loading, error, reload } = useGroupsWithBalances(includeArchived)
  const entries = data ?? []
  const [createOpen, setCreateOpen] = useState(false)

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between gap-4">
        <h1 className="text-2xl font-semibold tracking-tight text-white">
          {t('groups.title')}
        </h1>
        <Button onClick={() => setCreateOpen(true)}>
          <PlusIcon className="size-4" />
          {t('groups.newGroup')}
        </Button>
      </div>

      <PendingInvitationsCard onAccepted={reload} />

      <label className="inline-flex items-center gap-2 text-sm text-slate-400">
        <input
          type="checkbox"
          className="size-4 rounded border-white/20 bg-night-900 accent-mint-400"
          checked={includeArchived}
          onChange={(event) => setIncludeArchived(event.target.checked)}
        />
        {t('groups.includeArchived')}
      </label>

      {error ? (
        <Alert>{errorMessage(error, t)}</Alert>
      ) : loading ? (
        <PageSpinner />
      ) : entries.length === 0 ? (
        <EmptyState
          title={t('groups.emptyTitle')}
          action={
            <Button onClick={() => setCreateOpen(true)}>{t('groups.createGroup')}</Button>
          }
        >
          {t('groups.emptyBody')}
        </EmptyState>
      ) : (
        <GroupsGrid entries={entries} userId={me?.id ?? null} />
      )}

      <CreateGroupDialog
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        onCreated={(group) => {
          setCreateOpen(false)
          reload()
          navigate(`/groups/${group.id}`)
        }}
      />
    </div>
  )
}
