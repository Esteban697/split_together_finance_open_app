import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'

import { useAuth } from '../auth/context'
import { useI18n } from '../i18n'
import { ApiError, api, errorMessage } from '../lib/api'
import type { Group } from '../lib/types'
import { Alert, Button, Card, Spinner } from '../components/ui'

type JoinState =
  | { status: 'working' }
  | { status: 'joined'; group: Group }
  | { status: 'already-member' }
  | { status: 'error'; message: string }

export function JoinPage() {
  const { token: legacyToken } = useParams<{ token: string }>()
  const location = useLocation()
  // The fragment is never sent to Hosting, Cloud Run or proxy logs. Keep the
  // legacy path parameter readable for invitations shared before this change.
  const invitationToken = location.hash.slice(1) || legacyToken
  const { token } = useAuth()
  const { t } = useI18n()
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
        setState({ status: 'error', message: errorMessage(joinError, t) })
      },
    )
  }, [token, invitationToken, t])

  return (
    <div className="flex justify-center py-8">
      <Card className="w-full max-w-md space-y-4 p-6 text-center">
        {state.status === 'working' ? (
          <>
            <div className="flex justify-center text-mint-300">
              <Spinner className="size-6" />
            </div>
            <h1 className="text-lg font-semibold text-white">
              {t('join.workingTitle')}
            </h1>
            <p className="text-sm text-slate-400">{t('join.workingBody')}</p>
          </>
        ) : null}

        {state.status === 'joined' ? (
          <>
            <h1 className="text-lg font-semibold text-white">
              {t('join.joinedTitle', { group: state.group.name })}
            </h1>
            <p className="text-sm text-slate-400">{t('join.joinedBody')}</p>
            <Link to={`/groups/${state.group.id}`}>
              <Button className="w-full">{t('join.openGroup')}</Button>
            </Link>
          </>
        ) : null}

        {state.status === 'already-member' ? (
          <>
            <h1 className="text-lg font-semibold text-white">
              {t('join.alreadyTitle')}
            </h1>
            <p className="text-sm text-slate-400">{t('join.alreadyBody')}</p>
            <Link to="/groups">
              <Button className="w-full" variant="secondary">
                {t('join.goGroups')}
              </Button>
            </Link>
          </>
        ) : null}

        {state.status === 'error' ? (
          <>
            <h1 className="text-lg font-semibold text-white">
              {t('join.errorTitle')}
            </h1>
            <Alert>{state.message}</Alert>
            <p className="text-xs text-slate-500">{t('join.errorHint')}</p>
            <Link to="/groups">
              <Button className="w-full" variant="secondary">
                {t('join.backGroups')}
              </Button>
            </Link>
          </>
        ) : null}
      </Card>
    </div>
  )
}
