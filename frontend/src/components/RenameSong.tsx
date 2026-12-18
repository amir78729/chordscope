import { useEffect, useRef, useState } from 'react';
import { renameTrack } from '../api';
import type { Track } from '../types';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';

export default function RenameSong({ track, onClose, onSaved }: {
  track: Track; onClose: () => void; onSaved: (track: Track) => void;
}) {
  const [name, setName] = useState(track.display_name);
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);
  async function save() {
    if (request.current || !name.trim()) return;
    const controller = new AbortController();
    request.current = controller; setSaving(true); setError('');
    try {
      const saved = await renameTrack(track.id, name.trim(), controller.signal);
      if (!controller.signal.aborted) { onSaved(saved); onClose(); }
    } catch (err) {
      if (!controller.signal.aborted) setError(err instanceof Error ? err.message : 'Rename failed.');
    } finally {
      if (!controller.signal.aborted) { request.current = null; setSaving(false); }
    }
  }
  return <Dialog open onOpenChange={(open) => { if (!open && !saving) onClose(); }}>
    <DialogContent>
      <DialogHeader><DialogTitle>Rename song</DialogTitle>
        <DialogDescription>Change the name in your library. Original file: {track.original_name}</DialogDescription>
      </DialogHeader>
      <form onSubmit={(event) => { event.preventDefault(); void save(); }} className="space-y-4">
        <label className="block space-y-2 text-sm">Song name
          <Input autoFocus value={name} maxLength={255} required disabled={saving}
            onFocus={(event) => event.target.select()} onChange={(event) => setName(event.target.value)} />
        </label>
        {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
        <DialogFooter>
          <Button type="button" variant="outline" disabled={saving} onClick={onClose}>Cancel</Button>
          <Button type="submit" disabled={saving || !name.trim() || name.trim() === track.display_name}>{saving ? 'Saving…' : 'Save name'}</Button>
        </DialogFooter>
      </form>
    </DialogContent>
  </Dialog>;
}
