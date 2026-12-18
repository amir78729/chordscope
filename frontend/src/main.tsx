import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter, Route, Routes, useParams } from 'react-router-dom';
import App from './App';
import NotFound from './components/NotFound';
import DesktopStartup from './components/DesktopStartup';
import { TooltipProvider } from '@/components/ui/tooltip';
import './styles.css';

function TrackRoute() {
  const { trackId } = useParams();
  return <App key={trackId} trackId={trackId} />;
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <TooltipProvider>
      <DesktopStartup>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<App />} />
            <Route path="/tracks/:trackId" element={<TrackRoute />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </BrowserRouter>
      </DesktopStartup>
    </TooltipProvider>
  </React.StrictMode>,
);
