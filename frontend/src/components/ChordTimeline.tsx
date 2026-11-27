import type { ChordSegment } from '@/types';

type Props = { chords: ChordSegment[]; duration: number; currentTime: number; onSeek: (time: number) => void };

export default function ChordTimeline({ chords, duration, currentTime, onSeek }: Props) {
  if (!duration) return <div className="py-8 text-sm text-muted-foreground">Chord timeline will appear after analysis.</div>;
  return (
    <div>
      <div className="mb-2 flex justify-between font-mono text-[10px] text-muted-foreground">
        <span>0:00</span>
        <span>{formatTime(duration / 2)}</span>
        <span>{formatTime(duration)}</span>
      </div>
      <div className="relative h-14 overflow-hidden rounded-md border bg-muted">
        {chords.map((chord, index) => {
          const left = (chord.start / duration) * 100;
          const width = ((chord.end - chord.start) / duration) * 100;
          const active = currentTime >= chord.start && currentTime < chord.end;
          return (
            <button
              className={`absolute inset-y-1.5 flex min-w-0 items-center justify-center overflow-hidden rounded border px-1 transition-colors focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none ${
                active
                  ? 'z-10 border-primary bg-primary text-primary-foreground'
                  : 'border-border bg-secondary text-secondary-foreground hover:bg-accent hover:text-accent-foreground'
              }`}
              key={`${chord.start}-${index}`}
              style={{ left: `${left}%`, width: `${Math.max(width, 0.35)}%` }}
              title={`${chord.chord} · ${Math.round(chord.confidence * 100)}% confidence · ${formatTime(chord.start)}`}
              onClick={() => onSeek(chord.start)}
            >
              <span className="truncate text-[10px] font-semibold">{chord.chord}</span>
            </button>
          );
        })}
        <div
          className="pointer-events-none absolute inset-y-0 z-20 w-px bg-foreground"
          style={{ left: `${(currentTime / duration) * 100}%` }}
        />
      </div>
    </div>
  );
}

export function formatTime(seconds: number): string {
  const safe = Math.max(0, Math.floor(seconds));
  return `${Math.floor(safe / 60)}:${String(safe % 60).padStart(2, '0')}`;
}
