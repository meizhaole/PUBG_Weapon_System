export interface ApiSuccess<T> {
  data: T;
}

export interface FieldError {
  location: (string | number)[];
  message: string;
  type: string;
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details?: FieldError[];
  };
}

export type Capability =
  | 'upload'
  | 'mock_prediction'
  | 'prediction'
  | 'audio_features'
  | 'audio_charts'
  | 'weapon_catalog'
  | 'weapon_management'
  | 'players'
  | 'inventory'
  | 'history';

export interface SystemStatus {
  api_version: '2.0';
  capabilities: Record<Capability, 'available' | 'pending'>;
}

export interface AudioUpload {
  audio_id: string;
  filename: string;
  size_bytes: number;
}

export interface PredictionRequest {
  audio_id: string;
}

export interface PredictionResult {
  ok: boolean;
  label: string | null;
  confidence: number | null;
  model_name: string | null;
  error: string | null;
}

export interface PredictionResponse {
  prediction: PredictionResult;
  weapon: Weapon | null;
}

export type FeatureSet = 'basic' | 'basic_mfcc';

export interface FeatureRequest {
  feature_set?: FeatureSet;
}

export interface AudioFeatures {
  feature_set: FeatureSet;
  features: Record<string, number>;
}

export type AudioPoint = [number, number];

export interface AudioCharts {
  waveform: AudioPoint[];
  spectrum: AudioPoint[];
}

export interface Weapon {
  weapon_id: number;
  weapon_name: string;
  damage: number | null;
  category: string | null;
  fire_rate: number | null;
}

export type WeaponPatch = Partial<Omit<Weapon, 'weapon_id'>>;

export type WeaponCreate = Pick<Weapon, 'weapon_id' | 'weapon_name'> &
  WeaponPatch;

export type WeaponSortField =
  'weapon_id' | 'weapon_name' | 'damage' | 'fire_rate';

export interface WeaponSortOptions {
  sort_by?: WeaponSortField;
  descending?: boolean;
}

export type Inventory = Record<string, number>;

export interface InventoryUpdate {
  ammo: number;
}

export interface PlayerCreate {
  nickname: string;
  password: string;
}

export interface PlayerLogin {
  player_id: string;
  password: string;
}

export interface Player {
  player_id: string;
  nickname: string;
  inventory: Inventory;
}

export interface HistoryRecord {
  history_id: number;
  player_id: string;
  audio_file: string;
  dataset_label: string;
  weapon_id: number | null;
  recognized_at: string;
}
