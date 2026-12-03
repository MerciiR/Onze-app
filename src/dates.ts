// Pure date and streak logic. No React, no storage: easy to test.

/** Local calendar day as "YYYY-MM-DD" (not UTC, so a late-evening check-in counts for today). */
export function dayKey(date: Date): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

/** Same calendar day `n` days later (negative = earlier). Safe across DST changes. */
export function addDays(date: Date, n: number): Date {
  const copy = new Date(date.getFullYear(), date.getMonth(), date.getDate());
  copy.setDate(copy.getDate() + n);
  return copy;
}

/** The last `count` days, oldest first, ending today. */
export function lastDays(today: Date, count: number): Date[] {
  return Array.from({ length: count }, (_, i) => addDays(today, i - (count - 1)));
}

/**
 * Consecutive completed days up to today.
 * If today isn't done yet the streak is still "alive": count from yesterday,
 * so you don't see your streak reset to 0 every morning.
 */
export function currentStreak(done: ReadonlySet<string>, today: Date): number {
  let cursor = done.has(dayKey(today)) ? today : addDays(today, -1);
  let streak = 0;
  while (done.has(dayKey(cursor))) {
    streak++;
    cursor = addDays(cursor, -1);
  }
  return streak;
}

/** Longest run of consecutive days ever. */
export function bestStreak(done: ReadonlySet<string>): number {
  const days = [...done].sort();
  let best = 0;
  let run = 0;
  let prev: string | null = null;
  for (const key of days) {
    const expected = prev === null ? null : dayKey(addDays(parseKey(prev), 1));
    run = key === expected ? run + 1 : 1;
    best = Math.max(best, run);
    prev = key;
  }
  return best;
}

export function parseKey(key: string): Date {
  const [y, m, d] = key.split('-').map(Number);
  return new Date(y, m - 1, d);
}
