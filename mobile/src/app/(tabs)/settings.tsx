import { useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput } from 'react-native';

import { Banner, Card } from '@/components/ui';
import { api, ApiError, type Connection } from '@/lib/api';
import { useConnection } from '@/lib/connection';
import { useTheme } from '@/lib/theme';

export default function SettingsScreen() {
  const { conn, loaded } = useConnection();
  // Mount the form only once stored settings are loaded, so its initial state is correct.
  return loaded ? <SettingsForm initial={conn} /> : <ActivityIndicator style={{ marginTop: 40 }} />;
}

function SettingsForm({ initial }: { initial: Connection }) {
  const t = useTheme();
  const { save } = useConnection();
  const [baseUrl, setBaseUrl] = useState(initial.baseUrl);
  const [token, setToken] = useState(initial.token);
  const [status, setStatus] = useState<{ ok: boolean; text: string } | null>(null);

  async function onSave() {
    const next = { baseUrl: baseUrl.trim(), token: token.trim() };
    await save(next);
    try {
      const health = await api.health(next);
      await api.portfolio(next); // also proves the token is accepted
      setStatus({
        ok: true,
        text: `Connected. Broker: ${health.broker}. Live trading: ${health.live_trading ? 'ON' : 'off'}.`,
      });
    } catch (e) {
      const err = e instanceof ApiError ? e : new ApiError(String(e), 0);
      // A 503 in advisory mode still means the backend and token are fine.
      setStatus({ ok: err.advisoryMode, text: err.message });
    }
  }

  const input = [styles.input, { color: t.text, borderColor: t.border, backgroundColor: t.bg }];
  return (
    <ScrollView contentContainerStyle={styles.content}>
      <Card title="Backend connection">
        <Text style={{ color: t.muted }}>Backend URL</Text>
        <TextInput
          style={input}
          value={baseUrl}
          onChangeText={setBaseUrl}
          autoCapitalize="none"
          autoCorrect={false}
          keyboardType="url"
          placeholder="http://100.x.y.z:8000"
          placeholderTextColor={t.muted}
        />
        <Text style={{ color: t.muted }}>API token (APP_API_TOKEN on the backend)</Text>
        <TextInput
          style={input}
          value={token}
          onChangeText={setToken}
          autoCapitalize="none"
          autoCorrect={false}
          secureTextEntry
          placeholderTextColor={t.muted}
        />
        <Pressable style={[styles.button, { backgroundColor: t.accent }]} onPress={onSave}>
          <Text style={styles.buttonText}>Save & test</Text>
        </Pressable>
        {status ? <Banner tone={status.ok ? 'warn' : 'error'}>{status.text}</Banner> : null}
      </Card>
      <Text style={{ color: t.muted, fontSize: 12 }}>
        Suggestions only, not financial advice. Every order needs your explicit confirmation.
      </Text>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: { padding: 16, gap: 12, maxWidth: 600, width: '100%', alignSelf: 'center' },
  input: { borderWidth: 1, borderRadius: 8, paddingHorizontal: 12, paddingVertical: 10, fontSize: 16 },
  button: { borderRadius: 8, paddingVertical: 12, alignItems: 'center', marginTop: 4 },
  buttonText: { color: '#fff', fontWeight: '600', fontSize: 16 },
});
