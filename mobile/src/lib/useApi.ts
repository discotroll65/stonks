import { useCallback, useEffect, useState } from 'react';

import { ApiError, type Connection } from './api';
import { useConnection } from './connection';

export type ApiState<T> = {
  data: T | null;
  error: ApiError | null;
  loading: boolean;
  refresh: () => void;
};

/** Fetches once the stored connection is loaded, and again on refresh(). Keeps stale data on error. */
export function useApi<T>(fetcher: (conn: Connection) => Promise<T>): ApiState<T> {
  const { conn, loaded } = useConnection();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    if (!loaded) return;
    let cancelled = false;
    fetcher(conn)
      .then((d) => {
        if (cancelled) return;
        setData(d);
        setError(null);
      })
      .catch((e) => {
        if (!cancelled) setError(e instanceof ApiError ? e : new ApiError(String(e), 0));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [loaded, conn, reloadKey, fetcher]);

  const refresh = useCallback(() => {
    setLoading(true);
    setReloadKey((k) => k + 1);
  }, []);

  return { data, error, loading, refresh };
}
