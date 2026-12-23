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

import awm from './assets/weapons/awm.webp';
import dbs from './assets/weapons/dbs.webp';
import g36c from './assets/weapons/g36c.webp';
import k2 from './assets/weapons/k2.webp';
import m24 from './assets/weapons/m24.webp';
import mk14 from './assets/weapons/mk14.webp';
import p18c from './assets/weapons/p18c.webp';
import p90 from './assets/weapons/p90.webp';
import p92 from './assets/weapons/p92.webp';
import qbz95 from './assets/weapons/qbz95.webp';
import r1895 from './assets/weapons/r1895.webp';
import s12k from './assets/weapons/s12k.webp';
import sks from './assets/weapons/sks.webp';
import slr from './assets/weapons/slr.webp';
import berylM762 from './assets/weapons/beryl_m762.webp';
import vss from './assets/weapons/vss.webp';
import p1911 from './assets/weapons/p1911.png';
import qbu from './assets/weapons/qbu.png';
import r45 from './assets/weapons/r45.png';

// 图鉴仅用于课堂演示。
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
  ['AWM', { image: awm, ...officialSource }],
  ['DBS', { image: dbs, ...officialSource }],
  ['G36C', { image: g36c, ...officialSource }],
  ['K2', { image: k2, ...officialSource }],
  ['M24', { image: m24, ...officialSource }],
  ['MK14', { image: mk14, ...officialSource }],
  ['P18C', { image: p18c, ...officialSource }],
  ['P90', { image: p90, ...officialSource }],
  ['P92', { image: p92, ...officialSource }],
  ['QBZ', { image: qbz95, ...officialSource }],
  ['R1895', { image: r1895, ...officialSource }],
  ['S12K', { image: s12k, ...officialSource }],
  ['SKS', { image: sks, ...officialSource }],
  ['SLR', { image: slr, ...officialSource }],
  ['BERYL M762', { image: berylM762, ...officialSource }],
  ['VSS', { image: vss, ...officialSource }],
  ['P1911', { image: p1911, ...communitySource }],
  ['QBU', { image: qbu, ...communitySource }],
  ['R45', { image: r45, ...communitySource }],
]);
