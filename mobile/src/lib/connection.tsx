import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';

import type { Connection } from './api';
import { getItem, setItem } from './storage';

const URL_KEY = 'stonks.baseUrl';
const TOKEN_KEY = 'stonks.token';
const DEFAULT_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000';

type ConnectionState = {
  conn: Connection;
  loaded: boolean;
  save: (conn: Connection) => Promise<void>;
};

const ConnectionContext = createContext<ConnectionState | null>(null);

export function ConnectionProvider({ children }: { children: ReactNode }) {
  const [conn, setConn] = useState<Connection>({ baseUrl: DEFAULT_URL, token: '' });
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    Promise.all([getItem(URL_KEY), getItem(TOKEN_KEY)])
      .then(([baseUrl, token]) => setConn({ baseUrl: baseUrl || DEFAULT_URL, token: token ?? '' }))
      .finally(() => setLoaded(true));
  }, []);

  const save = useCallback(async (next: Connection) => {
    await Promise.all([setItem(URL_KEY, next.baseUrl), setItem(TOKEN_KEY, next.token)]);
    setConn(next);
  }, []);

  return <ConnectionContext.Provider value={{ conn, loaded, save }}>{children}</ConnectionContext.Provider>;
}

export function useConnection(): ConnectionState {
  const ctx = useContext(ConnectionContext);
  if (!ctx) throw new Error('useConnection must be used inside ConnectionProvider');
  return ctx;
}
