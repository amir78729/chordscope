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
import type { StemState } from '../types';
import type { PlaybackMode } from '../hooks/useStemPlayback';
import StemLayer from './StemLayer';

const eyebrow = 'font-mono text-[10px] uppercase tracking-[0.15em] text-muted-foreground';

type StemMixerProps = {
  state: StemState | null;
  mode: PlaybackMode;
  muted: Record<string, boolean>;
  starting: boolean;
  currentTime: number;
  onSeparate: () => void;
  onModeChange: (mode: PlaybackMode) => void;
  onToggleMute: (id: string) => void;
  onSolo: (id: string) => void;
  onSeek: (time: number) => void;
};

export default function StemMixer({
  state,
  mode,
  muted,
  starting,
  currentTime,
  onSeparate,
  onModeChange,
  onToggleMute,
  onSolo,
  onSeek,
}: StemMixerProps) {
  const status = state?.status ?? 'loading';
  const progress = state?.progress === null || state?.progress === undefined ? null : Math.round(state.progress * 100);
  const sampleRate = state?.sample_rate
    ? `${Number((state.sample_rate / 1000).toFixed(2))} kHz`
    : null;

  return (
    <Card>
      <CardHeader className="border-b [.border-b]:pb-4">
        <CardDescription className={eyebrow}>Source separation</CardDescription>
        <CardTitle className="text-sm">Instrument layers</CardTitle>
        <CardAction>
          {status === 'ready' ? (
            <Badge variant="secondary">{state?.stems.length ?? 0} layers</Badge>
          ) : status === 'processing' ? (
            <Badge variant="outline" className="gap-1.5 font-normal">
              <Loader2 className="size-3 animate-spin" />
              Separating
            </Badge>
          ) : (
            <Badge variant="outline" className="font-normal">Local model estimate</Badge>
          )}
        </CardAction>
      </CardHeader>

      <CardContent className="space-y-5 pt-5">
        {status === 'loading' && (
          <p className="text-sm text-muted-foreground">Checking for saved layers…</p>
        )}

        {status === 'idle' && (
          <div className="space-y-3">
            <p className="max-w-2xl text-sm text-muted-foreground">
              Split this track into estimated instrument layers. Processing runs locally and the result is cached for later visits.
            </p>
            <Button onClick={onSeparate} disabled={starting}>
              {starting ? <Loader2 className="animate-spin" /> : <Layers />}
              {starting ? 'Starting…' : 'Separate layers'}
            </Button>
            <p className="text-xs text-muted-foreground">
              Uses a local model estimate with possible bleed and artifacts.
            </p>
          </div>
        )}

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
              You can keep listening to the original mix while this runs.
            </p>
          </div>
        )}

        {status === 'unavailable' && (
          <div className="space-y-2" role="alert">
            <p className="text-sm text-muted-foreground">
              {state?.error ?? 'This local separation method is not configured.'}
            </p>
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

        {(status === 'ready' || state?.available_sets.length) && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
              <div
                role="group"
                aria-label="Playback source"
                className="inline-flex rounded-lg border bg-muted/40 p-1"
              >
                <Button
                  size="sm"
                  variant={mode === 'original' ? 'secondary' : 'ghost'}
                  aria-pressed={mode === 'original'}
                  onClick={() => onModeChange('original')}
                >
                  Original mix
                </Button>
                <Button
                  size="sm"
                  variant={mode === 'layers' ? 'secondary' : 'ghost'}
                  aria-pressed={mode === 'layers'}
                  onClick={() => onModeChange('layers')}
                >
                  Layers
                </Button>
              </div>
              <p className="text-xs text-muted-foreground">
                {mode === 'layers'
                  ? 'Mute any layer to hear the rest.'
                  : 'Choose Layers to mute individual parts.'}
              </p>
            </div>

            <div className="space-y-2.5">
              {(state?.stems ?? []).map((stem) => (
                <StemLayer
                  key={stem.id}
                  stem={stem}
                  sampleRate={sampleRate}
                  mode={mode}
                  isMuted={Boolean(muted[stem.id])}
                  currentTime={currentTime}
                  onToggleMute={onToggleMute}
                  onSolo={onSolo}
                  onSeek={onSeek}
                />
              ))}
            </div>

            <div className="space-y-1">
              <p className="text-xs leading-relaxed text-muted-foreground">
                Local model layers are estimates, not isolated studio stems. Expect remaining bleed, missing detail, and artifacts.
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
