import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';

import { ConnectionProvider } from '@/lib/connection';

export default function RootLayout() {
  return (
    <ConnectionProvider>
      <StatusBar style="auto" />
      <Stack screenOptions={{ headerShown: false }} />
    </ConnectionProvider>
  );
}
