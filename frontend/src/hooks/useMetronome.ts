import { useEffect, useRef, useState } from 'react';
import type { RefObject } from 'react';
import type WaveSurfer from 'wavesurfer.js';
import { Metronome } from '../lib/metronome';

export function useMetronome(
  wave: RefObject<WaveSurfer | null>, ready: boolean,
  bpm: number, anchor: number, offsetMs: number,
) {
  const [enabled, setEnabled] = useState(false);
  const [volume, setVolume] = useState(0.5);
  const [error, setError] = useState('');
  const context = useRef<AudioContext | null>(null);
  const scheduler = useRef<Metronome | null>(null);
  const settings = useRef({ bpm, anchor, offsetMs });

  useEffect(() => {
    settings.current = { bpm, anchor, offsetMs };
    scheduler.current?.stop();
  }, [bpm, anchor, offsetMs]);

  useEffect(() => { scheduler.current?.setVolume(volume); }, [volume, enabled]);

  // Called directly from a user gesture, including Play after a webview suspension.
  function resume() {
    if (!context.current) return;
    void context.current.resume().catch(() => setError('Could not start metronome audio. Toggle it to retry.'));
  }

  function toggle() {
    if (enabled) {
      scheduler.current?.stop();
      setEnabled(false);
      return;
    }
    try {
      context.current ??= new AudioContext({ latencyHint: 'interactive' });
      scheduler.current ??= new Metronome(context.current);
      scheduler.current.setVolume(volume);
      setError('');
      resume();
      setEnabled(true);
    } catch {
      setError('Metronome audio is unavailable in this browser.');
    }
  }

  useEffect(() => {
    const instance = wave.current;
    if (!enabled || !ready || !instance) return;
    const media = instance.getMediaElement();
    let waiting = false;
    const stop = () => scheduler.current?.stop();
    const stall = () => { waiting = true; stop(); };
    const play = () => { waiting = false; stop(); };
    const tick = () => {
      if (media.paused || media.ended || media.seeking || waiting || media.readyState < 3) {
        stop();
        return;
      }
      scheduler.current?.tick(media.currentTime, media.duration, settings.current);
    };
    media.addEventListener('waiting', stall);
    media.addEventListener('playing', play);
    media.addEventListener('pause', stop);
    media.addEventListener('seeking', stop);
    media.addEventListener('ended', stop);
    const unsubscribe = instance.on('seeking', stop);
    const interval = window.setInterval(tick, 25);
    tick();
    return () => {
      window.clearInterval(interval);
      unsubscribe();
      media.removeEventListener('waiting', stall);
      media.removeEventListener('playing', play);
      media.removeEventListener('pause', stop);
      media.removeEventListener('seeking', stop);
      media.removeEventListener('ended', stop);
      stop();
    };
  }, [wave, enabled, ready]);

  useEffect(() => () => {
    scheduler.current?.dispose();
    if (context.current) void context.current.close();
    scheduler.current = null;
    context.current = null;
  }, []);

  return { enabled, volume, error, toggle, setVolume, resume };
}
