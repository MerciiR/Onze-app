import { test } from 'node:test';
import assert from 'node:assert/strict';
import { addDays, bestStreak, currentStreak, dayKey, lastDays } from './dates.ts';

const today = new Date(2026, 11, 3, 23, 30); // 3 Dec 2026, late evening
const keys = (...offsets: number[]) => new Set(offsets.map((o) => dayKey(addDays(today, o))));

test('dayKey uses the local day, also late in the evening', () => {
  assert.equal(dayKey(today), '2026-12-03');
});

test('addDays crosses month and year boundaries', () => {
  assert.equal(dayKey(addDays(new Date(2026, 11, 31), 1)), '2027-01-01');
  assert.equal(dayKey(addDays(new Date(2026, 2, 1), -1)), '2026-02-28');
});

test('addDays survives the DST switch (NL: 29 Mar 2026)', () => {
  assert.equal(dayKey(addDays(new Date(2026, 2, 28), 1)), '2026-03-29');
  assert.equal(dayKey(addDays(new Date(2026, 2, 29), 1)), '2026-03-30');
});

test('lastDays returns oldest first, ending today', () => {
  const days = lastDays(today, 7).map(dayKey);
  assert.equal(days.length, 7);
  assert.equal(days[0], '2026-11-27');
  assert.equal(days[6], '2026-12-03');
});

test('streak counts today and the days before it', () => {
  assert.equal(currentStreak(keys(0, -1, -2), today), 3);
});

test('streak stays alive if today is not done yet', () => {
  assert.equal(currentStreak(keys(-1, -2), today), 2);
});

test('streak breaks on a missed day', () => {
  assert.equal(currentStreak(keys(0, -2, -3), today), 1);
  assert.equal(currentStreak(keys(-2, -3), today), 0);
});

test('streak is 0 without check-ins', () => {
  assert.equal(currentStreak(new Set(), today), 0);
});

test('bestStreak finds the longest run anywhere', () => {
  assert.equal(bestStreak(keys(0, -5, -6, -7, -8, -10)), 4);
  assert.equal(bestStreak(new Set()), 0);
  assert.equal(bestStreak(new Set(['2026-12-31', '2027-01-01'])), 2);
});
