import { useCallback, useEffect, useRef, useState } from 'react';

type State<T> = { key: string; data: T | null; error: unknown; loading: boolean };

// Client-only example, not a cache. The key must encode every request input.
export function useQuery<T>(
  key: string,
  fetcher: (signal: AbortSignal) => Promise<T>,
  options?: { enabled?: boolean },
) {
  const enabled = options?.enabled !== false;
  const [state, setState] = useState<State<T>>({ key, data: null, error: null, loading: false });
  const context = useRef({ key, fetcher, enabled, active: false });
  const controller = useRef<AbortController | null>(null);

  useEffect(() => {
    context.current = { ...context.current, key, fetcher, enabled };
  });

  const refetch = useCallback(async (): Promise<void> => {
    const request = context.current;
    if (!request.active || !request.enabled) return;
    const previous = controller.current;
    const abort = new AbortController();
    const ownsRequest = () => controller.current === abort;
    // Publish ownership first. An abort listener can synchronously refetch.
    controller.current = abort;
    previous?.abort();
    if (!ownsRequest()) return;
    setState({ key: request.key, data: null, error: null, loading: true });
    try {
      const data = await request.fetcher(abort.signal);
      if (ownsRequest()) setState({ key: request.key, data, error: null, loading: false });
    } catch (error) {
      if (ownsRequest()) setState({ key: request.key, data: null, error, loading: false });
    } finally {
      if (ownsRequest()) controller.current = null;
    }
  }, []);

  useEffect(() => {
    context.current.active = true;
    if (enabled) void refetch();
    else setState({ key, data: null, error: null, loading: false });
    return () => {
      context.current.active = false;
      const active = controller.current;
      controller.current = null;
      active?.abort();
    };
  }, [key, enabled, refetch]);

  const visible = enabled && state.key === key;
  return {
    data: visible ? state.data : null,
    error: visible ? state.error : null,
    loading: visible ? state.loading : false,
    refetch,
  };
}
