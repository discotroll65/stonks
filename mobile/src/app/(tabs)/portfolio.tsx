import { ActivityIndicator, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';

import { Banner, Card, Stat, WeightBar } from '@/components/ui';
import { api } from '@/lib/api';
import { fmt, useTheme } from '@/lib/theme';
import { useApi } from '@/lib/useApi';

export default function PortfolioScreen() {
  const t = useTheme();
  const { data, error, loading, refresh } = useApi(api.portfolio);

  const targetsBySector = Object.fromEntries(
    (data?.drift ?? []).filter((d) => d.kind === 'sector').map((d) => [d.name, d.target_pct]),
  );

  return (
    <ScrollView
      contentContainerStyle={styles.content}
      refreshControl={<RefreshControl refreshing={loading} onRefresh={refresh} />}
    >
      {error ? (
        <Banner tone={error.advisoryMode ? 'warn' : 'error'}>
          {error.advisoryMode ? `Broker unavailable, advisory mode only. ${error.message}` : error.message}
        </Banner>
      ) : null}
      {!data && loading ? <ActivityIndicator style={{ marginTop: 40 }} /> : null}

      {data ? (
        <>
          <Card title={`Account · ${data.broker}`}>
            <View style={styles.stats}>
              <Stat label="Total value" value={fmt.usd(data.total_value)} />
              <Stat label="Cash" value={fmt.usd(data.cash)} />
              <Stat label="Buying power" value={fmt.usd(data.buying_power)} />
              <Stat label="Short-put collateral" value={fmt.usd(data.csp_collateral)} />
              <Stat label="Effective # of positions" value={data.effective_positions.toFixed(1)} />
            </View>
          </Card>

          {data.warnings.length ? (
            <Card title="Needs attention">
              {data.warnings.map((w) => (
                <Banner key={w}>{w}</Banner>
              ))}
            </Card>
          ) : null}

          <Card title="Sectors (% of account) · target">
            {Object.entries(data.sector_weights).map(([sector, pct]) => (
              <WeightBar key={sector} label={sector} pct={pct} targetPct={targetsBySector[sector]} />
            ))}
          </Card>

          <Card title="Holdings">
            {data.holdings.map((h) => (
              <View key={h.symbol} style={[styles.row, { borderBottomColor: t.border }]}>
                <View style={{ flex: 1 }}>
                  <Text style={[styles.symbol, { color: t.text }]}>{h.symbol}</Text>
                  <Text style={{ color: t.muted, fontSize: 12 }}>
                    {h.quantity} sh · {h.sector}
                  </Text>
                </View>
                <View style={styles.right}>
                  <Text style={[styles.num, { color: t.text }]}>
                    {fmt.usd(h.market_value)} · {fmt.pct(h.weight_pct)}
                  </Text>
                  <Text style={[styles.num, { color: h.unrealized_pl >= 0 ? t.gain : t.loss, fontSize: 12 }]}>
                    {fmt.signedUsd(h.unrealized_pl)} ({fmt.pct(h.unrealized_pl_pct)})
                  </Text>
                </View>
              </View>
            ))}
          </Card>

          {data.options.length ? (
            <Card title="Options">
              {data.options.map((o) => (
                <View key={o.description} style={[styles.row, { borderBottomColor: t.border }]}>
                  <View style={{ flex: 1 }}>
                    <Text style={{ color: t.text }}>{o.description}</Text>
                    <Text style={{ color: t.muted, fontSize: 12 }}>
                      {o.dte} DTE
                      {o.delta_shares != null ? ` · Δ ${o.delta_shares.toFixed(0)} sh` : ''}
                      {o.collateral ? ` · collateral ${fmt.usd(o.collateral)}` : ''}
                    </Text>
                  </View>
                  <Text style={[styles.num, { color: o.unrealized_pl >= 0 ? t.gain : t.loss }]}>
                    {fmt.signedUsd(o.unrealized_pl)}
                  </Text>
                </View>
              ))}
            </Card>
          ) : null}
        </>
      ) : null}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: { padding: 16, gap: 12, maxWidth: 900, width: '100%', alignSelf: 'center' },
  stats: { flexDirection: 'row', flexWrap: 'wrap', gap: 16 },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    paddingVertical: 8,
    borderBottomWidth: StyleSheet.hairlineWidth,
  },
  symbol: { fontSize: 16, fontWeight: '600' },
  right: { alignItems: 'flex-end' },
  num: { fontVariant: ['tabular-nums'] },
});
