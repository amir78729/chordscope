import type { Bookmark, BookmarkInput, SeparationMethodId, StemState, StemWaveform, TimingDetection, Track } from './types';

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

export async function renameTrack(id: string, name: string, signal?: AbortSignal): Promise<Track> {
  const response = await fetch(`${API}/tracks/${encodeURIComponent(id)}/name`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ display_name: name }), signal,
  });
  if (!response.ok) throw new Error('Could not rename this song. Try again.');
  return response.json() as Promise<Track>;
}

export async function saveTiming(id: string, bpm: number | null, offset: number, signal?: AbortSignal): Promise<Track> {
  const response = await fetch(`${API}/tracks/${encodeURIComponent(id)}/timing`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ bpm_override: bpm, offset_ms: offset }), signal,
  });
  if (!response.ok) throw new Error('Could not save timing. Your previous settings are still active.');
  return response.json() as Promise<Track>;
}

export async function detectTiming(id: string, start: boolean, signal?: AbortSignal): Promise<TimingDetection> {
  const response = await fetch(`${API}/tracks/${encodeURIComponent(id)}/timing/detection`, {
    method: start ? 'POST' : 'GET', signal,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: string } | null;
    throw new Error(body?.detail ?? 'Could not detect beat alignment.');
  }
  return response.json() as Promise<TimingDetection>;
}

async function bookmarkRequest(trackId: string, suffix = '', init?: RequestInit): Promise<Response> {
  const response = await fetch(`${API}/tracks/${encodeURIComponent(trackId)}/bookmarks${suffix}`, init);
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: unknown } | null;
    throw new Error(typeof body?.detail === 'string' ? body.detail : 'Could not update bookmarks. Check your connection and try again.');
  }
  return response;
}

export async function getBookmarks(trackId: string, signal?: AbortSignal): Promise<Bookmark[]> {
  return (await bookmarkRequest(trackId, '', { signal })).json() as Promise<Bookmark[]>;
}

export async function saveBookmark(trackId: string, value: BookmarkInput, id?: string, signal?: AbortSignal): Promise<Bookmark> {
  const response = await bookmarkRequest(trackId, id ? `/${encodeURIComponent(id)}` : '', {
    method: id ? 'PUT' : 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(value), signal,
  });
  return response.json() as Promise<Bookmark>;
}

export async function deleteBookmark(trackId: string, id: string, signal?: AbortSignal): Promise<void> {
  await bookmarkRequest(trackId, `/${encodeURIComponent(id)}`, { method: 'DELETE', signal });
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

// DSP is bundled with the desktop release and works on a clean install. AI
// layers need the separately installed local HTDemucs worker and weights.
export async function getStemState(trackId: string, method: SeparationMethodId = 'dsp'): Promise<StemState> {
  return stemRequest(`/tracks/${encodeURIComponent(trackId)}/stems?method=${method}`);
}

export async function startStemSeparation(trackId: string, method: SeparationMethodId = 'dsp'): Promise<StemState> {
  return stemRequest(`/tracks/${encodeURIComponent(trackId)}/stems?method=${method}`, { method: 'POST' });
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
