import type { StemState, Track } from './types';

const API = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8765';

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

export async function getStemState(trackId: string): Promise<StemState> {
  return stemRequest(`/tracks/${encodeURIComponent(trackId)}/stems`);
}

export async function startStemSeparation(trackId: string): Promise<StemState> {
  return stemRequest(`/tracks/${encodeURIComponent(trackId)}/stems`, { method: 'POST' });
}

async function stemRequest(path: string, init?: RequestInit): Promise<StemState> {
  const response = await fetch(`${API}${path}`, init);
  if (!response.ok) {
    const detail = await response.json().catch(() => null) as { detail?: string } | null;
    throw new Error(detail?.detail ?? 'Layer separation is unavailable.');
  }
  return response.json() as Promise<StemState>;
}

export function audioUrl(path?: string): string {
  return path ? `${API}${path}` : '';
}
