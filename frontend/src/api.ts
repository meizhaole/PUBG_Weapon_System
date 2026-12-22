import { emitApiDebug } from './debug';
import type {
  ApiErrorBody,
  ApiSuccess,
  AudioCharts,
  AudioFeatures,
  AudioUpload,
  FeatureSet,
  HistoryRecord,
  Inventory,
  Player,
  PredictionResponse,
  SystemStatus,
  Weapon,
  WeaponCreate,
  WeaponPatch,
  WeaponSortOptions,
} from './types';

const apiBase = '/api/v2';

export class ApiError extends Error {
  readonly status: number;

  readonly code?: string;

  constructor(status: number, message: string, code?: string) {
    super(`HTTP ${status} · ${message}`);
    this.status = status;
    this.code = code;
  }
}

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
  const error = payload && 'error' in payload ? payload.error : null;
  throw new ApiError(
    response.status,
    error?.message ?? 'API 未返回预期的数据。',
    error?.code,
  );
}

function jsonBody(method: 'POST' | 'PUT' | 'PATCH', body: object): RequestInit {
  return {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  };
}

const playerPath = (playerId: string) =>
  `/players/${encodeURIComponent(playerId)}`;

export const api = {
  status: () => request<SystemStatus>('/status'),
  weapons({ sort_by: sortBy, descending }: WeaponSortOptions = {}) {
    const params = new URLSearchParams();
    if (sortBy !== undefined) params.set('sort_by', sortBy);
    if (descending !== undefined) params.set('descending', String(descending));
    return request<Weapon[]>(params.size ? `/weapons?${params}` : '/weapons');
  },
  createWeapon: (body: WeaponCreate) =>
    request<Weapon>('/weapons', jsonBody('POST', body)),
  updateWeapon: (weaponId: number, body: WeaponPatch) =>
    request<Weapon>(`/weapons/${weaponId}`, jsonBody('PATCH', body)),
  deleteWeapon: (weaponId: number) =>
    request<null>(`/weapons/${weaponId}`, { method: 'DELETE' }),
  currentPlayer: () => request<Player>('/auth/me'),
  login: (playerId: string, password: string) =>
    request<Player>(
      '/auth/login',
      jsonBody('POST', { player_id: playerId, password }),
    ),
  logout: () => request<null>('/auth/logout', { method: 'POST' }),
  createPlayer: (nickname: string, password: string) =>
    request<Player>('/players', jsonBody('POST', { nickname, password })),
  inventory: (playerId: string) =>
    request<Inventory>(`${playerPath(playerId)}/inventory`),
  history: (playerId: string) =>
    request<HistoryRecord[]>(`${playerPath(playerId)}/history`),
  saveInventory: (playerId: string, weaponId: number, ammo: number) =>
    request<Inventory>(
      `${playerPath(playerId)}/inventory/${weaponId}`,
      jsonBody('PUT', { ammo }),
    ),
  removeInventory: (playerId: string, weaponId: number) =>
    request<Inventory>(`${playerPath(playerId)}/inventory/${weaponId}`, {
      method: 'DELETE',
    }),
  mockPrediction: () =>
    request<PredictionResponse>('/predictions/mock', { method: 'POST' }),
  prediction: (audioId: string) =>
    request<PredictionResponse>(
      '/predictions',
      jsonBody('POST', { audio_id: audioId }),
    ),
  features: (audioId: string, featureSet?: FeatureSet) =>
    request<AudioFeatures>(
      `/audio/${encodeURIComponent(audioId)}/features`,
      jsonBody('POST', { feature_set: featureSet }),
    ),
  charts: (audioId: string) =>
    request<AudioCharts>(`/audio/${encodeURIComponent(audioId)}/charts`),
  upload(file: File) {
    const form = new FormData();
    form.append('file', file);
    return request<AudioUpload>('/audio', { method: 'POST', body: form });
  },
};
