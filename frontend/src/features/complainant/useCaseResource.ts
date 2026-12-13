import { useEffect, useRef, useState } from 'react'
import { AuthApiError } from '../auth/auth-api'
import { useSession } from '../auth/session-context'
import { caseError } from './cases-api'

type Result<T> = { data: T } | { error: string; unauthorized: boolean }

export function useCaseResource<T>(load: (token: string, signal: AbortSignal) => Promise<T>, revision = 0) {
  const { state, retry } = useSession()
  const token = state.status === 'authenticated' ? state.session.accessToken : ''
  const [run, setRun] = useState(0)
  const [saved, setSaved] = useState<{ load: typeof load; result: Result<T> }>()

  useEffect(() => {
    const controller = new AbortController()
    if (!token) return
    void load(token, controller.signal).then(
      data => {
        if (!controller.signal.aborted) setSaved({ load, result: { data } })
      },
      (error: unknown) => {
        if (controller.signal.aborted) return
        setSaved({ load, result: {
          error: caseError(error, 'The request could not be completed. Try again.'),
          unauthorized: error instanceof AuthApiError && error.status === 401,
        } })
      },
    )
    return () => controller.abort()
  }, [load, revision, run, token])

  return {
    result: saved?.load === load ? saved.result : undefined,
    reload: () => setRun(value => value + 1),
    retrySession: retry,
  }
}

export function useCaseMutation() {
  const { state, retry } = useSession()
  const token = state.status === 'authenticated' ? state.session.accessToken : ''
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const active = useRef<AbortController | null>(null)

  useEffect(() => () => active.current?.abort(), [])

  async function submit<T>(action: (token: string, signal: AbortSignal) => Promise<T>, fallback: string,
    errorMessage?: (error: unknown) => string | undefined) {
    if (!token || active.current) return
    const controller = new AbortController()
    active.current = controller
    setBusy(true)
    setError('')
    try {
      const result = await action(token, controller.signal)
      if (!controller.signal.aborted) return result
    } catch (failure) {
      if (controller.signal.aborted) return
      if (failure instanceof AuthApiError && failure.status === 401) retry()
      setError(errorMessage?.(failure) ?? caseError(failure, fallback))
    } finally {
      active.current = null
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  return { busy, error, setError, submit }
}
