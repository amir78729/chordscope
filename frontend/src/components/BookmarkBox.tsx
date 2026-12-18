import { useEffect, useRef } from 'react';
import { MoreHorizontal, Pencil, Trash2 } from 'lucide-react';
import { ContextMenu, ContextMenuTrigger, ContextMenuContent, ContextMenuItem } from '@/components/ui/context-menu';
import { DropdownMenu, DropdownMenuTrigger, DropdownMenuContent, DropdownMenuItem } from '@/components/ui/dropdown-menu';

type Props = {
  note: string; editing: boolean; disabled: boolean; draft?: boolean;
  onEdit: () => void; onDelete: () => void; onChange: (note: string) => void;
  onSave: () => void; onCancel: () => void;
};

/** Also rendered through a portal inside WaveSurfer's shadow DOM. */
export default function BookmarkBox(props: Props) {
  const editor = useRef<HTMLTextAreaElement>(null);
  const cancelled = useRef(false);
  useEffect(() => {
    if (!props.editing) return;
    cancelled.current = false;
    // Regions virtual-append their content after creation; wait until it is attached.
    const timer = window.setTimeout(() => { editor.current?.focus(); editor.current?.select(); }, 20);
    return () => window.clearTimeout(timer);
  }, [props.editing]);
  return <ContextMenu>
    <ContextMenuTrigger asChild>
      <div style={{ display: 'flex', alignItems: 'flex-start', gap: 4, minWidth: 0, color: 'var(--foreground)', font: '13px var(--font-sans)' }}
        onDoubleClick={(event) => { event.stopPropagation(); if (!props.disabled) props.onEdit(); }}>
        {props.editing ? <textarea ref={editor} aria-label="Bookmark note" placeholder="Add a note…" maxLength={4000}
          value={props.note} disabled={props.disabled}
          style={{ flex: 1, minWidth: 80, width: '100%', minHeight: 52, maxHeight: 80, resize: 'none', boxSizing: 'border-box', background: 'var(--background)', color: 'var(--foreground)', border: '1px solid var(--ring)', borderRadius: 4, padding: 4, font: 'inherit' }}
          onPointerDown={(event) => event.stopPropagation()} onClick={(event) => event.stopPropagation()}
          onDoubleClick={(event) => event.stopPropagation()}
          onChange={(event) => props.onChange(event.target.value)}
          onBlur={() => { if (!cancelled.current) props.onSave(); }}
          onKeyDown={(event) => {
            event.stopPropagation();
            if (event.nativeEvent.isComposing) return;
            if (event.key === 'Escape') { event.preventDefault(); cancelled.current = true; props.onCancel(); }
            else if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); props.onSave(); }
          }} />
          : <span style={{ flex: 1, minWidth: 0, maxHeight: 60, overflow: 'auto', whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}
            title={props.note}>{props.note || 'New bookmark'}</span>}
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <button type="button" aria-label="Bookmark menu" disabled={props.disabled}
              onPointerDown={(event) => event.stopPropagation()} onClick={(event) => event.stopPropagation()}
              style={{ display: 'flex', flexShrink: 0, alignItems: 'center', justifyContent: 'center', width: 24, height: 24, padding: 0, border: 0, borderRadius: 4, background: 'var(--background)', color: 'var(--foreground)', cursor: 'pointer' }}>
              <MoreHorizontal size={16} />
            </button>
          </DropdownMenuTrigger>
          <DropdownMenuContent onCloseAutoFocus={(event) => event.preventDefault()}>
            <DropdownMenuItem disabled={props.disabled} onSelect={props.onEdit}><Pencil />Edit note</DropdownMenuItem>
            <DropdownMenuItem variant="destructive" disabled={props.disabled} onSelect={props.onDelete}><Trash2 />{props.draft ? 'Discard bookmark' : 'Delete bookmark'}</DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </ContextMenuTrigger>
    <ContextMenuContent onCloseAutoFocus={(event) => event.preventDefault()}>
      <ContextMenuItem disabled={props.disabled} onSelect={props.onEdit}><Pencil />Edit note</ContextMenuItem>
      <ContextMenuItem variant="destructive" disabled={props.disabled} onSelect={props.onDelete}><Trash2 />{props.draft ? 'Discard bookmark' : 'Delete bookmark'}</ContextMenuItem>
    </ContextMenuContent>
  </ContextMenu>;
}
