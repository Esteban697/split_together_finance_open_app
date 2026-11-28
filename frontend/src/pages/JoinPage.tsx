import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { useAuth } from '../auth/context'
import { ApiError, api, errorMessage } from '../lib/api'
import type { Group } from '../lib/types'
import { Alert, Button, Card, Spinner } from '../components/ui'

type JoinState =
  | { status: 'working' }
  | { status: 'joined'; group: Group }
  | { status: 'already-member' }
  | { status: 'error'; message: string }

export function JoinPage() {
  const { token: invitationToken } = useParams<{ token: string }>()
  const { token } = useAuth()
  const [state, setState] = useState<JoinState>({ status: 'working' })
  const acceptStarted = useRef(false)

  useEffect(() => {
    if (!token || !invitationToken || acceptStarted.current) {
      return
    }
    acceptStarted.current = true

    api.acceptInvitation(token, invitationToken).then(
      (result) => {
        setState({ status: 'joined', group: result.group })
      },
      (joinError: unknown) => {
        if (joinError instanceof ApiError && joinError.code === 'ALREADY_MEMBER') {
          setState({ status: 'already-member' })
          return
        }
        setState({ status: 'error', message: errorMessage(joinError) })
      },
    )
  }, [token, invitationToken])

  return (
    <div className="flex justify-center py-8">
      <Card className="w-full max-w-md space-y-4 p-6 text-center">
        {state.status === 'working' ? (
          <>
            <div className="flex justify-center text-mint-300">
              <Spinner className="size-6" />
            </div>
            <h1 className="text-lg font-semibold text-white">Joining group…</h1>
            <p className="text-sm text-slate-400">Accepting the invitation.</p>
          </>
        ) : null}

        {state.status === 'joined' ? (
          <>
            <h1 className="text-lg font-semibold text-white">
              You joined {state.group.name}
            </h1>
            <p className="text-sm text-slate-400">
              You can now add expenses, see balances and settle up.
            </p>
            <Link to={`/groups/${state.group.id}`}>
              <Button className="w-full">Open group</Button>
            </Link>
          </>
        ) : null}

        {state.status === 'already-member' ? (
          <>
            <h1 className="text-lg font-semibold text-white">
              You are already a member
            </h1>
            <p className="text-sm text-slate-400">
              This invite was used before, or you already belong to the group.
            </p>
            <Link to="/groups">
              <Button className="w-full" variant="secondary">
                Go to your groups
              </Button>
            </Link>
          </>
        ) : null}

        {state.status === 'error' ? (
          <>
            <h1 className="text-lg font-semibold text-white">
              Could not accept the invite
            </h1>
            <Alert>{state.message}</Alert>
            <p className="text-xs text-slate-500">
              Invite links are single-use and expire after 7 days. Ask an admin for a new
              link.
            </p>
            <Link to="/groups">
              <Button className="w-full" variant="secondary">
                Back to groups
              </Button>
            </Link>
          </>
        ) : null}
      </Card>
    </div>
  )
}
