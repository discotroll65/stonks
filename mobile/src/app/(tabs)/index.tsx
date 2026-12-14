import { ActivityIndicator, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';

import { Banner, Card, Pill, Stat, WeightBar } from '@/components/ui';
import {
  api,
  type HorizonKey,
  type IndexRead,
  type Narrative,
  type NarrativeResponse,
  type Overview,
  type VolRank,
} from '@/lib/api';
import { fmt, signalColor, useTheme, vixColor } from '@/lib/theme';
import { useApi, type ApiState } from '@/lib/useApi';

const HORIZONS: { key: HorizonKey; label: string }[] = [
  { key: 'short', label: 'Short · days–weeks' },
  { key: 'intermediate', label: 'Intermediate · weeks–months' },
  { key: 'long', label: 'Long · months–years' },
];

export default function OverviewScreen() {
  const overview = useApi(api.overview);
  const vol = useApi(api.volatility);
  const narrative = useApi(api.narrative);
  const refresh = () => {
    overview.refresh();
    vol.refresh();
    narrative.refresh();
  };

  return (
    <ScrollView
      contentContainerStyle={styles.content}
      refreshControl={<RefreshControl refreshing={overview.loading} onRefresh={refresh} />}
    >
      {overview.error ? <Banner tone="error">{overview.error.message}</Banner> : null}
      {!overview.data && overview.loading ? <ActivityIndicator style={{ marginTop: 40 }} /> : null}

      <NarrativeCard state={narrative} />

      {overview.data ? (
        <>
          <VixCard data={overview.data} />
          {overview.data.indexes.map((idx) => (
            <IndexCard key={idx.symbol} idx={idx} />
          ))}
          <BreadthCard data={overview.data} />
        </>
      ) : null}

      <VolCard state={vol} />
    </ScrollView>
  );
}

function NarrativeCard({ state }: { state: ApiState<NarrativeResponse> }) {
  const t = useTheme();
  if (state.error) return <Banner tone="warn">Today&apos;s brief is unavailable: {state.error.message}</Banner>;
  if (!state.data) {
    return state.loading ? (
      <Card title="Today's brief">
        <Text style={{ color: t.muted }}>Writing today&apos;s brief…</Text>
      </Card>
    ) : null;
  }
  if (!state.data.enabled) {
    return (
      <Card title="Today's brief">
        <Text style={{ color: t.muted }}>
          Set ANTHROPIC_API_KEY on the backend to get a daily AI-written brief of these numbers.
        </Text>
      </Card>
    );
  }
  const n: Narrative = state.data.narrative;
  return (
    <Card title={`Today's brief · ${state.data.day}`}>
      <Text style={[styles.headline, { color: t.text }]}>{n.headline}</Text>
      <Text style={{ color: t.text, lineHeight: 21 }}>{n.summary}</Text>
      {HORIZONS.map((h) => (
        <Text key={h.key} style={{ color: t.text, lineHeight: 20 }}>
          <Text style={{ fontWeight: '600' }}>{h.label.split(' ·')[0]}: </Text>
          {n.by_horizon[h.key]}
        </Text>
      ))}
      <Text style={{ color: t.text, lineHeight: 20 }}>
        <Text style={{ fontWeight: '600' }}>For option sellers: </Text>
        {n.options_takeaway}
      </Text>
      {n.watch_items.map((w) => (
        <Text key={w} style={{ color: t.text }}>
          • {w}
        </Text>
      ))}
      <Text style={[styles.small, { color: t.muted }]}>
        Written by {state.data.model} from the numbers below. Not financial advice.
      </Text>
    </Card>
  );
}

function VixCard({ data }: { data: Overview }) {
  const t = useTheme();
  const v = data.vix;
  return (
    <Card title={`Volatility · as of ${data.as_of}`}>
      <View style={styles.rowCenter}>
        <Text style={[styles.big, { color: t.text }]}>VIX {v.vix.toFixed(1)}</Text>
        <Pill label={v.level} color={vixColor(t, v.level)} />
      </View>
      <View style={styles.stats}>
        <Stat label="5-day change" value={`${v.change_5d >= 0 ? '+' : ''}${v.change_5d.toFixed(1)}`} />
        <Stat label="1-year percentile" value={v.percentile_1y != null ? fmt.pct(v.percentile_1y, 0) : '–'} />
        <Stat
          label="VIX / VIX3M"
          value={v.term_ratio != null ? `${v.term_ratio.toFixed(2)} ${v.term_structure ?? ''}` : '–'}
        />
        <Stat label="VVIX" value={v.vvix != null ? v.vvix.toFixed(0) : '–'} />
      </View>
      {v.notes.map((n) => (
        <Text key={n} style={{ color: t.text, lineHeight: 20 }}>
          • {n}
        </Text>
      ))}
    </Card>
  );
}

function IndexCard({ idx }: { idx: IndexRead }) {
  const t = useTheme();
  return (
    <Card>
      <View style={styles.rowCenter}>
        <Text style={[styles.symbol, { color: t.text }]}>{idx.symbol}</Text>
        <Text style={[styles.num, { color: t.text }]}>{idx.price.toFixed(2)}</Text>
        <Text style={[styles.num, { color: idx.change_1d_pct >= 0 ? t.gain : t.loss }]}>
          {idx.change_1d_pct >= 0 ? '+' : ''}
          {idx.change_1d_pct.toFixed(2)}%
        </Text>
        <Text style={[styles.small, { color: t.muted, marginLeft: 'auto' }]}>
          {fmt.pct(idx.drawdown_pct)} from high
        </Text>
      </View>
      {HORIZONS.map((h) => {
        const read = idx.horizons[h.key];
        return (
          <View key={h.key} style={[styles.horizon, { borderTopColor: t.border }]}>
            <View style={styles.rowCenter}>
              <Text style={{ color: t.muted, fontSize: 13, flex: 1 }}>{h.label}</Text>
              <Pill label={read.signal} color={signalColor(t, read.signal)} />
            </View>
            <Text style={[styles.small, { color: t.muted }]}>{read.reasons.join(' · ')}</Text>
          </View>
        );
      })}
    </Card>
  );
}

function BreadthCard({ data }: { data: Overview }) {
  const t = useTheme();
  const b = data.breadth;
  if (!b) return null;
  const names = (syms: string[]) => syms.map((s) => `${data.sector_names[s] ?? s} (${s})`).join(', ');
  return (
    <Card title="Sector breadth · 11 SPDR sectors">
      {b.pct_above_50d != null ? <WeightBar label="Above 50-day SMA" pct={b.pct_above_50d} /> : null}
      {b.pct_above_200d != null ? <WeightBar label="Above 200-day SMA" pct={b.pct_above_200d} /> : null}
      <Text style={{ color: t.text }}>
        <Text style={{ fontWeight: '600' }}>1-month leaders: </Text>
        {names(b.leaders)}
      </Text>
      <Text style={{ color: t.text }}>
        <Text style={{ fontWeight: '600' }}>Laggards: </Text>
        {names(b.laggards)}
      </Text>
    </Card>
  );
}

function VolCard({ state }: { state: ApiState<VolRank[]> }) {
  const t = useTheme();
  if (state.error) return <Banner tone="warn">Volatility ranks unavailable: {state.error.message}</Banner>;
  if (!state.data?.length) return null;
  const proxy = state.data.some((v) => v.source === 'hv_proxy');
  return (
    <Card title="Volatility rank · your symbols">
      <View style={[styles.tableRow, { borderBottomColor: t.border }]}>
        {['Symbol', 'IV', 'HV20', 'Rank'].map((h) => (
          <Text key={h} style={[styles.cell, styles.small, { color: t.muted }]}>
            {h}
          </Text>
        ))}
      </View>
      {state.data.map((v) => (
        <View key={v.symbol} style={[styles.tableRow, { borderBottomColor: t.border }]}>
          <Text style={[styles.cell, { color: t.text, fontWeight: '600' }]}>{v.symbol}</Text>
          <Text style={[styles.cell, styles.num, { color: t.text }]}>
            {v.current_iv != null ? fmt.pct(v.current_iv * 100) : '–'}
          </Text>
          <Text style={[styles.cell, styles.num, { color: t.text }]}>
            {v.hv20 != null ? fmt.pct(v.hv20 * 100) : '–'}
          </Text>
          <Text style={[styles.cell, styles.num, { color: t.text }]}>
            {v.rank != null ? `${v.rank.toFixed(0)}${v.source === 'hv_proxy' ? '*' : ''}` : '–'}
          </Text>
        </View>
      ))}
      {proxy ? (
        <Text style={[styles.small, { color: t.muted }]}>
          * Based on 20-day historical volatility until about 3 months of daily IV snapshots have built up.
        </Text>
      ) : null}
    </Card>
  );
}

const styles = StyleSheet.create({
  content: { padding: 16, gap: 12, maxWidth: 900, width: '100%', alignSelf: 'center' },
  stats: { flexDirection: 'row', flexWrap: 'wrap', gap: 16 },
  rowCenter: { flexDirection: 'row', alignItems: 'center', gap: 10, flexWrap: 'wrap' },
  headline: { fontSize: 18, fontWeight: '700' },
  big: { fontSize: 28, fontWeight: '700', fontVariant: ['tabular-nums'] },
  symbol: { fontSize: 18, fontWeight: '700' },
  num: { fontVariant: ['tabular-nums'] },
  small: { fontSize: 12, lineHeight: 17 },
  horizon: { borderTopWidth: StyleSheet.hairlineWidth, paddingTop: 8, gap: 4 },
  tableRow: { flexDirection: 'row', paddingVertical: 6, borderBottomWidth: StyleSheet.hairlineWidth },
  cell: { flex: 1 },
});
