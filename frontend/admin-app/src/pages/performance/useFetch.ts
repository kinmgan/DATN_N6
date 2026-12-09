import { useCallback, useEffect, useRef, useState } from 'react'
import { getErrorMessage } from '@/lib/api-client'

interface FetchResult<T> {
  key: string
  data: T | null
  error: string | null
}

/**
 * Tải dữ liệu khi `key` đổi; giữ dữ liệu cũ trong lúc tải lại (không nháy trắng) và bỏ kết quả của lần gọi cũ.
 * `reload()` ép tải lại cùng `key`. `fetcher` luôn là bản mới nhất (không cần đưa vào deps).
 */
export function useFetch<T>(fetcher: () => Promise<T>, key: string) {
  const fetcherRef = useRef(fetcher)
  useEffect(() => {
    fetcherRef.current = fetcher
  })

  const [tick, setTick] = useState(0)
  const [result, setResult] = useState<FetchResult<T> | null>(null)
  const requestKey = `${key}#${tick}`

  useEffect(() => {
    let cancelled = false
    fetcherRef
      .current()
      .then((data) => {
        if (!cancelled) setResult({ key: requestKey, data, error: null })
      })
      .catch((e: unknown) => {
        if (!cancelled) setResult({ key: requestKey, data: null, error: getErrorMessage(e) })
      })
    return () => {
      cancelled = true
    }
  }, [requestKey])

  const reload = useCallback(() => setTick((t) => t + 1), [])
  const settled = result?.key === requestKey
  return {
    data: result?.data ?? null,
    error: settled ? result.error : null,
    loading: !settled,
    reload,
  }
}
