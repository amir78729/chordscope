import type { ReactNode } from 'react';
import { MoreHorizontal, Pencil, Gauge, Play, Trash2 } from 'lucide-react';
import * as C from '@/components/ui/context-menu';
import * as D from '@/components/ui/dropdown-menu';
import { Button } from '@/components/ui/button';
import type { Track } from '../types';
export type SongAction = 'rename' | 'tempo' | 'reset-tempo' | 'delete' | 'play' | 'pause' | 'layers' | 'original';
type Props = { track: Track; children: ReactNode; onAction: (track: Track, action: SongAction) => void;
  disabled: boolean; canPlayback: boolean; playing: boolean; mode?: 'layers' | 'original'; };

export default function SongMenu({ track, children, onAction, disabled, canPlayback, playing, mode }: Props) {
  function items(context: boolean) {
    const Item = context ? C.ContextMenuItem : D.DropdownMenuItem;
    const Sub = context ? C.ContextMenuSub : D.DropdownMenuSub;
    const Trigger = context ? C.ContextMenuSubTrigger : D.DropdownMenuSubTrigger;
    const Content = context ? C.ContextMenuSubContent : D.DropdownMenuSubContent;
    const Separator = context ? C.ContextMenuSeparator : D.DropdownMenuSeparator;
    // Let the menu's dismiss/focus cycle finish before opening another overlay.
    const action = (value: SongAction) => () => window.setTimeout(() => onAction(track, value), 0);
    return <>
      <Item disabled={disabled} onSelect={action('rename')}><Pencil />Rename song</Item>
      <Sub><Trigger disabled={disabled}><Gauge />Tempo</Trigger><Content>
        <Item onSelect={action('tempo')}>Edit tempo…</Item>
        <Item onSelect={action('reset-tempo')}>Reset to detected</Item>
      </Content></Sub>
      <Sub><Trigger disabled={disabled || !canPlayback}><Play />Playback</Trigger><Content>
        <Item onSelect={action(playing ? 'pause' : 'play')}>{playing ? 'Pause' : 'Play'}</Item>
        <Separator />
        <Item onSelect={action('layers')}>{mode === 'layers' ? '✓ ' : ''}Layers</Item>
        <Item onSelect={action('original')}>{mode === 'original' ? '✓ ' : ''}Original mix</Item>
      </Content></Sub>
      <Separator />
      <Item disabled={disabled} variant="destructive" onSelect={action('delete')}><Trash2 />Delete song…</Item>
    </>;
  }
  return <C.ContextMenu>
    <C.ContextMenuTrigger asChild>{children}</C.ContextMenuTrigger>
    <C.ContextMenuContent onCloseAutoFocus={(event) => event.preventDefault()}>{items(true)}</C.ContextMenuContent>
    <D.DropdownMenu><D.DropdownMenuTrigger asChild>
      <Button variant="ghost" size="icon-sm" className="absolute right-1 top-2" disabled={disabled}
        aria-label={`Actions for ${track.display_name}`}><MoreHorizontal /></Button>
    </D.DropdownMenuTrigger>
      <D.DropdownMenuContent onCloseAutoFocus={(event) => event.preventDefault()}>{items(false)}</D.DropdownMenuContent>
    </D.DropdownMenu>
  </C.ContextMenu>;
}
