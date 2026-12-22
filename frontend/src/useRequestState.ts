import { shallowReactive } from 'vue';

export type RequestState<T> = ReturnType<typeof useRequestState<T>>;

export function useRequestState<T>({
  preserveData = false,
  fallbackError = '请求失败。',
} = {}) {
  const state = shallowReactive({
    data: null as T | null,
    error: '',
    loading: false,
    reset,
    run,
  });
  let requestId = 0;

  function reset() {
    requestId += 1;
    state.data = null;
    state.error = '';
    state.loading = false;
  }

  async function run(action: () => Promise<T>, isCurrent = () => true) {
    if (!isCurrent()) return;
    const id = ++requestId;
    const canUpdate = () => id === requestId && isCurrent();
    if (!preserveData) state.data = null;
    state.error = '';
    state.loading = true;
    try {
      const data = await action();
      if (canUpdate()) state.data = data;
    } catch (cause) {
      if (canUpdate()) {
        state.error = cause instanceof Error ? cause.message : fallbackError;
      }
    } finally {
      if (canUpdate()) state.loading = false;
    }
  }

  return state;
}
