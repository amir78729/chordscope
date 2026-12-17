import { useEffect, useMemo, useState } from 'react';
import type { CSSProperties, KeyboardEvent, MouseEvent } from 'react';
import { Download, Volume2, VolumeX } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { getStemWaveform, stemDownloadUrl } from '../api';
import type { Stem, StemWaveform } from '../types';

type StemLayerProps = {
  stem: Stem;
  sampleRate: string | null;
  mode: 'original' | 'layers';
  isMuted: boolean;
  currentTime: number;
  onToggleMute: (id: string) => void;
  onSolo: (id: string) => void;
  onSeek: (time: number) => void;
};

const waveformPath = (peaks: number[]): string =>
  peaks
    .map((peak, index) => {
      const x = ((index + 0.5) / peaks.length) * 1000;
      const amplitude = Math.max(0.015, peak) * 48;
      return `M${x.toFixed(1)} ${(50 - amplitude).toFixed(1)}V${(50 + amplitude).toFixed(1)}`;
    })
    .join('');

export default function StemLayer({
  stem,
  sampleRate,
  mode,
  isMuted,
  currentTime,
  onToggleMute,
  onSolo,
  onSeek,
}: StemLayerProps) {
  const [waveform, setWaveform] = useState<StemWaveform | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setWaveform(null);
    setFailed(false);
    void getStemWaveform(stem.url, controller.signal)
      .then(setWaveform)
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === 'AbortError') return;
        setFailed(true);
      });
    return () => controller.abort();
  }, [stem.url]);

  const path = useMemo(() => (waveform ? waveformPath(waveform.peaks) : ''), [waveform]);
  const duration = waveform?.duration ?? 0;
  const progress = duration > 0 ? Math.min(1, Math.max(0, currentTime / duration)) : 0;
  const levelIndex = waveform
    ? Math.min(
        waveform.levels.length - 1,
        Math.max(0, Math.floor(currentTime * waveform.level_rate)),
      )
    : -1;
  const rawLevel = levelIndex >= 0 ? (waveform?.levels[levelIndex] ?? 0) : 0;
  const disabled = mode !== 'layers';
  const level = !disabled && isMuted ? 0 : rawLevel;
  const circleStyle: CSSProperties = {
    transform: `scale(${0.28 + 0.72 * Math.min(1, level)})`,
    opacity: 0.5 + 0.5 * Math.min(1, level),
  };

  const seekFromPointer = (event: MouseEvent<HTMLButtonElement>) => {
    if (duration <= 0) return;
    const rect = event.currentTarget.getBoundingClientRect();
    const fraction = Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width));
    onSeek(fraction * duration);
  };

  const seekFromKeyboard = (event: KeyboardEvent<HTMLButtonElement>) => {
    if (duration <= 0) return;
    if (event.key === 'ArrowLeft') {
      event.preventDefault();
      onSeek(Math.max(0, currentTime - 2));
    } else if (event.key === 'ArrowRight') {
      event.preventDefault();
      onSeek(Math.min(duration, currentTime + 2));
    }
  };

  return (
    <div className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-x-3 gap-y-3 rounded-xl border bg-card/40 px-4 py-3.5 md:grid-cols-[auto_minmax(8rem,11rem)_minmax(0,1fr)_auto] md:gap-x-4">
      <div className="relative flex size-10 shrink-0 items-center justify-center" aria-hidden="true">
        <span className="absolute size-9 rounded-full border border-border" />
        <span
          className="block size-9 rounded-full bg-primary transition-transform duration-100 ease-out motion-reduce:transition-none"
          style={circleStyle}
        />
      </div>

      <div className="min-w-0">
        <p className="truncate text-sm font-medium">{stem.label}</p>
        <p className="mt-1 text-xs text-muted-foreground">
          {isMuted && !disabled ? 'Muted' : mode === 'layers' ? 'In the layer mix' : 'Ready'}
          {sampleRate ? (
            <span className="text-muted-foreground/70"> · {sampleRate} WAV</span>
          ) : null}
        </p>
      </div>

      <div className="col-span-3 min-w-0 md:col-span-1 md:col-start-3 md:row-start-1">
        {waveform ? (
          <button
            type="button"
            className="relative block h-14 w-full min-w-0 cursor-pointer rounded-md text-left outline-none focus-visible:ring-2 focus-visible:ring-ring"
            aria-label={`Seek using ${stem.label} waveform`}
            onClick={seekFromPointer}
            onKeyDown={seekFromKeyboard}
          >
            <svg
              className="pointer-events-none absolute inset-0 size-full text-muted-foreground/35"
              viewBox="0 0 1000 100"
              preserveAspectRatio="none"
              aria-hidden="true"
            >
              <path d={path} fill="none" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round" />
            </svg>
            <svg
              className="pointer-events-none absolute inset-0 size-full text-primary"
              viewBox="0 0 1000 100"
              preserveAspectRatio="none"
              style={{ clipPath: `inset(0 ${(1 - progress) * 100}% 0 0)` }}
              aria-hidden="true"
            >
              <path d={path} fill="none" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round" />
            </svg>
            <span
              className="pointer-events-none absolute inset-y-0 w-px bg-foreground/80"
              style={{ left: `${progress * 100}%` }}
              aria-hidden="true"
            />
          </button>
        ) : (
          <div
            className="flex h-14 items-center rounded-md bg-muted/30 px-3 text-xs text-muted-foreground"
            role="status"
          >
            {failed ? 'Waveform unavailable' : 'Loading waveform…'}
          </div>
        )}
      </div>

      <div className="flex shrink-0 items-center gap-1 md:col-start-4 md:row-start-1">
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
        <Button variant="ghost" size="sm" disabled={disabled} onClick={() => onSolo(stem.id)}>
          Only
        </Button>
        <span className="mx-0.5 h-4 w-px bg-border" aria-hidden="true" />
        <Button
          asChild
          variant="ghost"
          size="icon-sm"
          aria-label={`Download ${stem.label} WAV`}
          title={`Download ${stem.label} as a lossless WAV`}
        >
          <a href={stemDownloadUrl(stem.url)} download={`${stem.label}.wav`}>
            <Download />
          </a>
        </Button>
      </div>
    </div>
  );
}
