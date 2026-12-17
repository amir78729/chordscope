import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import WaveSurfer from 'wavesurfer.js';
import { AlertCircle, AudioLines, Disc3, Pause, Play, RefreshCw, Trash2, Upload } from 'lucide-react';
import { deleteTrack, getStemState, getTrack, getTracks, startStemSeparation, uploadTrack, audioUrl } from './api';
import { formatTime } from './lib/formatTime';
import AppSidebar from './components/AppSidebar';
import StemMixer from './components/StemMixer';
import NotFound from './components/NotFound';
import TrackArtwork from './components/TrackArtwork';
import { useStemPlayback } from './hooks/useStemPlayback';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';
import { Separator } from '@/components/ui/separator';
import { SidebarInset, SidebarProvider, SidebarTrigger } from '@/components/ui/sidebar';
import { Slider } from '@/components/ui/slider';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import type { StemState, Track } from './types';

const eyebrow = 'font-mono text-[10px] uppercase tracking-[0.15em] text-muted-foreground';

export default function App({ trackId }: { trackId?: string }) {
  const navigate = useNavigate();
  const [tracks, setTracks] = useState<Track[]>([]);
  const [selected, setSelected] = useState<Track | null>(null);
  const [trackLoading, setTrackLoading] = useState(Boolean(trackId));
  const [trackError, setTrackError] = useState('');
  const [trackMissing, setTrackMissing] = useState(false);
  const [trackRetry, setTrackRetry] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [currentTime, setCurrentTime] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [waveReady, setWaveReady] = useState(false);
  const [stemState, setStemState] = useState<StemState | null>(null);
  const [stemStarting, setStemStarting] = useState(false);
  const [stemRefresh, setStemRefresh] = useState(0);
  const [deleting, setDeleting] = useState(false);
  const deletion = useRef<AbortController | null>(null);
  const waveContainer = useRef<HTMLDivElement>(null);
  const wave = useRef<WaveSurfer | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  const stems = useMemo(() => stemState?.stems ?? [], [stemState]);
  const stemPlayback = useStemPlayback(wave, stems);
  const syncStemsRef = useRef(stemPlayback.syncStems);
  const pauseStemsRef = useRef(stemPlayback.pauseStems);

  useEffect(() => {
    syncStemsRef.current = stemPlayback.syncStems;
    pauseStemsRef.current = stemPlayback.pauseStems;
  }, [stemPlayback.syncStems, stemPlayback.pauseStems]);

  async function refreshLibrary() {
    try { setTracks(await getTracks()); } catch (err) { setError(err instanceof Error ? err.message : 'API unavailable'); }
  }

  useEffect(() => { void refreshLibrary(); }, []);
  useEffect(() => () => deletion.current?.abort(), []);

  useEffect(() => {
    if (!trackId) return;
    let cancelled = false;
    setTrackLoading(true);
    setTrackError('');
    setTrackMissing(false);
    void getTrack(trackId).then((track) => {
      if (cancelled) return;
      setSelected(track);
      setTrackMissing(track === null);
    }).catch((err: unknown) => {
      if (!cancelled) setTrackError(err instanceof Error ? err.message : 'Could not open song.');
    }).finally(() => {
      if (!cancelled) setTrackLoading(false);
    });
    return () => { cancelled = true; };
  }, [trackId, trackRetry]);

  useEffect(() => {
    if (!selected?.audio_url || !waveContainer.current) return;
    setWaveReady(false);
    wave.current?.destroy();
    const instance = WaveSurfer.create({
      container: waveContainer.current,
      height: 92,
      waveColor: '#444957',
      progressColor: '#b6a0ff',
      cursorColor: '#f4f1ff',
      barWidth: 2,
      barGap: 2,
      barRadius: 3,
      normalize: true,
      url: audioUrl(selected.audio_url),
    });
    wave.current = instance;
    instance.on('ready', () => setWaveReady(true));
    instance.on('timeupdate', (time) => {
      setCurrentTime(time);
      syncStemsRef.current(time);
    });
    instance.on('play', () => setPlaying(true));
    instance.on('pause', () => setPlaying(false));
    instance.on('finish', () => {
      setPlaying(false);
      pauseStemsRef.current();
    });
    return () => { instance.destroy(); wave.current = null; };
  }, [selected?.id, selected?.audio_url]);

  useEffect(() => {
    setStemState(null);
  }, [selected?.id]);

  useEffect(() => {
    const trackId = selected?.id;
    if (!trackId) return;
    let cancelled = false;
    let timer: number | undefined;

    async function check() {
      try {
        const next = await getStemState(trackId!);
        if (cancelled) return;
        setStemState(next);
        if (next.status === 'processing') {
          timer = window.setTimeout(() => void check(), 900);
        }
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Could not check layer separation.');
      }
    }

    void check();
    return () => {
      cancelled = true;
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [selected?.id, stemRefresh]);

  async function handleUpload(file?: File) {
    if (!file) return;
    setLoading(true); setError('');
    try {
      const track = await uploadTrack(file);
      setTracks((items) => [track, ...items]);
      navigate(`/tracks/${encodeURIComponent(track.id)}`);
    } catch (err) { setError(err instanceof Error ? err.message : 'Upload failed'); }
    finally { setLoading(false); if (fileInput.current) fileInput.current.value = ''; }
  }

  async function separateLayers() {
    if (!selected || deletion.current) return;
    setStemStarting(true); setError('');
    try {
      const next = await startStemSeparation(selected.id);
      setStemState(next);
      if (next.status === 'processing') setStemRefresh((value) => value + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not start layer separation.');
    } finally {
      setStemStarting(false);
    }
  }

  async function removeSong() {
    if (!selected || deletion.current) return;
    if (!window.confirm(
      `Delete “${selected.original_name}”?\n\nThis permanently removes its imported audio, analysis, and saved instrument layers from ChordScope. Your original source file and downloaded files are kept.`,
    )) return;
    const controller = new AbortController();
    deletion.current = controller;
    setDeleting(true);
    setError('');
    wave.current?.pause();
    stemPlayback.pauseStems();
    try {
      await deleteTrack(selected.id, controller.signal);
      if (controller.signal.aborted) return;
      setTracks((items) => items.filter((item) => item.id !== selected.id));
      setSelected(null);
      setStemState(null);
      navigate('/', { replace: true });
    } catch (err) {
      if (!controller.signal.aborted) {
        setError(err instanceof Error ? err.message : 'Could not delete this song.');
      }
    } finally {
      if (!controller.signal.aborted) {
        deletion.current = null;
        setDeleting(false);
      }
    }
  }

  function togglePlayback() {
    if (!wave.current || !waveReady || deletion.current) return;
    if (wave.current.isPlaying()) {
      wave.current.pause();
      stemPlayback.pauseStems();
      return;
    }
    if (selected && currentTime >= selected.duration - 0.25) {
      wave.current.setTime(0);
      stemPlayback.seekStems(0);
      setCurrentTime(0);
    }
    stemPlayback.playStems();
    void wave.current.play();
  }

  function seek(time: number) {
    wave.current?.setTime(time);
    stemPlayback.seekStems(time);
    setCurrentTime(time);
  }

  return (
    <SidebarProvider>
      <AppSidebar
        tracks={tracks}
        selectedId={selected?.id}
        loading={loading}
        onImport={() => fileInput.current?.click()}
      />
      <SidebarInset>
        <header className="flex h-16 shrink-0 items-center gap-2 border-b px-4 md:px-6">
          <SidebarTrigger className="-ml-1" />
          <Separator orientation="vertical" className="mr-2 h-4" />
          <div className="min-w-0 flex-1">
            <p className={eyebrow}>Audio workspace</p>
            <h1 className="truncate text-lg font-semibold tracking-tight">Music analysis</h1>
          </div>
          <Badge variant="outline" className="gap-1.5 font-normal">
            <span className="size-1.5 rounded-full bg-emerald-500" />
            Local library
          </Badge>
          <Tooltip>
            <TooltipTrigger asChild>
              <Button variant="outline" size="icon" aria-label="Refresh library" onClick={() => void refreshLibrary()}>
                <RefreshCw />
              </Button>
            </TooltipTrigger>
            <TooltipContent>Refresh library</TooltipContent>
          </Tooltip>
        </header>

        <div className="mx-auto w-full max-w-[1320px] flex-1 px-4 py-6 md:px-8 md:py-8">
          <input
            ref={fileInput}
            type="file"
            accept=".mp3,.wav,.flac,.m4a,audio/*"
            hidden
            onChange={(event) => void handleUpload(event.target.files?.[0])}
          />

          {error && (
            <Alert variant="destructive" className="mb-4">
              <AlertCircle />
              <AlertTitle>Something went wrong</AlertTitle>
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}

          {trackLoading ? (
            <p role="status" className="py-16 text-center text-sm text-muted-foreground">Loading song…</p>
          ) : trackError ? (
            <div role="alert" className="space-y-4 py-16 text-center">
              <h2 className="text-xl font-semibold">Could not load song</h2>
              <p className="text-sm text-muted-foreground">{trackError} Check that the local API is running.</p>
              <Button variant="outline" onClick={() => setTrackRetry((value) => value + 1)}>Try again</Button>
            </div>
          ) : trackMissing ? <NotFound track /> : !selected ? (
            <div className="flex min-h-[60vh] flex-col items-center justify-center text-center">
              <div className="mb-5 grid size-16 place-items-center rounded-2xl bg-muted text-muted-foreground">
                <Disc3 className="size-8" />
              </div>
              <h2 className="text-2xl font-semibold tracking-tight">See the structure inside your music.</h2>
              <p className="mt-2 mb-6 max-w-md text-sm text-muted-foreground">
                Import a complete song to view its waveform, estimated key, tempo, and instrument layers.
              </p>
              <Button size="lg" onClick={() => fileInput.current?.click()}>
                <Upload /> Import an audio file
              </Button>
              <p className="mt-3 text-xs text-muted-foreground">MP3 · WAV · FLAC · M4A · Up to 500 MB</p>
            </div>
          ) : (
            <div className="space-y-4">
              <section className="flex flex-wrap items-center gap-4">
                <TrackArtwork coverUrl={selected.cover_url} className="size-14 rounded-xl">
                  <AudioLines className="size-7" />
                </TrackArtwork>
                <div className="min-w-0 flex-1">
                  <p className={eyebrow}>Now analyzing</p>
                  <h2 className="truncate text-xl font-semibold tracking-tight">{selected.original_name}</h2>
                  <p className="text-xs text-muted-foreground">DSP analysis · Complete mix</p>
                </div>
                <Button
                  variant="destructive"
                  disabled={deleting || stemStarting || stemState?.status === 'processing'}
                  onClick={() => void removeSong()}
                  title={stemState?.status === 'processing' ? 'Wait for layer separation to finish' : 'Delete this song from ChordScope'}
                >
                  <Trash2 /> {deleting ? 'Deleting…' : 'Delete song'}
                </Button>
              </section>

              <section className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <Metric label="Tempo" value={`${Math.round(selected.bpm)} BPM`} />
                <Metric label="Musical key" value={selected.musical_key} />
                <Metric label="Duration" value={formatTime(selected.duration)} />
              </section>

              <Card>
                <CardHeader className="border-b [.border-b]:pb-4">
                  <CardDescription className={eyebrow}>Playback</CardDescription>
                  <CardTitle className="text-sm">Audio waveform</CardTitle>
                  <CardAction>
                    <span className="font-mono text-xs text-muted-foreground tabular-nums">
                      {formatTime(currentTime)} / {formatTime(selected.duration)}
                    </span>
                  </CardAction>
                </CardHeader>
                <CardContent className="pt-4">
                  <div className="relative">
                    <div className="waveform min-h-[92px]" ref={waveContainer} />
                    {!waveReady && (
                      <div className="pointer-events-none absolute inset-0 grid place-items-center text-xs text-muted-foreground">
                        Loading waveform…
                      </div>
                    )}
                  </div>
                  <div className="mt-3 flex items-center gap-3">
                    <Button
                      size="icon"
                      className="rounded-full"
                      aria-label={playing ? 'Pause' : 'Play'}
                      onClick={togglePlayback}
                      disabled={!waveReady}
                    >
                      {playing ? <Pause fill="currentColor" /> : <Play fill="currentColor" />}
                    </Button>
                    <span className="w-14 text-xs text-muted-foreground">{playing ? 'Playing' : 'Paused'}</span>
                    <Slider
                      aria-label="Playback position"
                      value={[currentTime]}
                      max={selected.duration || 1}
                      step={0.1}
                      disabled={!waveReady}
                      onValueChange={([value]) => seek(value)}
                    />
                  </div>
                </CardContent>
              </Card>

              <StemMixer
                state={stemState}
                mode={stemPlayback.mode}
                muted={stemPlayback.muted}
                starting={stemStarting}
                currentTime={currentTime}
                onSeparate={() => void separateLayers()}
                onModeChange={stemPlayback.setMode}
                onToggleMute={stemPlayback.toggleMute}
                onSolo={stemPlayback.solo}
                onSeek={seek}
              />

            </div>
          )}
        </div>
      </SidebarInset>
    </SidebarProvider>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <Card size="sm">
      <CardHeader>
        <CardDescription className={eyebrow}>{label}</CardDescription>
        <CardTitle className="text-lg tracking-tight">{value}</CardTitle>
      </CardHeader>
    </Card>
  );
}
