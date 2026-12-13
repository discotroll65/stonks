import { ScrollView, StyleSheet, Text } from 'react-native';

import { Card } from '@/components/ui';
import { useTheme } from '@/lib/theme';

export default function OverviewScreen() {
  const t = useTheme();
  return (
    <ScrollView contentContainerStyle={styles.content}>
      <Card title="Market overview">
        <Text style={{ color: t.text }}>
          The VIX regime, trend by time horizon and the daily strategy playbook arrive in Phase 2.
        </Text>
        <Text style={{ color: t.muted }}>For now, see the Portfolio tab.</Text>
      </Card>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: { padding: 16, gap: 12, maxWidth: 900, width: '100%', alignSelf: 'center' },
});
