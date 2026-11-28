import { useCallback, useEffect, useState } from 'react'

export interface AsyncResult<T> {
  data: T | null
  error: unknown
  loading: boolean
  reload: () => void
}

export function useAsync<T>(
  loader: () => Promise<T>,
  deps: readonly unknown[],
): AsyncResult<T> {
  const [reloadKey, setReloadKey] = useState(0)
  const [state, setState] = useState<{
    data: T | null
    error: unknown
    loading: boolean
  }>({ data: null, error: null, loading: true })

  const reload = useCallback(() => {
    setReloadKey((key) => key + 1)
  }, [])

  useEffect(() => {
    let active = true
    setState((previous) => ({ data: previous.data, error: null, loading: true }))
    loader().then(
      (data) => {
        if (active) {
          setState({ data, error: null, loading: false })
        }
      },
      (error: unknown) => {
        if (active) {
          setState((previous) => ({
            data: previous.data,
            error,
            loading: false,
          }))
        }
      },
    )
    return () => {
      active = false
    }
    // The loader is intentionally read from the render that matches `deps`.
  }, [...deps, reloadKey])

  return { ...state, reload }
}
