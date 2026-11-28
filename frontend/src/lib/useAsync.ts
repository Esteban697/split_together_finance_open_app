import { useCallback, useEffect, useRef, useState } from 'react'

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

  const loaderRef = useRef(loader)
  const depsKey = JSON.stringify(deps)

  useEffect(() => {
    loaderRef.current = loader
  })

  const reload = useCallback(() => {
    setReloadKey((key) => key + 1)
  }, [])

  useEffect(() => {
    let active = true
    setState((previous) => ({ data: previous.data, error: null, loading: true }))
    loaderRef.current().then(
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
  }, [depsKey, reloadKey])

  return { ...state, reload }
}
