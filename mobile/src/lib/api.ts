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

export type Signal = 'bullish' | 'neutral' | 'bearish';
export type HorizonKey = 'short' | 'intermediate' | 'long';

export type HorizonRead = { signal: Signal; score: number; reasons: string[] };

export type IndexRead = {
  symbol: string;
  price: number;
  change_1d_pct: number;
  rsi: number | null;
  hv20: number | null;
  drawdown_pct: number;
  horizons: Record<HorizonKey, HorizonRead>;
};

export type VixRead = {
  vix: number;
  level: 'calm' | 'normal' | 'elevated' | 'stressed';
  vix3m: number | null;
  term_ratio: number | null;
  term_structure: 'contango' | 'backwardation' | null;
  vvix: number | null;
  percentile_1y: number | null;
  above_5d_sma: boolean;
  change_5d: number;
  notes: string[];
};

export type Breadth = {
  pct_above_50d: number | null;
  pct_above_200d: number | null;
  leaders: string[];
  laggards: string[];
};

export type Overview = {
  as_of: string;
  vix: VixRead;
  indexes: IndexRead[];
  breadth: Breadth | null;
  sector_names: Record<string, string>;
};

export type VolRank = {
  symbol: string;
  current_iv: number | null;
  hv20: number | null;
  rank: number | null;
  percentile: number | null;
  source: 'iv' | 'hv_proxy' | 'none';
  history_days: number;
};

export type Narrative = {
  headline: string;
  summary: string;
  by_horizon: Record<HorizonKey, string>;
  options_takeaway: string;
  watch_items: string[];
};

export type NarrativeResponse =
  | { enabled: false }
  | { enabled: true; day: string; model: string; narrative: Narrative };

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
  overview: (conn: Connection) => request<Overview>(conn, '/market/overview'),
  volatility: (conn: Connection) => request<VolRank[]>(conn, '/market/volatility'),
  narrative: (conn: Connection) => request<NarrativeResponse>(conn, '/market/narrative'),
};
