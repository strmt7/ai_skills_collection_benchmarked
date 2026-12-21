import { subscribeWithSelector } from "zustand/middleware";
import { createStore } from "zustand/vanilla";

type Task = Readonly<{ id: string; title: string }>;
type State = {
  items: readonly Task[];
  selectedId: string | null;
  isLoading: boolean;
  error: string | null;
};

type Actions = {
  load: () => Promise<void>;
  select: (id: string | null) => void;
  remove: (id: string) => void;
  reset: () => void;
};

function parseTasks(value: unknown): Task[] {
  if (!Array.isArray(value)) throw new TypeError("Expected a task list");
  const ids = new Set<string>();
  return value.map((item: unknown) => {
    if (
      !item || typeof item !== "object" ||
      !("id" in item) || typeof item.id !== "string" || !item.id.trim() ||
      !("title" in item) || typeof item.title !== "string" ||
      ids.has(item.id)
    ) throw new TypeError("Expected tasks with unique IDs and text titles");
    ids.add(item.id);
    return { id: item.id, title: item.title };
  });
}

function empty(): State {
  return { items: [], selectedId: null, isLoading: false, error: null };
}

export function createTaskStore(fetchTasks: (signal: AbortSignal) => Promise<unknown>) {
  let active: AbortController | undefined;
  return createStore<State & Actions>()(
    subscribeWithSelector((set, get) => ({
      ...empty(),
      async load() {
        const previous = active;
        const request = new AbortController();
        active = request;
        set({ isLoading: true, error: null });
        previous?.abort();
        if (active !== request) return;
        let items: Task[];
        try {
          const value = await fetchTasks(request.signal);
          if (active !== request) return;
          items = parseTasks(value);
        } catch (error) {
          if (active !== request) return;
          active = undefined;
          set({ isLoading: false, error: error instanceof Error ? error.message : "Load failed" });
          return;
        }
        if (active !== request) return;
        active = undefined;
        const selected = get().selectedId;
        set({ items, selectedId: items.some(item => item.id === selected) ? selected : null, isLoading: false });
      },
      select(id) {
        if (id === null || get().items.some(item => item.id === id)) set({ selectedId: id });
      },
      remove(id) {
        const previous = active;
        active = undefined;
        set(state => ({
          items: state.items.filter(item => item.id !== id),
          selectedId: state.selectedId === id ? null : state.selectedId,
          isLoading: false,
        }));
        previous?.abort();
      },
      reset() {
        const previous = active;
        active = undefined;
        set(empty());
        previous?.abort();
      },
    })),
  );
}
