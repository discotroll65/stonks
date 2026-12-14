import type { ReactNode } from 'react';
import { StyleSheet, Text, View, type ViewStyle } from 'react-native';

import { useTheme } from '@/lib/theme';

export function Card({ title, children, style }: { title?: string; children: ReactNode; style?: ViewStyle }) {
  const t = useTheme();
  return (
    <View style={[styles.card, { backgroundColor: t.card, borderColor: t.border }, style]}>
      {title ? <Text style={[styles.cardTitle, { color: t.muted }]}>{title}</Text> : null}
      {children}
    </View>
  );
}

export function Stat({ label, value, tone }: { label: string; value: string; tone?: 'gain' | 'loss' }) {
  const t = useTheme();
  return (
    <View style={styles.stat}>
      <Text style={[styles.statLabel, { color: t.muted }]}>{label}</Text>
      <Text style={[styles.statValue, { color: tone ? t[tone] : t.text }]}>{value}</Text>
    </View>
  );
}

export function Banner({ children, tone = 'warn' }: { children: ReactNode; tone?: 'warn' | 'error' }) {
  const t = useTheme();
  const color = tone === 'warn' ? t.warnText : t.loss;
  return (
    <View style={[styles.banner, { backgroundColor: t.warnBg, borderColor: color }]}>
      <Text style={{ color }}>{children}</Text>
    </View>
  );
}

/** Small rounded label, e.g. a signal or regime badge. */
export function Pill({ label, color }: { label: string; color: string }) {
  return (
    <View style={[styles.pill, { borderColor: color }]}>
      <Text style={[styles.pillText, { color }]}>{label}</Text>
    </View>
  );
}

/** Horizontal bar with an optional target marker, for weights out of 100%. */
export function WeightBar({ label, pct, targetPct }: { label: string; pct: number; targetPct?: number }) {
  const t = useTheme();
  return (
    <View style={styles.barRow}>
      <View style={styles.barLabels}>
        <Text style={{ color: t.text, flexShrink: 1 }} numberOfLines={1}>
          {label}
        </Text>
        <Text style={{ color: t.muted, fontVariant: ['tabular-nums'] }}>
          {pct.toFixed(1)}%{targetPct != null ? ` / ${targetPct.toFixed(0)}%` : ''}
        </Text>
      </View>
      <View style={[styles.barTrack, { backgroundColor: t.border }]}>
        <View style={[styles.barFill, { backgroundColor: t.accent, width: `${Math.min(pct, 100)}%` }]} />
        {targetPct != null ? (
          <View style={[styles.barTarget, { backgroundColor: t.text, left: `${Math.min(targetPct, 100)}%` }]} />
        ) : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  card: { borderWidth: StyleSheet.hairlineWidth, borderRadius: 12, padding: 16, gap: 10 },
  cardTitle: { fontSize: 12, fontWeight: '600', textTransform: 'uppercase', letterSpacing: 0.6 },
  stat: { minWidth: 130, flexGrow: 1, gap: 2 },
  statLabel: { fontSize: 12 },
  statValue: { fontSize: 20, fontWeight: '600', fontVariant: ['tabular-nums'] },
  banner: { borderLeftWidth: 3, borderRadius: 8, padding: 12 },
  pill: { borderWidth: 1, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2, alignSelf: 'flex-start' },
  pillText: { fontSize: 12, fontWeight: '600', textTransform: 'capitalize' },
  barRow: { gap: 4 },
  barLabels: { flexDirection: 'row', justifyContent: 'space-between', gap: 8 },
  barTrack: { height: 6, borderRadius: 3, overflow: 'visible' },
  barFill: { height: 6, borderRadius: 3 },
  barTarget: { position: 'absolute', top: -3, width: 2, height: 12 },
});
