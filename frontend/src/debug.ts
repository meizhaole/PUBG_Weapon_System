interface ApiDebugEvent {
  method: string;
  path: string;
  status: number | null;
}

const debugEventName = 'pubg:api-debug';

export function startDebugBus() {
  if (import.meta.env.DEV) {
    window.addEventListener(debugEventName, (event) => {
      const { method, path, status } = (event as CustomEvent<ApiDebugEvent>)
        .detail;
      console.debug('[PUBG API]', method, path, status ?? '请求失败');
    });
  }
}

export function emitApiDebug(detail: ApiDebugEvent) {
  if (import.meta.env.DEV) {
    window.dispatchEvent(
      new CustomEvent<ApiDebugEvent>(debugEventName, { detail }),
    );
  }
}
