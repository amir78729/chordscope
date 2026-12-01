import { Layers, Loader2, Volume2, VolumeX } from 'lucide-react';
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

const eyebrow = 'font-mono text-[10px] uppercase tracking-[0.15em] text-muted-foreground';

type StemMixerProps = {
  state: StemState | null;
  mode: PlaybackMode;
  muted: Record<string, boolean>;
  starting: boolean;
  onSeparate: () => void;
  onModeChange: (mode: PlaybackMode) => void;
  onToggleMute: (id: string) => void;
};

export default function StemMixer({
  state,
  mode,
  muted,
  starting,
  onSeparate,
  onModeChange,
  onToggleMute,
}: StemMixerProps) {
  const status = state?.status ?? 'loading';
  const progress = Math.round((state?.progress ?? 0) * 100);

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
            <Badge variant="outline" className="font-normal">DSP estimate</Badge>
          )}
        </CardAction>
      </CardHeader>

      <CardContent className="space-y-4 pt-4">
        {status === 'loading' && (
          <p className="text-sm text-muted-foreground">Checking for saved layers…</p>
        )}

        {status === 'idle' && (
          <div className="space-y-3">
            <p className="max-w-2xl text-sm text-muted-foreground">
              Split this track into estimated vocals, drums, bass, and other layers. Processing runs
              locally and the result is cached for later visits.
            </p>
            <Button onClick={onSeparate} disabled={starting}>
              {starting ? <Loader2 className="animate-spin" /> : <Layers />}
              {starting ? 'Starting…' : 'Separate layers'}
            </Button>
            <p className="text-xs text-muted-foreground">
              A few seconds to a minute depending on track length. Uses deterministic DSP, not a
              trained model.
            </p>
          </div>
        )}

        {status === 'processing' && (
          <div className="space-y-3" aria-live="polite">
            <div className="flex items-center justify-between gap-3">
              <p className="text-sm">Separating layers…</p>
              <span className="font-mono text-xs text-muted-foreground tabular-nums">{progress}%</span>
            </div>
            <div
              role="progressbar"
              aria-label="Layer separation progress"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={progress}
              className="h-2 overflow-hidden rounded-full bg-muted"
            >
              <div
                className="h-full rounded-full bg-primary transition-[width] duration-500"
                style={{ width: `${progress}%` }}
              />
            </div>
            <p className="text-xs text-muted-foreground">
              You can keep listening to the original mix while this runs.
            </p>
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
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-3">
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

            <div className="grid gap-2 sm:grid-cols-2">
              {(state?.stems ?? []).map((stem) => {
                const isMuted = Boolean(muted[stem.id]);
                const disabled = mode !== 'layers';
                return (
                  <div
                    key={stem.id}
                    className="flex items-center justify-between gap-3 rounded-lg border px-3 py-2"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium">{stem.label}</p>
                      <p className="text-xs text-muted-foreground">
                        {isMuted ? 'Muted' : mode === 'layers' ? 'In the layer mix' : 'Ready'}
                      </p>
                    </div>
                    <Button
                      variant={isMuted ? 'outline' : 'ghost'}
                      size="icon-sm"
                      aria-pressed={isMuted}
                      aria-label={`${isMuted ? 'Unmute' : 'Mute'} ${stem.label}`}
                      title={`${isMuted ? 'Unmute' : 'Mute'} ${stem.label}`}
                      disabled={disabled}
                      onClick={() => onToggleMute(stem.id)}
                    >
                      {isMuted ? <VolumeX /> : <Volume2 />}
                    </Button>
                  </div>
                );
              })}
            </div>

            <p className="text-xs leading-relaxed text-muted-foreground">
              Layers are deterministic DSP estimates, not studio stems. Expect bleed between parts;
              the center channel carries vocals plus any centered instruments. With every layer
              on, the mix is reconstructed. Mono sources produce three layers.
            </p>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
