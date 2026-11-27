import type { Track } from './types';

const API = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8765';

export async function getTracks(): Promise<Track[]> {
  const response = await fetch(`${API}/tracks`);
  if (!response.ok) throw new Error('Could not load your music library. Is the local API running?');
  return response.json() as Promise<Track[]>;
}

export async function getTrack(id: string): Promise<Track> {
  const response = await fetch(`${API}/tracks/${id}`);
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

export function audioUrl(path?: string): string {
  return path ? `${API}${path}` : '';
}
