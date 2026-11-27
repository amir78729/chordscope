export type ChordSegment = { start: number; end: number; chord: string; confidence: number };
export type Analysis = { duration: number; bpm: number; musical_key: string; chords: ChordSegment[]; progression: string[] };
export type Track = {
  id: string; original_name: string; duration: number; bpm: number; musical_key: string;
  created_at: string; audio_url?: string; analysis?: Analysis;
};
