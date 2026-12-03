import { useCallback, useEffect, useState } from 'react';
import { Habit, loadHabits, saveHabits } from './storage';

export function useHabits() {
  const [habits, setHabits] = useState<Habit[]>([]);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    loadHabits().then((h) => {
      setHabits(h);
      setLoaded(true);
    });
  }, []);

  // Save after every change, but never before the first load (that would wipe stored data).
  useEffect(() => {
    if (loaded) saveHabits(habits).catch(() => {});
  }, [habits, loaded]);

  const add = useCallback((name: string) => {
    const trimmed = name.trim();
    if (!trimmed) return;
    setHabits((prev) => [
      ...prev,
      {
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
        name: trimmed,
        createdAt: new Date().toISOString(),
        done: [],
      },
    ]);
  }, []);

  const toggle = useCallback((id: string, day: string) => {
    setHabits((prev) =>
      prev.map((h) =>
        h.id !== id
          ? h
          : { ...h, done: h.done.includes(day) ? h.done.filter((d) => d !== day) : [...h.done, day] },
      ),
    );
  }, []);

  const remove = useCallback((id: string) => {
    setHabits((prev) => prev.filter((h) => h.id !== id));
  }, []);

  return { habits, loaded, add, toggle, remove };
}
