import { useEffect, useRef, useState } from 'react';
import { Layers, Loader2 } from 'lucide-react';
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
import type { SeparationMethodId, StemState } from '../types';
import type { PlaybackMode } from '../hooks/useStemPlayback';
import StemLayer from './StemLayer';

const eyebrow = 'font-mono text-[10px] uppercase tracking-[0.15em] text-muted-foreground';

const METHODS: { id: SeparationMethodId; label: string }[] = [
  { id: 'dsp', label: 'DSP' },
  { id: 'htdemucs', label: 'AI' },
];

type StemMixerProps = {
  state: StemState | null;
  method: SeparationMethodId;
  onMethodChange: (method: SeparationMethodId) => void;
  mode: PlaybackMode;
  muted: Record<string, boolean>;
  volumes: Record<string, number>;
  starting: boolean;
  currentTime: number;
  duration: number;
  onSeparate: () => void;
  onModeChange: (mode: PlaybackMode) => void;
  onToggleMute: (id: string) => void;
  onVolumeChange: (id: string, volume: number) => void;
  onSolo: (id: string) => void;
  onSeek: (time: number) => void;
};

export default function StemMixer({
  state,
  method,
  onMethodChange,
  mode,
  muted,
  volumes,
  starting,
  currentTime,
  duration,
  onSeparate,
  onModeChange,
  onToggleMute,
  onVolumeChange,
  onSolo,
  onSeek,
}: StemMixerProps) {
  const layersRef = useRef<HTMLDivElement>(null);
  const waveformBoundsRef = useRef({ left: 0, width: 0 });
  const [waveformBounds, setWaveformBounds] = useState({ left: 0, width: 0 });
  const status = state?.status ?? 'loading';
  const progress = state?.progress === null || state?.progress === undefined ? null : Math.round(state.progress * 100);
  useEffect(() => {
    const container = layersRef.current;
    if (!container) return;
    let observedWaveform: HTMLElement | null = null;
    let observer: ResizeObserver;
    const measure = () => {
      const waveform = container.querySelector<HTMLElement>('[data-stem-waveform="true"]');
      if (!waveform) {
        if (waveformBoundsRef.current.left !== 0 || waveformBoundsRef.current.width !== 0) {
          waveformBoundsRef.current = { left: 0, width: 0 };
          setWaveformBounds({ left: 0, width: 0 });
        }
        return;
      }
      const containerBox = container.getBoundingClientRect();
      const waveformBox = waveform.getBoundingClientRect();
      const next = { left: waveformBox.left - containerBox.left, width: waveformBox.width };
      if (next.left !== waveformBoundsRef.current.left || next.width !== waveformBoundsRef.current.width) {
        waveformBoundsRef.current = next;
        setWaveformBounds(next);
      }
      if (observedWaveform !== waveform) {
        if (observedWaveform) observer.unobserve(observedWaveform);
        observedWaveform = waveform;
        observer.observe(waveform);
      }
    };
    observer = new ResizeObserver(measure);
    measure();
    observer.observe(container);
    const mutations = new MutationObserver(measure);
    mutations.observe(container, { childList: true, subtree: true });
    window.addEventListener('resize', measure);
    return () => {
      observer.disconnect();
      mutations.disconnect();
      window.removeEventListener('resize', measure);
    };
  }, [state?.stems.length, mode]);

  return (
    <Card>
      <CardHeader className="border-b [.border-b]:pb-4">
        <CardDescription className={eyebrow}>Source separation</CardDescription>
        <CardTitle className="text-sm">Instrument layers</CardTitle>
        <CardAction>
          {status === 'ready' ? (
            <Badge variant="secondary">{state?.stems.length ?? 0} layers</Badge>
          ) : status === 'processing' || status === 'queued' ? (
            <Badge variant="outline" className="gap-1.5 font-normal">
              <Loader2 className="size-3 animate-spin" />
              {status === 'queued' ? 'Queued' : 'Separating'}
            </Badge>
          ) : (
            <Badge variant="outline" className="font-normal">{method === 'htdemucs' ? 'AI estimate' : 'DSP estimate'}</Badge>
          )}
        </CardAction>
      </CardHeader>

      <CardContent className="space-y-5 pt-5">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <div role="group" aria-label="Layer extraction method" className="inline-flex rounded-lg border bg-muted/40 p-1">
            {METHODS.map((item) => (
              <Button
                key={item.id}
                size="sm"
                variant={method === item.id ? 'secondary' : 'ghost'}
                aria-pressed={method === item.id}
                onClick={() => onMethodChange(item.id)}
              >
                {item.label}
              </Button>
            ))}
          </div>
          <p className="text-xs text-muted-foreground">
            {method === 'htdemucs'
              ? 'A local model separates the song; frequency analysis decides which instruments are present.'
              : 'Fast signal-processing estimate that works without any model.'}
          </p>
        </div>

        {status === 'loading' && (
          <p className="text-sm text-muted-foreground">Checking for saved layers…</p>
        )}

        {status === 'idle' && (
          <p role="status" className="text-sm text-muted-foreground">Preparing instrument layers automatically…</p>
        )}

        {status === 'queued' && <p role="status" className="text-sm text-muted-foreground">Waiting for another song to finish generating layers. This song will start automatically.</p>}

        {status === 'processing' && (
          <div className="space-y-3" aria-live="polite">
            <div className="flex items-center justify-between gap-3">
              <p className="text-sm">Separating layers…</p>
              <span className="font-mono text-xs text-muted-foreground tabular-nums">{progress === null ? state?.stage ?? 'Working' : `${progress}%`}</span>
            </div>
            <div
              role="progressbar"
              aria-label="Layer separation progress"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={progress ?? undefined}
              className="h-2 overflow-hidden rounded-full bg-muted"
            >
              <div
                className="h-full rounded-full bg-primary transition-[width] duration-500"
                style={{ width: `${progress ?? 12}%` }}
              />
            </div>
            <p className="text-xs text-muted-foreground">
              Playback will be available when the layers are ready. You can leave this song open or browse your library while processing continues.
            </p>
          </div>
        )}

        {status === 'unavailable' && (
          <div className="space-y-2" role="alert">
            <p className="text-sm text-muted-foreground">
              {state?.error ?? 'This separation method is not configured.'}
            </p>
            {method === 'htdemucs' ? (
              <Button variant="outline" onClick={() => onMethodChange('dsp')}><Layers /> Use DSP layers</Button>
            ) : (
              <>
                <p className="text-xs text-muted-foreground">Your imported song is kept. Retry to prepare its instrument layers for playback.</p>
                <Button variant="outline" onClick={onSeparate} disabled={starting}><Layers /> Retry layers</Button>
              </>
            )}
            {state?.available_sets.length ? (
              <p className="text-xs text-muted-foreground">Saved layer sets remain available to play.</p>
            ) : null}
          </div>
        )}

        {status === 'failed' && (
          <div className="space-y-3" role="alert">
            <p className="text-sm text-destructive">
              {state?.error ?? 'Layer separation failed.'}
            </p>
            <Button variant="outline" onClick={onSeparate} disabled={starting}>
              <Layers /> Try again
            </Button>
          </div>
        )}

        {status === 'ready' && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
              <div
                role="group"
                aria-label="Playback source"
                className="inline-flex rounded-lg border bg-muted/40 p-1"
              >
                <Button
                  size="sm"
                  variant={mode === 'layers' ? 'secondary' : 'ghost'}
                  aria-pressed={mode === 'layers'}
                  onClick={() => onModeChange('layers')}
                >
                  Layers
                </Button>
                <Button
                  size="sm"
                  variant={mode === 'original' ? 'secondary' : 'ghost'}
                  aria-pressed={mode === 'original'}
                  onClick={() => onModeChange('original')}
                >
                  Original mix
                </Button>
              </div>
              <p className="text-xs text-muted-foreground">
                {mode === 'layers'
                  ? 'Adjust each layer’s volume, mute it, or listen to it alone.'
                  : 'Choose Layers to adjust volume or mute individual parts.'}
              </p>
            </div>

            <div ref={layersRef} className="relative space-y-2.5">
              <span
                className="pointer-events-none absolute inset-y-0 z-10 w-px bg-foreground/80"
                style={{
                  left: waveformBounds.width > 0
                    ? waveformBounds.left + waveformBounds.width * (duration > 0 ? Math.min(1, Math.max(0, currentTime / duration)) : 0)
                    : 0,
                }}
                aria-hidden="true"
              />
              {(state?.stems ?? []).map((stem) => (
                <StemLayer
                  key={stem.id}
                  stem={stem}
                  mode={mode}
                  isMuted={Boolean(muted[stem.id])}
                  volume={volumes[stem.id] ?? 1}
                  currentTime={currentTime}
                  onToggleMute={onToggleMute}
                  onVolumeChange={onVolumeChange}
                  onSolo={onSolo}
                  onSeek={onSeek}
                />
              ))}
            </div>

            <div className="space-y-1">
              <p className="text-xs leading-relaxed text-muted-foreground">
                {method === 'htdemucs'
                  ? 'AI layers are estimates, not isolated studio stems. Confidence is a heuristic from loudness and frequency range, not a probability; instruments without clear evidence are omitted.'
                  : 'DSP layers are estimates, not isolated studio stems. Expect remaining bleed, missing detail, and artifacts.'}
              </p>
              <p className="text-xs leading-relaxed text-muted-foreground">
                Downloads are the stored lossless WAV files — served directly, never re-encoded.
              </p>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
