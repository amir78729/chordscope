import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { AlertCircle, Metronome, Settings2 } from 'lucide-react';
import { detectTiming, saveTiming } from '../api';
import type { Track } from '../types';
import { Button } from '@/components/ui/button';
import { Card, CardAction, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Slider } from '@/components/ui/slider';
import { Popover, PopoverContent, PopoverDescription, PopoverHeader, PopoverTitle, PopoverTrigger } from '@/components/ui/popover';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';

type Props = {
  track: Track; onSaved: (track: Track) => void; onDetected: (track: Track) => void; disabled: boolean;
  metronome: { enabled: boolean; volume: number; error: string; toggle: () => void; setVolume: (volume: number) => void };
  open: boolean; onOpenChange: (open: boolean) => void;
};

export default function TempoControls({ track, onSaved, onDetected, disabled, metronome, open, onOpenChange }: Props) {
  const [bpm, setBpm] = useState(track.bpm > 0 ? String(track.bpm) : '');
  const [offset, setOffset] = useState(String(track.timing.offset_ms));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [detectError, setDetectError] = useState('');
  const [retry, setRetry] = useState(0);
  const [detecting, setDetecting] = useState(!track.timing.detection_complete);
  const saveController = useRef<AbortController | null>(null);
  const onSavedRef = useRef(onSaved);
  const onDetectedRef = useRef(onDetected);
  useEffect(() => { onSavedRef.current = onSaved; }, [onSaved]);
  useEffect(() => { onDetectedRef.current = onDetected; }, [onDetected]);
  useEffect(() => () => saveController.current?.abort(), []);
  useEffect(() => {
    setBpm(track.bpm > 0 ? String(track.bpm) : '');
    setOffset(String(track.timing.offset_ms));
  }, [track.bpm, track.timing.offset_ms]);

  useEffect(() => {
    if (track.timing.detection_complete) return;
    const controller = new AbortController();
    let timer: number | undefined;
    setDetecting(true);
    setDetectError('');
    async function check(start: boolean) {
      try {
        const state = await detectTiming(track.id, start, controller.signal);
        if (controller.signal.aborted) return;
        if (state.status === 'ready') {
          onDetectedRef.current(state.track);
          setDetecting(false);
        } else if (state.status === 'failed') {
          setDetectError(state.error ?? 'Could not detect beat alignment.');
          setDetecting(false);
        } else {
          timer = window.setTimeout(() => void check(false), 700);
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setDetectError(err instanceof Error ? err.message : 'Beat detection failed.');
          setDetecting(false);
        }
      }
    }
    void check(true);
    return () => { controller.abort(); window.clearTimeout(timer); };
  }, [track.id, track.timing.detection_complete, retry]);

  async function persist(reset: boolean) {
    if (saveController.current) return;
    const controller = new AbortController();
    saveController.current = controller;
    setSaving(true);
    setError('');
    const override = reset || Number(bpm) === track.detected_bpm ? null : Number(bpm);
    try {
      const saved = await saveTiming(track.id, override, reset ? 0 : Number(offset), controller.signal);
      if (controller.signal.aborted) return;
      setBpm(saved.bpm > 0 ? String(saved.bpm) : '');
      setOffset(String(saved.timing.offset_ms));
      onSavedRef.current(saved);
    } catch (err) {
      if (!controller.signal.aborted) setError(err instanceof Error ? err.message : 'Could not save timing.');
    } finally {
      if (!controller.signal.aborted) {
        saveController.current = null;
        setSaving(false);
      }
    }
  }

  const valid = bpm.trim() !== '' && Number.isFinite(Number(bpm)) && Number(bpm) > 0
    && offset.trim() !== '' && Number.isFinite(Number(offset));
  const changed = Number(bpm) !== track.bpm || Number(offset) !== track.timing.offset_ms;
  const ready = track.timing.detection_complete && track.bpm > 0;
  const hasError = Boolean(error || detectError || metronome.error);
  function submit(event: FormEvent) {
    event.preventDefault();
    if (valid) void persist(false);
  }

  return (
    <Card size="sm">
      <CardHeader>
        <CardDescription className="font-mono text-[10px] uppercase tracking-[0.15em] text-muted-foreground">Tempo</CardDescription>
        <CardTitle className="text-lg tracking-tight">{track.bpm > 0 ? `${track.bpm} BPM` : 'Unknown'}</CardTitle>
        <CardAction className="flex items-center gap-1 self-center">
          <Tooltip>
            <TooltipTrigger asChild>
              <Button size="icon-sm" variant={metronome.enabled ? 'secondary' : 'ghost'}
                aria-label={metronome.enabled ? 'Turn metronome off' : 'Turn metronome on'}
                aria-pressed={metronome.enabled} disabled={disabled || !ready} onClick={metronome.toggle}>
                <Metronome className={metronome.enabled ? 'text-primary' : 'text-muted-foreground'} />
              </Button>
            </TooltipTrigger>
            <TooltipContent>Metronome {metronome.enabled ? 'on' : 'off'}</TooltipContent>
          </Tooltip>
          <Popover open={open} onOpenChange={onOpenChange}>
            <PopoverTrigger asChild>
              <Button size="icon-sm" variant="ghost" aria-label="Tempo settings" title="Tempo settings" className="relative">
                <Settings2 />
                {hasError && <AlertCircle aria-hidden="true" className="absolute -right-0.5 -top-0.5 size-3 text-destructive" />}
              </Button>
            </PopoverTrigger>
            <PopoverContent align="start" className="w-80 max-h-[80vh] overflow-y-auto space-y-4" aria-label="Tempo settings">
              <PopoverHeader>
                <PopoverTitle>Tempo settings</PopoverTitle>
                <PopoverDescription>Detected: {track.detected_bpm > 0 ? `${track.detected_bpm} BPM` : 'Unknown'}. Audio speed stays unchanged.</PopoverDescription>
              </PopoverHeader>
              <form onSubmit={submit} className="space-y-3">
                <div className="grid grid-cols-2 gap-3">
                  <label className="space-y-1 text-xs font-medium" htmlFor="tempo-bpm">
                    <span>Tempo (BPM)</span>
                    <Input id="tempo-bpm" type="number" step="any" min="0" required
                      value={bpm} onChange={(event) => setBpm(event.target.value)} disabled={disabled || saving} />
                  </label>
                  <label className="space-y-1 text-xs font-medium" htmlFor="tempo-offset">
                    <span>Beat offset (ms)</span>
                    <Input id="tempo-offset" type="number" step="any" required aria-describedby="offset-help"
                      value={offset} onChange={(event) => setOffset(event.target.value)} disabled={disabled || saving} />
                  </label>
                </div>
                <p id="offset-help" className="text-xs text-muted-foreground">Positive offset moves clicks later; negative moves them earlier. Save to apply.</p>
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" type="submit" disabled={disabled || saving || !valid || !changed}>{saving ? 'Saving…' : 'Save timing'}</Button>
                  <Button size="sm" type="button" variant="outline" disabled={disabled || saving}
                    onClick={() => void persist(true)}>Reset to detected</Button>
                </div>
              </form>
              <div className="space-y-2 border-t pt-3">
                <div className="flex items-center justify-between text-xs">
                  <label htmlFor="metronome-volume" className="font-medium">Click volume</label>
                  <span className="text-muted-foreground">{Math.round(metronome.volume * 100)}%</span>
                </div>
                <Slider id="metronome-volume" aria-label="Metronome volume"
                  value={[metronome.volume * 100]} min={0} max={100} step={1}
                  onValueChange={([value]) => metronome.setVolume(value / 100)} />
              </div>
              {detecting && <p role="status" className="text-xs text-muted-foreground">Detecting beat alignment…</p>}
              {detectError && <div role="alert" className="space-y-2 text-xs text-destructive">
                <p>{detectError}</p><Button variant="outline" size="sm" disabled={disabled} onClick={() => setRetry((value) => value + 1)}>Retry detection</Button>
              </div>}
              {track.timing.detection_complete && track.timing.detected_beat_offset === null && (
                <p className="text-xs text-muted-foreground">No beat alignment found. Set a tempo and offset to align clicks from the song start.</p>
              )}
              <p className="text-xs text-muted-foreground">Clicks follow playback and seeking. Constant tempo may drift on songs with tempo changes.</p>
              {(error || metronome.error) && <p role="alert" className="text-xs text-destructive">{error || metronome.error}</p>}
            </PopoverContent>
          </Popover>
        </CardAction>
      </CardHeader>
      {hasError && <p role="status" className="sr-only">Tempo or metronome needs attention. Open Tempo settings.</p>}
    </Card>
  );
}
