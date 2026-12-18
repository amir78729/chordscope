import type { StemState, StemWaveform, Track } from './types';

let API = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:9477';

export function setApiUrl(url: string): void {
  API = url;
}

export async function getTracks(): Promise<Track[]> {
  const response = await fetch(`${API}/tracks`);
  if (!response.ok) throw new Error('Could not load your music library. Is the local API running?');
  return response.json() as Promise<Track[]>;
}

export async function getTrack(id: string): Promise<Track | null> {
  const response = await fetch(`${API}/tracks/${encodeURIComponent(id)}`);
  if (response.status === 404) return null;
  if (!response.ok) throw new Error('Could not load this track.');
  return response.json() as Promise<Track>;
}

export async function deleteTrack(id: string, signal?: AbortSignal): Promise<void> {
  const response = await fetch(`${API}/tracks/${encodeURIComponent(id)}`, { method: 'DELETE', signal });
  // A song already removed in another window has the same desired outcome.
  if (response.ok || response.status === 404) return;
  const payload = await response.json().catch(() => null) as { detail?: string } | null;
  throw new Error(payload?.detail ?? 'Could not delete this song. Try again.');
}

export async function uploadTrack(file: File): Promise<Track> {
  const body = new FormData();
  body.append('file', file);
  const response = await fetch(`${API}/tracks`, { method: 'POST', body });
  if (!response.ok) {
    const detail = await response.json().catch(() => null) as { detail?: string } | null;
    throw new Error(detail?.detail ?? 'Upload or analysis failed.');
  }
  return response.json() as Promise<Track>;
}

const LOCAL_MODEL_METHOD = 'htdemucs';

export async function getStemState(trackId: string): Promise<StemState> {
  return stemRequest(`/tracks/${encodeURIComponent(trackId)}/stems?method=${LOCAL_MODEL_METHOD}`);
}

export async function startStemSeparation(trackId: string): Promise<StemState> {
  return stemRequest(`/tracks/${encodeURIComponent(trackId)}/stems?method=${LOCAL_MODEL_METHOD}`, { method: 'POST' });
}

async function stemRequest(path: string, init?: RequestInit): Promise<StemState> {
  const response = await fetch(`${API}${path}`, init);
  if (!response.ok) {
    const payload = await response.json().catch(() => null) as { detail?: string | { message?: string } } | null;
    const detail = payload?.detail;
    throw new Error(typeof detail === 'string' ? detail : detail?.message ?? 'Layer separation is unavailable.');
  }
  return response.json() as Promise<StemState>;
}

export async function getStemWaveform(
  stemUrl: string,
  signal?: AbortSignal,
): Promise<StemWaveform> {
  const path = stemUrl.replace(/\.wav$/, '/waveform');
  const response = await fetch(`${API}${path}`, { signal });
  if (!response.ok) throw new Error('Could not load layer waveform.');
  return response.json() as Promise<StemWaveform>;
}

export function audioUrl(path?: string): string {
  return path ? `${API}${path}` : '';
}

/**
 * Download URL for a stored layer. The API serves the original lossless WAV
 * with an attachment header, so no client-side transcoding or re-encoding occurs.
 */
export function stemDownloadUrl(path?: string): string {
  if (!path) return '';
  const separator = path.includes('?') ? '&' : '?';
  return `${API}${path}${separator}download=1`;
}
