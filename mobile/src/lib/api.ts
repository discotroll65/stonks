export type Holding = {
  symbol: string;
  sector: string;
  is_etf: boolean;
  quantity: number;
  price: number;
  market_value: number;
  weight_pct: number;
  unrealized_pl: number;
  unrealized_pl_pct: number;
};

export type OptionExposure = {
  symbol: string;
  description: string;
  quantity: number;
  dte: number;
  market_value: number;
  unrealized_pl: number;
  delta_shares: number | null;
  collateral: number;
};

export type Drift = {
  kind: 'sector' | 'symbol';
  name: string;
  target_pct: number;
  actual_pct: number;
  drift_pct: number;
};

export type Portfolio = {
  broker: string;
  total_value: number;
  cash: number;
  buying_power: number;
  holdings: Holding[];
  options: OptionExposure[];
  sector_weights: Record<string, number>;
  effective_positions: number;
  net_delta_by_symbol: Record<string, number>;
  csp_collateral: number;
  drift: Drift[];
  warnings: string[];
};

export type Health = { status: string; broker: string; live_trading: boolean };

export type Connection = { baseUrl: string; token: string };

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    // True when the broker is down and the app should keep working without account data.
    readonly advisoryMode = false,
  ) {
    super(message);
  }
}

async function request<T>(conn: Connection, path: string, init?: RequestInit): Promise<T> {
  if (!conn.baseUrl) throw new ApiError('Set the backend URL in Settings.', 0);
  let res: Response;
  try {
    res = await fetch(`${conn.baseUrl.replace(/\/+$/, '')}${path}`, {
      ...init,
      headers: {
        Authorization: `Bearer ${conn.token}`,
        'Content-Type': 'application/json',
        ...init?.headers,
      },
    });
  } catch {
    throw new ApiError(`Can't reach the backend at ${conn.baseUrl}.`, 0);
  }
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new ApiError(body.detail ?? `Request failed (${res.status})`, res.status, !!body.advisory_mode);
  }
  return body as T;
}

export const api = {
  health: (conn: Connection) => request<Health>(conn, '/health'),
  portfolio: (conn: Connection) => request<Portfolio>(conn, '/portfolio'),
};
