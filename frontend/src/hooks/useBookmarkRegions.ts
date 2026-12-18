import { useEffect, useRef, useState } from 'react';
import type { RefObject } from 'react';
import type WaveSurfer from 'wavesurfer.js';
import RegionsPlugin from 'wavesurfer.js/dist/plugins/regions.esm.js';
import type { Bookmark } from '../types';

export type BookmarkSlot = { id: string; element: HTMLElement };
export const DRAFT_REGION = 'bookmark-draft';
type Options = {
  wave: RefObject<WaveSurfer | null>; ready: boolean; locked: boolean;
  bookmarks: Bookmark[]; preview: { start: number; end: number | null } | null;
  onCreate: (start: number, end: number) => void;
  onMove: (bookmark: Bookmark, start: number, end: number | null) => void;
  onSeek: (time: number) => void;
};

/** Regions own pointer geometry; React portals own their note editors and menus. */
export function useBookmarkRegions(options: Options): BookmarkSlot[] {
  const latest = useRef(options);
  latest.current = options;
  const plugin = useRef<RegionsPlugin | null>(null);
  const rendering = useRef(false);
  const handles = useRef(new WeakSet<Element>());
  const [slots, setSlots] = useState<BookmarkSlot[]>([]);

  useEffect(() => {
    const wave = options.wave.current;
    if (!options.ready || !wave) return;
    const regions = wave.registerPlugin(RegionsPlugin.create());
    plugin.current = regions;
    const created = regions.on('region-created', (region) => {
      if (rendering.current) return;
      const { start, end } = region;
      region.remove();
      if (!latest.current.locked && end > start) latest.current.onCreate(start, end);
    });
    const updated = regions.on('region-updated', (region, side) => {
      const current = latest.current;
      const bookmark = current.bookmarks.find((item) => item.id === region.id);
      if (current.locked || !bookmark) return;
      let start = region.start;
      let end = bookmark.end === null ? null : region.end;
      if (!side && bookmark.end !== null) {
        const length = bookmark.end - bookmark.start;
        start = Math.max(0, Math.min(start, wave.getDuration() - length));
        end = start + length;
      }
      current.onMove(bookmark, start, end);
    });
    const clicked = regions.on('region-clicked', (region, event) => {
      event.stopPropagation();
      if (latest.current.bookmarks.some((item) => item.id === region.id)) latest.current.onSeek(region.start);
    });
    return () => {
      created(); updated(); clicked(); regions.destroy(); plugin.current = null;
    };
  }, [options.wave, options.ready]);

  useEffect(() => {
    const regions = plugin.current;
    if (!regions) return;
    rendering.current = true;
    const desired = options.bookmarks.map((item) => ({ id: item.id, start: item.start, end: item.end }));
    if (options.preview) desired.push({ id: DRAFT_REGION, ...options.preview });
    for (const region of [...regions.getRegions()]) {
      if (!desired.some((item) => item.id === region.id)) region.remove();
    }
    for (const item of desired) {
      const settings = { start: item.start, end: item.end ?? item.start,
        drag: !options.locked, resize: !options.locked && item.end !== null };
      const existing = regions.getRegions().find((region) => region.id === item.id);
      if (existing) {
        existing.setOptions(settings);
        for (const handle of existing.element?.querySelectorAll('[part~="region-handle"]') ?? []) {
          if (!handles.current.has(handle)) {
            handle.addEventListener('pointerdown', (event) => event.stopPropagation());
            handles.current.add(handle);
          }
        }
        continue;
      }
      const content = document.createElement('div');
      Object.assign(content.style, { position: 'relative', width: '100%', maxWidth: '100%', boxSizing: 'border-box', padding: '4px 8px' });
      const region = regions.addRegion({ ...settings, id: item.id, minLength: item.end === null ? 0 : 0.001,
        color: 'rgba(182, 160, 255, 0.3)', content });
      if (region.element) {
        region.element.addEventListener('pointerdown', (event) => event.stopPropagation());
        for (const handle of region.element.querySelectorAll('[part~="region-handle"]')) {
          handle.addEventListener('pointerdown', (event) => event.stopPropagation());
          handles.current.add(handle);
        }
        region.element.addEventListener('contextmenu', (event) => {
          if (content.contains(event.target as Node)) return;
          event.preventDefault(); event.stopPropagation();
          content.firstElementChild?.dispatchEvent(new MouseEvent('contextmenu', {
            bubbles: true, cancelable: true, clientX: event.clientX, clientY: event.clientY,
          }));
        });
        if (item.end === null) { region.element.style.minWidth = '12px'; content.style.width = '200px'; }
      }
    }
    const next = regions.getRegions().flatMap((region) => region.content ? [{ id: region.id, element: region.content }] : []);
    setSlots((current) => current.length === next.length && current.every((slot, index) => slot.element === next[index].element)
      ? current : next);
    rendering.current = false;
    if (!options.locked) return regions.enableDragSelection({ color: 'rgba(182, 160, 255, 0.2)', minLength: 0.001 }, 5);
  }, [options.ready, options.bookmarks, options.locked, options.preview]);
  return slots;
}
