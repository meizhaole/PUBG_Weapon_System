import { emitApiDebug } from './debug';
import type {
  ApiErrorBody,
  ApiSuccess,
  AudioCharts,
  AudioFeatures,
  AudioUpload,
  FeatureRequest,
  PredictionRequest,
  PredictionResponse,
  SystemStatus,
  Weapon,
} from './types';

const apiBase = '/api/v2';

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const method = options.method ?? 'GET';
  let response: Response;
  try {
    response = await fetch(`${apiBase}${path}`, options);
  } catch {
    emitApiDebug({ method, path, status: null });
    throw new Error('无法连接 API，请检查后端是否正在运行。');
  }
  emitApiDebug({ method, path, status: response.status });
  const payload = (await response.json().catch(() => null)) as
    ApiSuccess<T> | ApiErrorBody | null;
  if (response.ok && payload && 'data' in payload) {
    return payload.data;
  }
  const message =
    payload && 'error' in payload
      ? payload.error.message
      : 'API 未返回预期的数据。';
  throw new Error(`HTTP ${response.status} · ${message}`);
}

function postJson(body: PredictionRequest | FeatureRequest): RequestInit {
  return {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  };
}

export const api = {
  status: () => request<SystemStatus>('/status'),
  weapons: () => request<Weapon[]>('/weapons'),
  mockPrediction: () =>
    request<PredictionResponse>('/predictions/mock', { method: 'POST' }),
  prediction: (body: PredictionRequest) =>
    request<PredictionResponse>('/predictions', postJson(body)),
  features: (audioId: string, body: FeatureRequest) =>
    request<AudioFeatures>(
      `/audio/${encodeURIComponent(audioId)}/features`,
      postJson(body),
    ),
  charts: (audioId: string) =>
    request<AudioCharts>(`/audio/${encodeURIComponent(audioId)}/charts`),
  upload(file: File) {
    const form = new FormData();
    form.append('file', file);
    return request<AudioUpload>('/audio', { method: 'POST', body: form });
  },
};
