import { useEffect, useMemo, useState } from 'react';
import {
  Alert,
  AppState,
  FlatList,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import { bestStreak, currentStreak, dayKey, lastDays } from './src/dates';
import type { Habit } from './src/storage';
import { useHabits } from './src/useHabits';

const WEEKDAYS = ['zo', 'ma', 'di', 'wo', 'do', 'vr', 'za'];
const C = {
  bg: '#F6F5F1',
  card: '#FFFFFF',
  text: '#1C1C1A',
  muted: '#7A786F',
  line: '#E4E2DA',
  accent: '#2F7A55',
  accentSoft: '#DCEEE3',
};

/** "Today" that rolls over when the app comes back to the foreground on a new day. */
function useToday() {
  const [today, setToday] = useState(() => new Date());
  useEffect(() => {
    const sub = AppState.addEventListener('change', (state) => {
      if (state === 'active') setToday(new Date());
    });
    return () => sub.remove();
  }, []);
  return today;
}

function confirmDelete(name: string, onConfirm: () => void) {
  const message = `"${name}" en alle afvinkingen worden verwijderd.`;
  if (Platform.OS === 'web') {
    if (window.confirm(message)) onConfirm();
    return;
  }
  Alert.alert('Gewoonte verwijderen?', message, [
    { text: 'Annuleren', style: 'cancel' },
    { text: 'Verwijderen', style: 'destructive', onPress: onConfirm },
  ]);
}

export default function App() {
  return (
    <SafeAreaProvider>
      <StatusBar style="dark" />
      <Home />
    </SafeAreaProvider>
  );
}

function Home() {
  const { habits, loaded, add, toggle, remove } = useHabits();
  const today = useToday();
  const todayKey = dayKey(today);
  const week = useMemo(() => lastDays(today, 7), [today]);
  const [draft, setDraft] = useState('');

  const doneToday = habits.filter((h) => h.done.includes(todayKey)).length;
  const longDate = today.toLocaleDateString('nl-NL', { weekday: 'long', day: 'numeric', month: 'long' });
  const dateLabel = longDate.charAt(0).toUpperCase() + longDate.slice(1); // "Donderdag 3 december"

  const submit = () => {
    add(draft);
    setDraft('');
  };

  return (
    <SafeAreaView style={styles.screen} edges={['top', 'bottom']}>
      <KeyboardAvoidingView style={styles.flex} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <View style={styles.header}>
          <Text style={styles.date}>{dateLabel}</Text>
          <Text style={styles.title}>Vandaag</Text>
          {habits.length > 0 && (
            <>
              <Text style={styles.progressText}>
                {doneToday === habits.length ? 'Alles gedaan. Goed bezig.' : `${doneToday} van ${habits.length} gedaan`}
              </Text>
              <View style={styles.progressTrack}>
                <View style={[styles.progressFill, { width: `${(doneToday / habits.length) * 100}%` }]} />
              </View>
            </>
          )}
        </View>

        <FlatList
          style={styles.flex}
          contentContainerStyle={styles.list}
          data={habits}
          keyExtractor={(h) => h.id}
          keyboardShouldPersistTaps="handled"
          ListEmptyComponent={
            loaded ? (
              <View style={styles.empty}>
                <Text style={styles.emptyTitle}>Begin klein</Text>
                <Text style={styles.emptyText}>
                  Voeg één of twee gewoontes toe die je elke dag wilt doen, bijvoorbeeld "10 min wandelen" of "2
                  glazen water bij het ontbijt". Liever iets kleins dat je volhoudt dan iets groots dat je na een week
                  laat liggen.
                </Text>
              </View>
            ) : undefined
          }
          renderItem={({ item }) => (
            <HabitCard
              habit={item}
              today={today}
              week={week}
              onToggle={(day) => toggle(item.id, day)}
              onDelete={() => confirmDelete(item.name, () => remove(item.id))}
            />
          )}
        />

        <View style={styles.addBar}>
          <TextInput
            style={styles.input}
            value={draft}
            onChangeText={setDraft}
            onSubmitEditing={submit}
            placeholder="Nieuwe gewoonte…"
            placeholderTextColor={C.muted}
            returnKeyType="done"
            maxLength={60}
          />
          <Pressable
            style={({ pressed }) => [styles.addButton, !draft.trim() && styles.addButtonDisabled, pressed && styles.pressed]}
            onPress={submit}
            disabled={!draft.trim()}
            accessibilityRole="button"
            accessibilityLabel="Gewoonte toevoegen"
          >
            <Text style={styles.addButtonText}>Voeg toe</Text>
          </Pressable>
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

function HabitCard({
  habit,
  today,
  week,
  onToggle,
  onDelete,
}: {
  habit: Habit;
  today: Date;
  week: Date[];
  onToggle: (day: string) => void;
  onDelete: () => void;
}) {
  const done = useMemo(() => new Set(habit.done), [habit.done]);
  const todayKey = dayKey(today);
  const isDone = done.has(todayKey);
  const streak = currentStreak(done, today);
  const best = bestStreak(done);

  return (
    <View style={styles.card}>
      <Pressable
        style={({ pressed }) => [styles.cardMain, pressed && styles.pressed]}
        onPress={() => onToggle(todayKey)}
        onLongPress={onDelete}
        accessibilityRole="checkbox"
        accessibilityState={{ checked: isDone }}
        accessibilityLabel={habit.name}
        accessibilityHint="Tik om af te vinken voor vandaag, houd vast om te verwijderen"
      >
        <View style={[styles.check, isDone && styles.checkDone]}>
          {isDone && <Text style={styles.checkMark}>✓</Text>}
        </View>
        <View style={styles.flex}>
          <Text style={[styles.habitName, isDone && styles.habitNameDone]} numberOfLines={2}>
            {habit.name}
          </Text>
          <Text style={styles.streak}>
            {streak > 0 ? `${streak} ${streak === 1 ? 'dag' : 'dagen'} op rij` : 'Nog geen reeks'}
            {best > streak ? `  ·  record ${best}` : ''}
          </Text>
        </View>
      </Pressable>

      <View style={styles.week}>
        {week.map((d) => {
          const key = dayKey(d);
          const on = done.has(key);
          const isToday = key === todayKey;
          return (
            <Pressable
              key={key}
              style={styles.day}
              onPress={() => onToggle(key)}
              hitSlop={4}
              accessibilityRole="checkbox"
              accessibilityState={{ checked: on }}
              accessibilityLabel={`${habit.name}, ${d.toLocaleDateString('nl-NL', { weekday: 'long', day: 'numeric', month: 'long' })}`}
            >
              <Text style={[styles.dayLabel, isToday && styles.dayLabelToday]}>{WEEKDAYS[d.getDay()]}</Text>
              <View style={[styles.dot, on && styles.dotOn, isToday && !on && styles.dotToday]} />
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  screen: { flex: 1, backgroundColor: C.bg },
  header: { paddingHorizontal: 20, paddingTop: 12, paddingBottom: 16 },
  date: { color: C.muted, fontSize: 15 },
  title: { color: C.text, fontSize: 34, fontWeight: '700', marginTop: 2 },
  progressText: { color: C.muted, fontSize: 15, marginTop: 10 },
  progressTrack: { height: 6, backgroundColor: C.line, borderRadius: 3, marginTop: 8, overflow: 'hidden' },
  progressFill: { height: '100%', backgroundColor: C.accent, borderRadius: 3 },
  list: { paddingHorizontal: 16, paddingBottom: 16, gap: 12 },
  empty: { padding: 24, marginTop: 24 },
  emptyTitle: { color: C.text, fontSize: 20, fontWeight: '600', marginBottom: 8 },
  emptyText: { color: C.muted, fontSize: 16, lineHeight: 23 },
  card: { backgroundColor: C.card, borderRadius: 16, borderWidth: 1, borderColor: C.line, overflow: 'hidden' },
  cardMain: { flexDirection: 'row', alignItems: 'center', gap: 14, padding: 16 },
  check: {
    width: 30,
    height: 30,
    borderRadius: 15,
    borderWidth: 2,
    borderColor: C.line,
    alignItems: 'center',
    justifyContent: 'center',
  },
  checkDone: { backgroundColor: C.accent, borderColor: C.accent },
  checkMark: { color: '#fff', fontSize: 16, fontWeight: '700' },
  habitName: { color: C.text, fontSize: 17, fontWeight: '600' },
  habitNameDone: { color: C.muted },
  streak: { color: C.muted, fontSize: 13, marginTop: 3 },
  week: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderTopWidth: 1,
    borderTopColor: C.line,
  },
  day: { alignItems: 'center', gap: 5, minWidth: 32 },
  dayLabel: { color: C.muted, fontSize: 12 },
  dayLabelToday: { color: C.text, fontWeight: '700' },
  dot: { width: 14, height: 14, borderRadius: 7, backgroundColor: C.line },
  dotOn: { backgroundColor: C.accent },
  dotToday: { borderWidth: 2, borderColor: C.accent, backgroundColor: C.accentSoft },
  addBar: {
    flexDirection: 'row',
    gap: 10,
    padding: 12,
    borderTopWidth: 1,
    borderTopColor: C.line,
    backgroundColor: C.bg,
  },
  input: {
    flex: 1,
    minWidth: 0,
    backgroundColor: C.card,
    borderWidth: 1,
    borderColor: C.line,
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 12,
    fontSize: 16,
    color: C.text,
  },
  addButton: { backgroundColor: C.accent, borderRadius: 12, paddingHorizontal: 18, justifyContent: 'center' },
  addButtonDisabled: { opacity: 0.4 },
  addButtonText: { color: '#fff', fontSize: 16, fontWeight: '600' },
  pressed: { opacity: 0.6 },
});
