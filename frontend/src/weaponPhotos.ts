import akm from './assets/weapons/akm.webp';
import aug from './assets/weapons/aug.webp';
import deagle from './assets/weapons/deagle.webp';
import dp28 from './assets/weapons/dp28.webp';
import groza from './assets/weapons/groza.webp';
import kar98k from './assets/weapons/kar98k.webp';
import m16a4 from './assets/weapons/m16a4.webp';
import m249 from './assets/weapons/m249.webp';
import m416 from './assets/weapons/m416.webp';
import microUzi from './assets/weapons/micro-uzi.webp';
import mini14 from './assets/weapons/mini14.webp';
import pp19Bizon from './assets/weapons/pp19-bizon.webp';
import s1897 from './assets/weapons/s1897.webp';
import scarL from './assets/weapons/scar-l.webp';
import tommyGun from './assets/weapons/tommy-gun.webp';
import ump45 from './assets/weapons/ump45.webp';
import vector from './assets/weapons/vector.webp';
import win94 from './assets/weapons/win94.webp';

// 14 张官方渲染图来自 PUBG 官网武器页，4 张（AUG / PP-19 Bizon / Tommy Gun /
// Micro UZI）来自 GitHub 社区仓库 pubgapi/v2，仅用于课堂演示。
const officialSource = {
  source: 'https://pubg.com/en/game-info/weapons',
  label: 'PUBG 官方',
};
const communitySource = {
  source: 'https://github.com/pubgapi/v2',
  label: 'pubgapi/v2',
};

export const weaponPhotos = new Map([
  ['M249', { image: m249, ...officialSource }],
  ['M416', { image: m416, ...officialSource }],
  ['M16A4', { image: m16a4, ...officialSource }],
  ['AUG', { image: aug, ...communitySource }],
  ['AKM', { image: akm, ...officialSource }],
  ['98K', { image: kar98k, ...officialSource }],
  ['DP-28', { image: dp28, ...officialSource }],
  ['GROZA', { image: groza, ...officialSource }],
  ['MINI14', { image: mini14, ...officialSource }],
  ['PP-19 BIZON', { image: pp19Bizon, ...communitySource }],
  ['S1897', { image: s1897, ...officialSource }],
  ['SCAR-L', { image: scarL, ...officialSource }],
  ['TOMMY GUN', { image: tommyGun, ...communitySource }],
  ['UMP45', { image: ump45, ...officialSource }],
  ['MICRO UZI', { image: microUzi, ...communitySource }],
  ['VECTOR', { image: vector, ...officialSource }],
  ['WIN94', { image: win94, ...officialSource }],
  ['DEAGLE', { image: deagle, ...officialSource }],
]);
