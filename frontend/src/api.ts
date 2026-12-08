import { emitApiDebug } from './debug';
import type {
  ApiErrorBody,
  ApiSuccess,
  AudioCharts,
  AudioFeatures,
  AudioUpload,
  FeatureRequest,
  HistoryRecord,
  Inventory,
  InventoryUpdate,
  Player,
  PlayerCreate,
  PlayerLogin,
  PredictionRequest,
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
  login: (body: PlayerLogin) =>
    request<Player>('/auth/login', jsonBody('POST', body)),
  logout: () => request<null>('/auth/logout', { method: 'POST' }),
  createPlayer: (body: PlayerCreate) =>
    request<Player>('/players', jsonBody('POST', body)),
  inventory: (playerId: string) =>
    request<Inventory>(`/players/${encodeURIComponent(playerId)}/inventory`),
  history: (playerId: string) =>
    request<HistoryRecord[]>(
      `/players/${encodeURIComponent(playerId)}/history`,
    ),
  saveInventory: (playerId: string, weaponId: number, body: InventoryUpdate) =>
    request<Inventory>(
      `/players/${encodeURIComponent(playerId)}/inventory/${weaponId}`,
      jsonBody('PUT', body),
    ),
  removeInventory: (playerId: string, weaponId: number) =>
    request<Inventory>(
      `/players/${encodeURIComponent(playerId)}/inventory/${weaponId}`,
      { method: 'DELETE' },
    ),
  mockPrediction: () =>
    request<PredictionResponse>('/predictions/mock', { method: 'POST' }),
  prediction: (body: PredictionRequest) =>
    request<PredictionResponse>('/predictions', jsonBody('POST', body)),
  features: (audioId: string, body: FeatureRequest) =>
    request<AudioFeatures>(
      `/audio/${encodeURIComponent(audioId)}/features`,
      jsonBody('POST', body),
    ),
  charts: (audioId: string) =>
    request<AudioCharts>(`/audio/${encodeURIComponent(audioId)}/charts`),
  upload(file: File) {
    const form = new FormData();
    form.append('file', file);
    return request<AudioUpload>('/audio', { method: 'POST', body: form });
  },
};
