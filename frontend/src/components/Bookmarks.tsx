import { useEffect, useMemo, useRef, useState } from 'react';
import type { RefObject } from 'react';
import { createPortal } from 'react-dom';
import type WaveSurfer from 'wavesurfer.js';
import { AlertCircle, BookmarkPlus, BookMarked } from 'lucide-react';
import { deleteBookmark, getBookmarks, saveBookmark } from '../api';
import type { Bookmark, BookmarkInput } from '../types';
import { bookmarkTime } from '../lib/bookmarks';
import { Button } from '@/components/ui/button';
import { Card, CardAction, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Popover, PopoverContent, PopoverDescription, PopoverHeader, PopoverTitle, PopoverTrigger } from '@/components/ui/popover';
import { DRAFT_REGION, useBookmarkRegions } from '../hooks/useBookmarkRegions';
import BookmarkBox from './BookmarkBox';

type Props = {
  trackId: string; duration: number; currentTime: number; canSeek: boolean;
  disabled: boolean; onSeek: (time: number) => void; wave: RefObject<WaveSurfer | null>;
};
type Edit = BookmarkInput & { id?: string };
const sorted = (items: Bookmark[]) => items.sort((a, b) => a.start - b.start || a.id.localeCompare(b.id));

export default function Bookmarks({ trackId, duration, currentTime, canSeek, disabled, onSeek, wave }: Props) {
  const [bookmarks, setBookmarks] = useState<Bookmark[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  const [edit, setEdit] = useState<Edit | null>(null);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  const editingWaveform = useRef(false);
  const mutation = useRef<AbortController | null>(null);
  const editRef = useRef(edit);
  editRef.current = edit;
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true); setLoadError('');
    void getBookmarks(trackId, controller.signal).then((items) => {
      if (!controller.signal.aborted) setBookmarks(items);
    }).catch((err: unknown) => {
      if (!controller.signal.aborted) setLoadError(err instanceof Error ? err.message : 'Could not load bookmarks.');
    }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [trackId, retry]);
  useEffect(() => () => mutation.current?.abort(), []);

  function begin(value: Edit) {
    editingWaveform.current = true;
    setOpen(false);
    setError('');
    setEdit(value);
  }
  async function persist(value: Edit, moving = false) {
    if (mutation.current || disabled) return;
    if (!value.note.trim()) { setError('Enter a note inside the bookmark box.'); return; }
    const controller = new AbortController();
    mutation.current = controller; setBusy(true); setError('');
    try {
      const saved = await saveBookmark(trackId, { start: value.start, end: value.end, note: value.note }, value.id, controller.signal);
      if (controller.signal.aborted) return;
      setBookmarks((items) => sorted([...items.filter((item) => item.id !== saved.id), saved]));
      if (!moving) setEdit(null);
    } catch (err) {
      if (!controller.signal.aborted) {
        setError(err instanceof Error ? err.message : 'Could not save bookmark.');
        setBookmarks((items) => [...items]); // Reconcile geometry to the saved times.
      }
    } finally {
      if (!controller.signal.aborted) { mutation.current = null; setBusy(false); }
    }
  }
  async function remove(bookmark: Bookmark) {
    if (mutation.current || disabled) return;
    const controller = new AbortController();
    mutation.current = controller; setBusy(true); setError('');
    try {
      await deleteBookmark(trackId, bookmark.id, controller.signal);
      if (!controller.signal.aborted) {
        setBookmarks((items) => items.filter((item) => item.id !== bookmark.id));
        if (edit?.id === bookmark.id) setEdit(null);
      }
    } catch (err) {
      if (!controller.signal.aborted) setError(err instanceof Error ? err.message : 'Could not delete bookmark.');
    } finally {
      if (!controller.signal.aborted) { mutation.current = null; setBusy(false); }
    }
  }
  const start = edit && !edit.id ? edit.start : null;
  const end = edit?.end ?? null;
  const preview = useMemo(() => start !== null ? { start, end } : null, [start, end]);
  const slots = useBookmarkRegions({ wave, ready: canSeek, bookmarks, preview,
    locked: disabled || busy || Boolean(edit) || loading || Boolean(loadError), onSeek,
    onCreate: (start, end) => begin({ start: Math.max(0, start), end: Math.min(duration, end), note: '' }),
    onMove: (bookmark, start, end) => {
      start = Math.min(duration, Math.max(0, Math.round(start * 1000) / 1000));
      end = end === null ? null : Math.min(duration, Math.round(end * 1000) / 1000);
      if (end !== null && end <= start) { setBookmarks((items) => [...items]); return; }
      void persist({ ...bookmark, start, end }, true);
    },
  });
  function box(bookmark: Edit, key: string, inline: boolean) {
    const editing = Boolean(edit) && (key === DRAFT_REGION ? !edit?.id : edit?.id === key);
    return <BookmarkBox note={editing ? edit!.note : bookmark.note} editing={inline && editing}
      disabled={disabled || busy || (Boolean(edit) && !editing)} draft={!bookmark.id}
      onEdit={() => { if (!busy && !disabled) begin(bookmark); }}
      onDelete={() => { if (bookmark.id) void remove(bookmark as Bookmark); else { setEdit(null); setError(''); } }}
      onChange={(note) => setEdit((current) => current ? { ...current, note } : null)}
      onSave={() => { if (editRef.current) void persist(editRef.current); }}
      onCancel={() => { setEdit(null); setError(''); }} />;
  }
  return <>
    {slots.map((slot) => {
      const bookmark = slot.id === DRAFT_REGION ? edit : bookmarks.find((item) => item.id === slot.id);
      return bookmark ? createPortal(box(bookmark, slot.id, true), slot.element, slot.id) : null;
    })}
    <Card size="sm" aria-label="Song bookmarks">
      <CardHeader>
        <CardDescription className="font-mono text-[10px] uppercase tracking-[0.15em] text-muted-foreground">Bookmarks</CardDescription>
        <CardTitle className="text-lg tracking-tight">{loading ? '…' : loadError ? 'Unavailable' : bookmarks.length}</CardTitle>
        <CardAction className="self-center">
          <Popover open={open} onOpenChange={(value) => { if (value) editingWaveform.current = false; setOpen(value); }}>
            <PopoverTrigger asChild>
              <Button size="icon-sm" variant="ghost" aria-label="Open bookmarks" title="Bookmarks" className="relative">
                <BookMarked />
                {(error || loadError) && <AlertCircle aria-hidden="true" className="absolute -right-0.5 -top-0.5 size-3 text-destructive" />}
              </Button>
            </PopoverTrigger>
            <PopoverContent align="end" className="w-[28rem] max-w-[calc(100vw-2rem)] max-h-[80vh] overflow-y-auto space-y-3" aria-label="Bookmarks"
              onCloseAutoFocus={(event) => { if (editingWaveform.current) event.preventDefault(); }}>
              <PopoverHeader>
                <PopoverTitle>Bookmarks</PopoverTitle>
                <PopoverDescription>Saved moments and sections for this song.</PopoverDescription>
              </PopoverHeader>
              <Button size="sm" variant="outline" disabled={!canSeek || disabled || busy || Boolean(edit) || loading || Boolean(loadError)}
                onClick={() => begin({ start: Math.min(currentTime, duration), end: null, note: '' })}>
                <BookmarkPlus /> Add bookmark at {bookmarkTime(currentTime)}
              </Button>
              <p className="text-xs text-muted-foreground">Drag across the waveform to add a section. Double-click its note to edit in the box. Enter or click away to save, Shift+Enter for a new line, Escape to cancel. Right-click or use ⋯ for actions.</p>
              {loading ? <p role="status" className="text-xs text-muted-foreground">Loading bookmarks…</p> : loadError ?
                <div role="alert" className="flex items-center gap-2 text-xs text-destructive">{loadError}
                  <Button variant="outline" size="sm" onClick={() => setRetry((value) => value + 1)}>Retry bookmarks</Button>
                </div> : bookmarks.length === 0 ? <p className="text-xs text-muted-foreground">Save a moment or section with a note.</p> :
                <ol className="max-h-60 space-y-1 overflow-y-auto" aria-label="Saved bookmarks">
                  {bookmarks.map((bookmark, index) => <li key={bookmark.id} className="flex items-start gap-2 rounded-lg border p-2">
                    <Button variant="ghost" size="sm" className="shrink-0 font-mono text-xs" disabled={!canSeek || disabled}
                      aria-label={`Seek to bookmark ${index + 1}`} onClick={() => onSeek(bookmark.start)}>
                      {bookmarkTime(bookmark.start)}{bookmark.end !== null ? `–${bookmarkTime(bookmark.end)}` : ''}
                    </Button>
                    <div className="min-w-0 flex-1">{box(bookmark, bookmark.id, false)}</div>
                  </li>)}
                </ol>}
              {busy && <p role="status" className="text-xs text-muted-foreground">Saving bookmark…</p>}
            </PopoverContent>
          </Popover>
        </CardAction>
      </CardHeader>
      {error && <p role="alert" className="px-3 text-xs text-destructive">{error}</p>}
    </Card>
  </>;
}
