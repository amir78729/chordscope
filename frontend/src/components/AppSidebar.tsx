import { AudioLines, FolderOpen, Loader2, Music2, Plus } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
} from '@/components/ui/sidebar';
import type { Track } from '@/types';
import TrackArtwork from './TrackArtwork';
import SongMenu from './SongMenu';
import type { SongAction } from './SongMenu';

type Props = {
  tracks: Track[];
  selectedId?: string;
  loading: boolean;
  onImport: () => void;
  onAction: (track: Track, action: SongAction) => void;
  actionsDisabled: boolean;
  playbackReady: boolean;
  playing: boolean;
  mode: 'layers' | 'original';
};

export default function AppSidebar({ tracks, selectedId, loading, onImport, onAction, actionsDisabled, playbackReady, playing, mode }: Props) {
  return (
    <Sidebar collapsible="offcanvas">
      <SidebarHeader>
        <div className="flex items-center gap-2 px-1 py-1.5">
          <div className="grid size-9 shrink-0 place-items-center rounded-lg bg-primary text-primary-foreground">
            <AudioLines className="size-5" />
          </div>
          <div className="grid min-w-0 leading-tight">
            <span className="truncate text-sm font-semibold">ChordScope</span>
            <span className="truncate text-xs text-muted-foreground">Music intelligence, local</span>
          </div>
        </div>
        <Button className="w-full" onClick={onImport} disabled={loading}>
          {loading ? <Loader2 className="animate-spin" /> : <Plus />}
          {loading ? 'Analyzing track…' : 'Import music'}
        </Button>
      </SidebarHeader>

      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupLabel className="justify-between">
            Your library
            <Badge variant="secondary">{tracks.length}</Badge>
          </SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              {tracks.map((track) => (
                <SidebarMenuItem key={track.id}>
                  <SongMenu track={track} onAction={onAction} disabled={actionsDisabled}
                    canPlayback={selectedId === track.id && playbackReady}
                    playing={selectedId === track.id && playing} mode={selectedId === track.id ? mode : undefined}>
                  <SidebarMenuButton
                    asChild
                    isActive={selectedId === track.id}
                    tooltip={track.display_name}
                    className="h-auto gap-2 py-2 pr-9"
                  >
                    <Link to={`/tracks/${encodeURIComponent(track.id)}`} aria-current={selectedId === track.id ? 'page' : undefined}>
                      <TrackArtwork coverUrl={track.cover_url} className="size-7 rounded-md">
                        <Music2 className="size-3.5" />
                      </TrackArtwork>
                      <span className="grid min-w-0 flex-1 leading-tight">
                        <span className="truncate text-sm font-medium">{track.display_name}</span>
                        <span className="truncate text-xs text-muted-foreground">
                          {track.musical_key} · {track.bpm > 0 ? `${track.bpm} BPM` : 'Unknown tempo'}
                        </span>
                      </span>
                    </Link>
                  </SidebarMenuButton>
                  </SongMenu>
                </SidebarMenuItem>
              ))}
            </SidebarMenu>

            {tracks.length === 0 && (
              <div className="mt-1 flex flex-col items-center gap-2 rounded-lg border border-dashed px-3 py-8 text-center text-xs text-muted-foreground">
                <FolderOpen className="size-5" />
                <span>Your imported tracks will appear here.</span>
              </div>
            )}
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter>
        <div className="flex items-center gap-2 px-2 text-xs text-muted-foreground">
          <span className="size-2 shrink-0 rounded-full bg-emerald-500" />
          Stored on this device
        </div>
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  );
}
