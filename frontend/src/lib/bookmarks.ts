export function bookmarkTime(seconds: number): string {
  const milliseconds = Math.round(Math.max(0, seconds) * 1000);
  const minutes = Math.floor(milliseconds / 60000);
  const rest = milliseconds % 60000;
  const whole = String(Math.floor(rest / 1000)).padStart(2, '0');
  const fraction = String(rest % 1000).padStart(3, '0').replace(/0+$/, '');
  return `${minutes}:${whole}${fraction ? `.${fraction}` : ''}`;
}

export function parseBookmarkTime(value: string): number | null {
  const match = /^(?:(\d+):)?(\d+(?:\.\d{1,3})?)$/.exec(value.trim());
  if (!match) return null;
  const seconds = Number(match[2]);
  if (match[1] !== undefined && seconds >= 60) return null;
  const time = Number(match[1] ?? 0) * 60 + seconds;
  return Number.isFinite(time) ? time : null;
}
