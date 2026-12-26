import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import WaveSurfer from 'wavesurfer.js';
import { AlertCircle, AudioLines, Disc3, Keyboard, Pause, Pencil, Play, RefreshCw, Trash2, Upload } from 'lucide-react';
import { deleteTrack, getStemState, getTrack, getTracks, saveTiming, startStemSeparation, uploadTrack, audioUrl } from './api';
import { formatTime } from './lib/formatTime';
import AppSidebar from './components/AppSidebar';
import StemMixer from './components/StemMixer';
import NotFound from './components/NotFound';
import TrackArtwork from './components/TrackArtwork';
import TempoControls from './components/TempoControls';
import Bookmarks from './components/Bookmarks';
import RenameSong from './components/RenameSong';
import type { SongAction } from './components/SongMenu';
import { useMetronome } from './hooks/useMetronome';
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
import { Popover, PopoverContent, PopoverDescription, PopoverHeader, PopoverTitle, PopoverTrigger } from '@/components/ui/popover';
import type { SeparationMethodId, StemState, Track } from './types';

const eyebrow = 'font-mono text-[10px] uppercase tracking-[0.15em] text-muted-foreground';

export default function App({ trackId }: { trackId?: string }) {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [tempoOpen, setTempoOpen] = useState(false);
  const [renaming, setRenaming] = useState<Track | null>(null);
  const [resettingTempo, setResettingTempo] = useState(false);
  const [shortcutsOpen, setShortcutsOpen] = useState(false);
  const timingRequest = useRef<AbortController | null>(null);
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
  const [method, setMethod] = useState<SeparationMethodId>('dsp');
  const [deleting, setDeleting] = useState(false);
  const deletion = useRef<AbortController | null>(null);
  const waveContainer = useRef<HTMLDivElement>(null);
  const wave = useRef<WaveSurfer | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const shortcutState = useRef({ currentTime: 0, playbackReady: false, selected: null as Track | null,
    metronomeToggle: () => {}, setMode: (_mode: 'layers' | 'original') => {}, togglePlayback: () => {}, seek: (_time: number) => {} });

  const stems = useMemo(() => stemState?.stems ?? [], [stemState]);
  const stemPlayback = useStemPlayback(wave, stems);
  const playbackReady = waveReady && stemState?.status === 'ready' && stems.length > 0;
  const metronome = useMetronome(wave, waveReady, selected?.bpm ?? 0,
    selected?.timing.detected_beat_offset ?? 0, selected?.timing.offset_ms ?? 0);
  shortcutState.current = {
    currentTime, playbackReady, selected, metronomeToggle: metronome.toggle,
    setMode: stemPlayback.setMode, togglePlayback, seek,
  };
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
  useEffect(() => () => timingRequest.current?.abort(), []);

  useEffect(() => {
    function handleShortcut(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null;
      if (target?.isContentEditable || target?.closest('input, textarea, select, [role="textbox"], [contenteditable="true"]')) return;
      if (target?.closest('button, a, [role="button"], [role="menuitem"], [role="slider"]')) return;

      const key = event.key.toLowerCase();
      if (key === '?' && !event.ctrlKey && !event.metaKey && !event.altKey) {
        event.preventDefault();
        setShortcutsOpen((open) => !open);
        return;
      }
      const state = shortcutState.current;
      if (!state.selected || !state.playbackReady || event.ctrlKey || event.metaKey || event.altKey) return;
      if (event.key === ' ') {
        event.preventDefault();
        state.togglePlayback();
      } else if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
        event.preventDefault();
        const direction = event.key === 'ArrowLeft' ? -1 : 1;
        const amount = event.shiftKey ? 10 : 5;
        state.seek(Math.max(0, Math.min(state.selected.duration, state.currentTime + direction * amount)));
      } else if (key === 'm') {
        event.preventDefault();
        state.metronomeToggle();
      } else if (key === 'l') {
        event.preventDefault();
        state.setMode('layers');
      } else if (key === 'o') {
        event.preventDefault();
        state.setMode('original');
      }
    }
    window.addEventListener('keydown', handleShortcut);
    return () => window.removeEventListener('keydown', handleShortcut);
  }, []);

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
  }, [selected?.id, method]);

  useEffect(() => {
    const trackId = selected?.id;
    if (!trackId) return;
    let cancelled = false;
    let timer: number | undefined;

    async function check() {
      try {
        let next = await getStemState(trackId!, method);
        if (cancelled) return;
        if (next.status === 'idle') next = await startStemSeparation(trackId!, method);
        if (cancelled) return;
        setStemState(next);
        if (next.status === 'processing' || next.status === 'queued') {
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
  }, [selected?.id, stemRefresh, method]);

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
      const next = await startStemSeparation(selected.id, method);
      setStemState(next);
      if (next.status === 'processing' || next.status === 'queued') setStemRefresh((value) => value + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not start layer separation.');
    } finally {
      setStemStarting(false);
    }
  }

  function changeMethod(next: SeparationMethodId) {
    if (next === method) return;
    // The current layer set is about to be replaced; stop rather than play a silent clock.
    wave.current?.pause();
    stemPlayback.pauseStems();
    setMethod(next);
  }

  async function removeSong(track: Track | null = selected) {
    if (!track || deletion.current) return;
    if (!window.confirm(
      `Delete “${track.display_name}”?\n\nThis permanently removes its imported audio, analysis, bookmarks, and saved instrument layers from ChordScope. Your original source file and downloaded files are kept.`,
    )) return;
    const controller = new AbortController();
    deletion.current = controller;
    setDeleting(true);
    setError('');
    if (track.id === selected?.id) { wave.current?.pause(); stemPlayback.pauseStems(); }
    try {
      await deleteTrack(track.id, controller.signal);
      if (controller.signal.aborted) return;
      setTracks((items) => items.filter((item) => item.id !== track.id));
      if (track.id === selected?.id) {
        setSelected(null); setStemState(null); navigate('/', { replace: true });
      }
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
    if (!wave.current || !playbackReady || deletion.current) return;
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
    metronome.resume();
    const instance = wave.current;
    void stemPlayback.playStems().then((started) => {
      if (started && wave.current === instance && !deletion.current) {
        void instance.play().catch(() => {
          stemPlayback.pauseStems();
          setError('Could not start playback. Try Play again.');
        });
      }
    });
  }

  function updateTrack(track: Track) {
    setSelected((current) => current?.id !== track.id ? current : current.timing.detection_complete
      && !track.timing.detection_complete
      ? { ...track, timing: { ...track.timing, detection_complete: true,
        detected_beat_offset: current.timing.detected_beat_offset } } : track);
    setTracks((items) => items.map((item) => item.id === track.id ? track : item));
  }

  function showTempo(open: boolean) {
    setTempoOpen(open);
    if (searchParams.has('panel')) {
      const next = new URLSearchParams(searchParams); next.delete('panel');
      setSearchParams(next, { replace: true });
    }
  }

  async function resetTempo(track: Track) {
    if (timingRequest.current) return;
    const controller = new AbortController(); timingRequest.current = controller;
    setResettingTempo(true); setError('');
    try {
      const saved = await saveTiming(track.id, null, 0, controller.signal);
      if (!controller.signal.aborted) updateTrack(saved);
    } catch (err) {
      if (!controller.signal.aborted) setError(err instanceof Error ? err.message : 'Could not reset tempo.');
    } finally {
      if (!controller.signal.aborted) { timingRequest.current = null; setResettingTempo(false); }
    }
  }

  function songAction(track: Track, action: SongAction) {
    if (deletion.current || resettingTempo) return;
    if (action === 'rename') setRenaming(track);
    else if (action === 'delete') void removeSong(track);
    else if (action === 'reset-tempo') void resetTempo(track);
    else if (action === 'tempo') {
      if (track.id === selected?.id) showTempo(true);
      else navigate(`/tracks/${encodeURIComponent(track.id)}?panel=tempo`);
    } else if (track.id === selected?.id && playbackReady) {
      if (action === 'layers' || action === 'original') stemPlayback.setMode(action);
      else if ((action === 'play' && !playing) || (action === 'pause' && playing)) togglePlayback();
    }
  }

  function updateAlignment(track: Track) {
    // Detection can finish while a timing save is in flight; merge only its fields.
    setSelected((current) => current && current.id === track.id ? {
      ...current,
      timing: { ...current.timing, detection_complete: true,
        detected_beat_offset: track.timing.detected_beat_offset },
    } : current);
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
        onAction={songAction} actionsDisabled={deleting || resettingTempo}
        playbackReady={playbackReady} playing={playing} mode={stemPlayback.mode}
      />
      {renaming && <RenameSong key={renaming.id} track={renaming} onClose={() => setRenaming(null)} onSaved={updateTrack} />}
      <SidebarInset>
        <header className="flex h-16 shrink-0 items-center gap-2 border-b px-4 md:px-6">
          <SidebarTrigger className="-ml-1" />
          <Separator orientation="vertical" className="mr-2 h-4 data-vertical:self-center" />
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
          <Popover open={shortcutsOpen} onOpenChange={setShortcutsOpen}>
            <PopoverTrigger asChild>
              <Button variant="outline" size="icon" aria-label="Keyboard shortcuts" title="Keyboard shortcuts">
                <Keyboard />
              </Button>
            </PopoverTrigger>
            <PopoverContent align="end" className="w-80">
              <PopoverHeader>
                <PopoverTitle>Keyboard shortcuts</PopoverTitle>
                <PopoverDescription>Use these while the song page is focused.</PopoverDescription>
              </PopoverHeader>
              <div className="mt-2 space-y-2 text-sm">
                <Shortcut keys="Space" label="Play / pause" />
                <Shortcut keys="← / →" label="Seek 5 seconds" />
                <Shortcut keys="Shift + ← / →" label="Seek 10 seconds" />
                <Shortcut keys="M" label="Toggle metronome" />
                <Shortcut keys="L" label="Use Layers" />
                <Shortcut keys="O" label="Use Original mix" />
                <Shortcut keys="?" label="Show / hide shortcuts" />
              </div>
            </PopoverContent>
          </Popover>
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
                Import a complete song to generate instrument layers and view its waveform, estimated key, and tempo.
              </p>
              <Button size="lg" onClick={() => fileInput.current?.click()}>
                <Upload /> Import an audio file
              </Button>
              <p className="mt-3 text-xs text-muted-foreground">MP3 · WAV · FLAC · M4A · Up to 500 MB · 30 minutes</p>
            </div>
          ) : (
            <div className="space-y-4">
              <section className="flex flex-wrap items-center gap-4">
                <TrackArtwork coverUrl={selected.cover_url} className="size-14 rounded-xl">
                  <AudioLines className="size-7" />
                </TrackArtwork>
                <div className="min-w-0 flex-1">
                  <p className={eyebrow}>Now analyzing</p>
                  <div className="flex min-w-0 items-center gap-2">
                    <h2 className="truncate text-xl font-semibold tracking-tight">{selected.display_name}</h2>
                    <Button size="icon-sm" variant="ghost" className="shrink-0" aria-label="Rename song" title="Rename song"
                      disabled={deleting} onClick={() => setRenaming(selected)}><Pencil /></Button>
                  </div>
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

              <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <TempoControls key={`tempo-${selected.id}`} track={selected} onSaved={updateTrack} onDetected={updateAlignment}
                  disabled={deleting || resettingTempo} metronome={metronome}
                  open={tempoOpen || searchParams.get('panel') === 'tempo'} onOpenChange={showTempo} />
                <Metric label="Musical key" value={selected.musical_key} />
                <Metric label="Duration" value={formatTime(selected.duration)} />
                <Bookmarks key={`bookmarks-${selected.id}`} trackId={selected.id} duration={selected.duration}
                  currentTime={currentTime} canSeek={waveReady} disabled={deleting} onSeek={seek} wave={wave} />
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
                      disabled={!playbackReady}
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
                  {!playbackReady && waveReady && (
                    <p role="status" className="mt-3 text-xs text-muted-foreground">Playback will be available when instrument layers are ready.</p>
                  )}
                  {stemPlayback.error && <p role="alert" className="mt-3 text-xs text-destructive">{stemPlayback.error}</p>}
                </CardContent>
              </Card>

              <StemMixer
                state={stemState}
                method={method}
                onMethodChange={changeMethod}
                mode={stemPlayback.mode}
                muted={stemPlayback.muted}
                volumes={stemPlayback.volumes}
                starting={stemStarting}
                currentTime={currentTime}
                duration={selected.duration}
                onSeparate={() => void separateLayers()}
                onModeChange={stemPlayback.setMode}
                onToggleMute={stemPlayback.toggleMute}
                onVolumeChange={stemPlayback.setVolume}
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

function Shortcut({ keys, label }: { keys: string; label: string }) {
  return (
    <div className="flex items-center justify-between gap-4">
      <span>{label}</span>
      <kbd className="rounded border bg-muted px-1.5 py-0.5 font-mono text-xs text-muted-foreground">{keys}</kbd>
    </div>
  );
}
