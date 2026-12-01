export type ChordSegment = { start: number; end: number; chord: string; confidence: number };
export type Analysis = { duration: number; bpm: number; musical_key: string; chords: ChordSegment[]; progression: string[] };
export type Track = {
  id: string; original_name: string; duration: number; bpm: number; musical_key: string;
  created_at: string; audio_url?: string; analysis?: Analysis;
};

export type Stem = { id: string; label: string; file: string; url: string };
export type StemStatus = 'idle' | 'processing' | 'ready' | 'failed';
export type StemState = {
  status: StemStatus;
  progress: number;
  stems: Stem[];
  error: string | null;
  separator_version: string | null;
  sample_rate: number | null;
  created_at: string | null;
};
