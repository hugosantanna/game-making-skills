// Sample generated weather.json in seconds. Clamp at the ends for a single shot.
function sampleWeather(frames, seconds) {
  if (!Number.isFinite(seconds)) throw new RangeError("Expected a finite time");
  const t = Math.max(0, Math.min(seconds * 10, frames.length - 1));
  const i = Math.floor(t), a = frames[i], b = frames[i + 1] || a;
  const result = {};
  for (const key of Object.keys(a)) result[key] = a[key] + (b[key] - a[key]) * (t - i);
  return result;
}
