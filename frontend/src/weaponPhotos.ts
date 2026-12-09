import m249 from './assets/weapons/m249.webp';
import m416 from './assets/weapons/m416.webp';
import m16a4 from './assets/weapons/m16a4.webp';
import aug from './assets/weapons/aug.webp';
import akm from './assets/weapons/akm.webp';
import kar98k from './assets/weapons/kar98k.webp';

interface WeaponPhoto {
  image: string;
  source: string;
  credit: string;
  license: string;
  licenseUrl?: string;
  reference?: string;
  changes?: string;
}

export const weaponPhotos = new Map<string, WeaponPhoto>([
  [
    'M249',
    {
      image: m249,
      source:
        'https://commons.wikimedia.org/wiki/File:M249_Automatic_Rifle.jpg',
      credit: 'U.S. Air Force',
      license: '美国公有领域',
    },
  ],
  [
    'M416',
    {
      image: m416,
      source: 'https://commons.wikimedia.org/wiki/File:HK416N.png',
      credit: 'Dybdal',
      license: 'CC BY-SA 2.0',
      licenseUrl: 'https://creativecommons.org/licenses/by-sa/2.0/',
      reference: 'HK416N 原型参考',
      changes: '已缩放并转为 WebP',
    },
  ],
  [
    'M16A4',
    {
      image: m16a4,
      source: 'https://commons.wikimedia.org/wiki/File:PEO_M16A4_Rifle.jpg',
      credit: 'PEO Soldier',
      license: '美国公有领域',
    },
  ],
  [
    'AUG',
    {
      image: aug,
      source: 'https://commons.wikimedia.org/wiki/File:Steyr-AUG-A3-SF.webp',
      credit: 'Alexdelarge15',
      license: 'CC BY-SA 4.0',
      licenseUrl: 'https://creativecommons.org/licenses/by-sa/4.0/',
      reference: 'Steyr AUG A3 SF 实物参考',
    },
  ],
  [
    'AKM',
    {
      image: akm,
      source:
        'https://commons.wikimedia.org/wiki/File:AKM_automatkarbin_-_7%2C62x39mm.jpg',
      credit: 'Armémuseum',
      license: '公有领域',
    },
  ],
  [
    '98K',
    {
      image: kar98k,
      source: 'https://commons.wikimedia.org/wiki/File:En-Kar98k_rifle.jpeg',
      credit: 'Ditch68',
      license: '公有领域',
    },
  ],
]);
