import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { RefObject } from 'react';
import type WaveSurfer from 'wavesurfer.js';
import { audioUrl } from '../api';
import type { Stem } from '../types';

export type PlaybackMode = 'original' | 'layers';

const SYNC_TOLERANCE_SECONDS = 0.08;
const HARD_SYNC_TOLERANCE_SECONDS = 0.25;
const MAX_CLOCK_CORRECTION = 0.02;
const CLOCK_CORRECTION_STRENGTH = 0.2;

export function useStemPlayback(wave: RefObject<WaveSurfer | null>, stems: Stem[]) {
  const [mode, setModeState] = useState<PlaybackMode>('layers');
  const [muted, setMuted] = useState<Record<string, boolean>>({});
  const [volumes, setVolumes] = useState<Record<string, number>>({});
  const [error, setError] = useState('');
  const audios = useRef<Map<string, HTMLAudioElement>>(new Map());
  const gains = useRef<Map<string, GainNode>>(new Map());
  const audioContext = useRef<AudioContext | null>(null);
  const generation = useRef(0);
  const originalVolume = useRef(1);

  const stemsKey = useMemo(() => stems.map((stem) => `${stem.id}:${stem.url}`).join('|'), [stems]);

  const pauseStems = useCallback(() => {
    for (const element of audios.current.values()) {
      element.pause();
      element.playbackRate = 1;
    }
  }, []);

  useEffect(() => {
    generation.current += 1;
    pauseStems();
    for (const element of audios.current.values()) {
      element.removeAttribute('src');
      element.load();
    }
    for (const gain of gains.current.values()) {
      gain.disconnect();
    }
    gains.current.clear();
    audioContext.current?.close();
    audioContext.current = null;
    const elements = new Map<string, HTMLAudioElement>();
    const context = stems.length ? new AudioContext() : null;
    audioContext.current = context;
    for (const stem of stems) {
      const element = new Audio();
      // Tauri serves the API from a loopback origin. Set CORS before assigning
      // the URL so Web Audio can route the media element through the shared mix.
      element.crossOrigin = 'anonymous';
      element.preload = 'auto';
      element.src = audioUrl(stem.url);
      if (context) {
        const source = context.createMediaElementSource(element);
        const gain = context.createGain();
        source.connect(gain).connect(context.destination);
        gain.gain.value = muted[stem.id] ? 0 : volumes[stem.id] ?? 1;
        gains.current.set(stem.id, gain);
      }
      elements.set(stem.id, element);
    }
    audios.current = elements;
    return () => {
      for (const element of elements.values()) {
        element.pause();
        element.removeAttribute('src');
        element.load();
      }
      elements.clear();
      for (const gain of gains.current.values()) gain.disconnect();
      gains.current.clear();
      void context?.close();
      if (audioContext.current === context) audioContext.current = null;
    };
  // Rebuild only when a selected layer set changes.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stemsKey, pauseStems]);

  useEffect(() => {
    for (const [id, element] of audios.current) {
      const gain = gains.current.get(id);
      if (gain) gain.gain.value = muted[id] ? 0 : volumes[id] ?? 1;
      else element.muted = Boolean(muted[id]);
    }
  }, [muted, stemsKey]);

  useEffect(() => {
    for (const [id, element] of audios.current) {
      const gain = gains.current.get(id);
      if (gain) gain.gain.value = muted[id] ? 0 : volumes[id] ?? 1;
      else element.volume = volumes[id] ?? 1;
    }
  }, [volumes, stemsKey]);

  useEffect(() => {
    if (mode !== 'layers' || !audios.current.size) return;
    let frame = 0;
    const correctClocks = () => {
      const target = wave.current?.getCurrentTime();
      if (target !== undefined) {
        for (const element of audios.current.values()) {
          if (element.paused || element.readyState < 2) continue;
          const drift = target - element.currentTime;
          if (Math.abs(drift) > HARD_SYNC_TOLERANCE_SECONDS) {
            element.currentTime = target;
            element.playbackRate = 1;
          } else {
            element.playbackRate = 1 + Math.max(
              -MAX_CLOCK_CORRECTION,
              Math.min(MAX_CLOCK_CORRECTION, drift * CLOCK_CORRECTION_STRENGTH),
            );
          }
        }
      }
      frame = requestAnimationFrame(correctClocks);
    };
    frame = requestAnimationFrame(correctClocks);
    return () => cancelAnimationFrame(frame);
  }, [mode, stemsKey, wave]);

  useEffect(() => {
    const instance = wave.current;
    if (!instance || mode !== 'layers') return;
    instance.setVolume(0);
    // Audio creation happens after the waveform may have loaded; cover both orders.
    const unsubscribe = instance.on('ready', () => instance.setVolume(0));
    return unsubscribe;
  }, [wave, mode, stemsKey]);

  const restoreOriginal = useCallback(() => {
    pauseStems();
    wave.current?.setVolume(originalVolume.current);
    setModeState('original');
  }, [pauseStems, wave]);

  const startAll = useCallback(async (time: number, token: number) => {
    const elements = [...audios.current.values()];
    for (const element of elements) element.currentTime = time;
    try {
      await audioContext.current?.resume();
      await Promise.all(elements.map((element) => element.play()));
      if (token !== generation.current) {
        for (const element of elements) element.pause();
        return false;
      }
      return true;
    } catch {
      if (token !== generation.current) return false;
      for (const element of elements) element.pause();
      wave.current?.pause();
      setError('Could not play the selected layers. Try Play again, or select Original mix.');
      return false;
    }
  }, [wave]);

  const playStems = useCallback(async () => {
    if (mode !== 'layers') return true;
    if (!audios.current.size) return false;
    setError('');
    const token = ++generation.current;
    return startAll(wave.current?.getCurrentTime() ?? 0, token);
  }, [mode, startAll, wave]);

  const seekStems = useCallback((time: number) => {
    generation.current += 1;
    for (const element of audios.current.values()) {
      element.currentTime = time;
      element.playbackRate = 1;
    }
  }, []);

  const syncStems = useCallback((time: number) => {
    if (mode !== 'layers') return;
    for (const element of audios.current.values()) {
      if (element.readyState >= 2 && !element.seeking && !element.paused && Math.abs(element.currentTime - time) > SYNC_TOLERANCE_SECONDS) {
        element.currentTime = time;
      }
    }
  }, [mode]);

  const setMode = useCallback((next: PlaybackMode) => {
    const instance = wave.current;
    if (!instance || next === mode) return;
    setError('');
    if (next === 'original') {
      generation.current += 1;
      restoreOriginal();
      return;
    }
    if (!audios.current.size) return;
    originalVolume.current = instance.getVolume();
    const wasPlaying = instance.isPlaying();
    const time = instance.getCurrentTime();
    const token = ++generation.current;
    const activate = async () => {
      if (wasPlaying && !await startAll(time, token)) return;
      if (token !== generation.current) return;
      instance.setVolume(0);
      setModeState('layers');
    };
    void activate();
  }, [restoreOriginal, startAll, wave, mode]);

  const toggleMute = useCallback((id: string) => setMuted((current) => ({ ...current, [id]: !current[id] })), []);

  const setVolume = useCallback((id: string, volume: number) => {
    if (!Number.isFinite(volume)) return;
    setVolumes((current) => ({ ...current, [id]: Math.max(0, Math.min(1, volume)) }));
  }, []);

  const solo = useCallback((id: string) => {
    setMuted(Object.fromEntries([...audios.current.keys()].map((key) => [key, key !== id])));
  }, []);

  return { mode, muted, volumes, error, available: stems.length > 0, setMode, setVolume, toggleMute, solo, playStems, pauseStems, seekStems, syncStems };
}
