import { useEffect, useState } from 'react'

import { useAuth } from '../auth/context'
import { useI18n } from '../i18n'
import type { TranslationKey } from '../i18n/translations'
import { api, errorMessage } from '../lib/api'
import type { Group, SplitMethod, SplitPreset } from '../lib/types'
import { Alert, Button, Card, Spinner } from './ui'

const METHOD_KEYS: Record<SplitMethod, TranslationKey> = {
  equal: 'expenses.split.equal',
  exact: 'expenses.split.exact',
  percentage: 'expenses.split.percentage',
  weighted: 'expenses.split.weighted',
  itemized: 'expenses.split.itemized',
}

export function SplitPresetsCard({ group }: { group: Group }) {
  const { token, me } = useAuth()
  const { t } = useI18n()
  const [presets, setPresets] = useState<SplitPreset[] | null>(null)
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    if (!token) {
      setLoading(false)
      return () => {
        active = false
      }
    }
    setLoading(true)
    setError(null)
    api.listPresets(token, group.id).then(
      (result) => {
        if (active) {
          setPresets(result)
          setLoading(false)
        }
      },
      (loadError: unknown) => {
        if (active) {
          setError(errorMessage(loadError, t))
          setLoading(false)
        }
      },
    )
    return () => {
      active = false
    }
  }, [token, group.id, t])

  async function deletePreset(preset: SplitPreset) {
    if (!token) {
      return
    }
    const confirmed = window.confirm(t('presets.deleteConfirm', { name: preset.name }))
    if (!confirmed) {
      return
    }
    setBusyId(preset.id)
    setError(null)
    try {
      await api.deletePreset(token, group.id, preset.id)
      setPresets((previous) =>
        previous ? previous.filter((item) => item.id !== preset.id) : previous,
      )
    } catch (deleteError) {
      setError(errorMessage(deleteError, t))
    } finally {
      setBusyId(null)
    }
  }

  if (loading && presets === null) {
    return (
      <Card className="flex items-center justify-center py-8 text-mint-400">
        <Spinner className="size-5" />
      </Card>
    )
  }

  return (
    <Card className="space-y-3">
      <div>
        <h2 className="text-lg font-semibold text-white">{t('presets.title')}</h2>
        <p className="mt-1 text-xs text-slate-500">{t('presets.hint')}</p>
      </div>

      {error ? <Alert>{error}</Alert> : null}

      {presets && presets.length > 0 ? (
        <ul className="space-y-2">
          {presets.map((preset) => {
            const canDelete = preset.created_by === me?.id || group.my_role === 'admin'
            return (
              <li
                key={preset.id}
                className="flex items-center justify-between gap-3 rounded-xl border border-white/10 bg-white/5 p-3"
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-white">{preset.name}</p>
                  <p className="text-xs text-slate-500">
                    {t(METHOD_KEYS[preset.split.method])}
                  </p>
                </div>
                {canDelete ? (
                  <Button
                    variant="ghost"
                    className="shrink-0 px-2 text-xs"
                    aria-label={t('presets.deleteAria', { name: preset.name })}
                    onClick={() => {
                      void deletePreset(preset)
                    }}
                    disabled={busyId === preset.id}
                  >
                    {busyId === preset.id ? <Spinner /> : t('presets.delete')}
                  </Button>
                ) : null}
              </li>
            )
          })}
        </ul>
      ) : (
        <p className="text-sm text-slate-400">{t('presets.empty')}</p>
      )}
    </Card>
  )
}
