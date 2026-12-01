import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';

export default function NotFound({ track = false }: { track?: boolean }) {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 px-4 text-center">
      <p className="font-mono text-sm text-muted-foreground">404</p>
      <h1 className="text-2xl font-semibold tracking-tight">
        {track ? 'Song not found' : 'Page not found'}
      </h1>
      <p className="max-w-md text-sm text-muted-foreground">
        {track
          ? 'This song is no longer available in your local library.'
          : 'The page you’re looking for doesn’t exist.'}
      </p>
      <Button asChild><Link to="/">Back to library</Link></Button>
    </div>
  );
}
