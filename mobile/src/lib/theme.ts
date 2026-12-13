import { useColorScheme } from 'react-native';

const light = {
  bg: '#f6f7f9',
  card: '#ffffff',
  text: '#111418',
  muted: '#5f6b7a',
  border: '#e3e6ea',
  accent: '#0a7d4f',
  gain: '#0a7d4f',
  loss: '#c0392b',
  warnBg: '#fff6e0',
  warnText: '#7a5200',
};

const dark: typeof light = {
  bg: '#0d0f12',
  card: '#171a1f',
  text: '#eef1f4',
  muted: '#98a2ae',
  border: '#272c33',
  accent: '#3ecf8e',
  gain: '#3ecf8e',
  loss: '#ff6b5b',
  warnBg: '#3a2c0c',
  warnText: '#ffd479',
};

export type Theme = typeof light;

export function useTheme(): Theme {
  return useColorScheme() === 'dark' ? dark : light;
}

const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 });

export const fmt = {
  usd: (n: number) => usd.format(n),
  pct: (n: number, digits = 1) => `${n.toFixed(digits)}%`,
  signedUsd: (n: number) => `${n >= 0 ? '+' : '−'}${usd.format(Math.abs(n))}`,
};
