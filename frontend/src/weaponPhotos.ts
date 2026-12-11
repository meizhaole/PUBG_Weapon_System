import m249 from './assets/weapons/m249.webp';
import m416 from './assets/weapons/m416.webp';
import m16a4 from './assets/weapons/m16a4.webp';
import aug from './assets/weapons/aug.webp';
import akm from './assets/weapons/akm.webp';
import kar98k from './assets/weapons/kar98k.webp';

const weaponWiki = 'https://pubgplanet.com/zh-cn/wiki/weapons';

export const weaponPhotos = new Map([
  ['M249', { image: m249, source: `${weaponWiki}/m249` }],
  ['M416', { image: m416, source: `${weaponWiki}/m416` }],
  ['M16A4', { image: m16a4, source: `${weaponWiki}/m16a4` }],
  ['AUG', { image: aug, source: `${weaponWiki}/aug-a3` }],
  ['AKM', { image: akm, source: `${weaponWiki}/akm` }],
  ['98K', { image: kar98k, source: `${weaponWiki}/kar98k` }],
]);
