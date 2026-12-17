import { useState } from 'react';
import type { ReactNode } from 'react';
import { audioUrl } from '../api';

export default function TrackArtwork({
  coverUrl, className, children,
}: {
  coverUrl?: string;
  className: string;
  children: ReactNode;
}) {
  const [failedUrl, setFailedUrl] = useState<string>();
  const [loadedUrl, setLoadedUrl] = useState<string>();
  return (
    <span className={`relative grid shrink-0 place-items-center overflow-hidden bg-muted text-muted-foreground ${className}`} aria-hidden="true">
      {children}
      {coverUrl && failedUrl !== coverUrl && (
        <img
          src={audioUrl(coverUrl)}
          alt=""
          className={`absolute inset-0 size-full object-cover ${loadedUrl === coverUrl ? 'opacity-100' : 'opacity-0'}`}
          onLoad={() => setLoadedUrl(coverUrl)}
          onError={() => setFailedUrl(coverUrl)}
        />
      )}
    </span>
  );
}
