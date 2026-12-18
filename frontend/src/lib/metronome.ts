export type BeatGrid = { bpm: number; anchor: number; offsetMs: number };

/** The grid extends in both directions from the anchor; no negative audio timestamps. */
export function nextBeat(time: number, grid: BeatGrid): number | null {
  if (!Number.isFinite(grid.bpm) || grid.bpm <= 0 || !Number.isFinite(time)
    || !Number.isFinite(grid.anchor) || !Number.isFinite(grid.offsetMs)) return null;
  const period = 60 / grid.bpm;
  // Reduce the anchor to a phase to keep large signed offsets numerically stable.
  const phase = ((grid.anchor + grid.offsetMs / 1000) % period + period) % period;
  const beat = phase + Math.ceil((Math.max(0, time) - phase - 1e-9) / period) * period;
  return Number.isFinite(beat) ? Math.max(0, beat) : null;
}

/** Web Audio owns click timing; the media element remains the playback clock. */
export class Metronome {
  private readonly gain: GainNode;
  private readonly clicks = new Map<OscillatorNode, GainNode>();
  private lastBeat = -Infinity;
  private lastTime: number | null = null;
  private lastContextTime = 0;

  constructor(private readonly context: AudioContext) {
    this.gain = context.createGain();
    this.gain.connect(context.destination);
  }

  setVolume(volume: number): void {
    this.gain.gain.value = Math.max(0, Math.min(1, volume));
  }

  stop(): void {
    for (const [click, envelope] of this.clicks) {
      click.onended = null;
      click.stop();
      click.disconnect();
      envelope.disconnect();
    }
    this.clicks.clear();
    this.lastBeat = -Infinity;
    this.lastTime = null;
  }

  dispose(): void {
    this.stop();
    this.gain.disconnect();
  }

  tick(time: number, duration: number, grid: BeatGrid): void {
    const now = this.context.currentTime;
    // Cancel queued clicks on seeks, stalls, or a suspended audio clock.
    if (this.lastTime !== null
      && Math.abs(time - this.lastTime - (now - this.lastContextTime)) > 0.04) this.stop();
    this.lastTime = time;
    this.lastContextTime = now;
    if (this.context.state !== 'running') return;
    const latency = (this.context.baseLatency || 0) + (this.context.outputLatency || 0);
    let beat = nextBeat(time + latency + 0.005, grid);
    // A bounded lookahead prevents timer jitter without accumulating song-length timers.
    for (let count = 0; count < 32 && beat !== null && beat < duration && beat < time + latency + 0.12; count++) {
      if (beat > this.lastBeat + 1e-6) {
        this.schedule(now + beat - time - latency);
        this.lastBeat = beat;
      }
      beat = nextBeat(beat + 1e-6, grid);
    }
  }

  private schedule(at: number): void {
    const click = this.context.createOscillator();
    const envelope = this.context.createGain();
    click.frequency.value = 1000;
    envelope.gain.setValueAtTime(0.0001, at);
    envelope.gain.exponentialRampToValueAtTime(0.5, at + 0.001);
    envelope.gain.exponentialRampToValueAtTime(0.0001, at + 0.035);
    click.connect(envelope);
    envelope.connect(this.gain);
    this.clicks.set(click, envelope);
    click.onended = () => {
      click.disconnect();
      envelope.disconnect();
      this.clicks.delete(click);
    };
    click.start(at);
    click.stop(at + 0.04);
  }
}
