import AsyncStorage from '@react-native-async-storage/async-storage';

export type Habit = {
  id: string;
  name: string;
  createdAt: string; // ISO timestamp
  done: string[]; // day keys "YYYY-MM-DD"
};

// Versioned key: if the data shape ever changes, bump it and migrate instead of crashing on old data.
const KEY = 'gewoontes:v1';

export async function loadHabits(): Promise<Habit[]> {
  const raw = await AsyncStorage.getItem(KEY);
  if (!raw) return [];
  try {
    const parsed: unknown = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.filter(isHabit) : [];
  } catch {
    return []; // corrupt data: start empty rather than crash on launch
  }
}

export async function saveHabits(habits: Habit[]): Promise<void> {
  await AsyncStorage.setItem(KEY, JSON.stringify(habits));
}

function isHabit(value: unknown): value is Habit {
  const h = value as Habit;
  return (
    typeof h === 'object' && h !== null &&
    typeof h.id === 'string' && typeof h.name === 'string' &&
    Array.isArray(h.done) && h.done.every((d) => typeof d === 'string')
  );
}
