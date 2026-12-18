import { useEffect, useState, type ReactNode } from 'react';
import { invoke, isTauri } from '@tauri-apps/api/core';
import { setApiUrl } from '../api';

export default function DesktopStartup({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(!isTauri());
  const [error, setError] = useState<string>();

  useEffect(() => {
    if (!isTauri()) return;
    let disposed = false;
    let timer: ReturnType<typeof setTimeout>;
    async function check() {
      try {
        const url = await invoke<string | null>('backend_url');
        if (disposed) return;
        if (url) {
          setApiUrl(url);
          setReady(true);
        } else {
          timer = setTimeout(check, 250);
        }
      } catch (reason) {
        if (!disposed) setError(String(reason));
      }
    }
    void check();
    return () => { disposed = true; clearTimeout(timer); };
  }, []);

  if (ready) return children;
  return (
    <main className="flex min-h-screen items-center justify-center p-8">
      <div className="max-w-lg space-y-3" role={error ? 'alert' : 'status'}>
        <h1 className="text-xl font-semibold">{error ? 'Could not start ChordScope' : 'Starting ChordScope…'}</h1>
        <p className="text-muted-foreground">{error ?? 'Starting your local music library.'}</p>
        {error && <p className="text-sm text-muted-foreground">Close this window and reopen ChordScope to try again.</p>}
      </div>
    </main>
  );
}
