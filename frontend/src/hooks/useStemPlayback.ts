import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { RefObject } from 'react';
import type WaveSurfer from 'wavesurfer.js';
import { audioUrl } from '../api';
import type { Stem } from '../types';

export type PlaybackMode = 'original' | 'layers';

const SYNC_TOLERANCE_SECONDS = 0.08;

/**
 * Plays the separated layers in parallel and keeps them aligned to the
 * WaveSurfer clock. In layers mode WaveSurfer keeps playing at volume 0 as the
 * transport clock; the audible signal comes from one media element per stem.
 */
export function useStemPlayback(wave: RefObject<WaveSurfer | null>, stems: Stem[]) {
  const [mode, setModeState] = useState<PlaybackMode>('original');
  const [muted, setMuted] = useState<Record<string, boolean>>({});
  const audios = useRef<Map<string, HTMLAudioElement>>(new Map());

  const stemsKey = useMemo(
    () => stems.map((stem) => `${stem.id}:${stem.url}`).join('|'),
    [stems],
  );

  // Media elements are rebuilt only when the cached stem manifest changes.
  useEffect(() => {
    const elements = new Map<string, HTMLAudioElement>();
    for (const stem of stems) {
      const element = new Audio(audioUrl(stem.url));
      element.preload = 'auto';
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
    };
  }, [stemsKey]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    setModeState('original');
    setMuted({});
    wave.current?.setVolume(1);
    for (const element of audios.current.values()) element.pause();
  }, [stemsKey, wave]);

  useEffect(() => {
    for (const [id, element] of audios.current) {
      element.muted = Boolean(muted[id]);
    }
  }, [muted, stemsKey]);

  const pauseStems = useCallback(() => {
    for (const element of audios.current.values()) element.pause();
  }, []);

  const startAll = useCallback((time: number) => {
    for (const element of audios.current.values()) {
      element.currentTime = time;
      void element.play().catch(() => {
        // The element may reject play() while it is still buffering.
      });
    }
  }, []);

  const playStems = useCallback(() => {
    if (mode !== 'layers') return;
    startAll(wave.current?.getCurrentTime() ?? 0);
  }, [mode, startAll, wave]);

  const seekStems = useCallback((time: number) => {
    for (const element of audios.current.values()) element.currentTime = time;
  }, []);

  const syncStems = useCallback((time: number) => {
    if (mode !== 'layers') return;
    for (const element of audios.current.values()) {
      if (
        element.readyState >= 2
        && !element.seeking
        && !element.paused
        && Math.abs(element.currentTime - time) > SYNC_TOLERANCE_SECONDS
      ) {
        element.currentTime = time;
      }
    }
  }, [mode]);

  const setMode = useCallback(
    (next: PlaybackMode) => {
      const instance = wave.current;
      const playing = instance?.isPlaying() ?? false;
      const time = instance?.getCurrentTime() ?? 0;

      if (next === 'layers') {
        for (const [id, element] of audios.current) {
          element.currentTime = time;
          element.muted = Boolean(muted[id]);
        }
        instance?.setVolume(0);
        if (playing) startAll(time);
      } else {
        pauseStems();
        instance?.setVolume(1);
      }
      setModeState(next);
    },
    [muted, pauseStems, startAll, wave],
  );

  const toggleMute = useCallback((id: string) => {
    setMuted((current) => ({ ...current, [id]: !current[id] }));
  }, []);

  return {
    mode,
    muted,
    available: stems.length > 0,
    setMode,
    toggleMute,
    playStems,
    pauseStems,
    seekStems,
    syncStems,
  };
}
