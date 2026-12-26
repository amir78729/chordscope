export type Analysis = { duration: number; bpm: number; musical_key: string };
export type BookmarkInput = { start: number; end: number | null; note: string };
export type Bookmark = BookmarkInput & { id: string };
export type Track = {
  id: string; original_name: string; display_name: string; duration: number; bpm: number; musical_key: string;
  created_at: string; audio_url?: string; cover_url?: string; analysis?: Analysis;
  detected_bpm: number;
  timing: {
    bpm_override: number | null; offset_ms: number;
    detected_beat_offset: number | null; detection_complete: boolean;
  };
};

export type TimingDetection = {
  status: 'idle' | 'processing' | 'ready' | 'failed'; error: string | null; track: Track;
};

export type Stem = {
  id: string; label: string; file: string; url: string;
  /** AI layers only: heuristic from model output and frequency evidence, not a calibrated probability. */
  confidence?: number | null;
};
export type SeparationMethodId = 'dsp' | 'htdemucs';
export type StemStatus = 'unavailable' | 'idle' | 'queued' | 'processing' | 'ready' | 'failed';
export type StemSet = {
  set_id: string; method_id: SeparationMethodId; label: string; separator_version: string;
  created_at: string | null; sample_rate: number | null; provenance_verified: boolean; stems: Stem[];
};
export type StemState = {
  status: StemStatus;
  progress: number | null;
  stage: string | null;
  stems: Stem[];
  error: string | null;
  error_code: string | null;
  separator_version: string | null;
  sample_rate: number | null;
  created_at: string | null;
  method_id: SeparationMethodId;
  run_id: string | null;
  set_id: string | null;
  provenance_verified: boolean;
  available_sets: StemSet[];
};

export type StemWaveform = {
  duration: number;
  peaks: number[];
  levels: number[];
  level_rate: number;
};
