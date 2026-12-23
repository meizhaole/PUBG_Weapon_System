<script setup lang="ts">
import { computed } from 'vue';
import { weaponPhotos } from './weaponPhotos';

const props = defineProps<{
  name: string;
  inventory?: boolean;
  bare?: boolean;
}>();
const photo = computed(() => weaponPhotos.get(props.name.trim().toUpperCase()));
</script>

<template>
  <figure
    v-if="photo"
    :class="[
      inventory ? 'inventory-photo' : 'weapon-photo',
      { 'photo-bare': bare },
    ]"
  >
    <span class="photo-plate">
      <img
        :src="photo.image"
        :alt="`${name} 游戏图鉴`"
        :decoding="inventory ? undefined : 'async'"
      />
    </span>
    <figcaption v-if="!bare">
      <span class="photo-source-label">图鉴来源</span>
      <a :href="photo.source" target="_blank" rel="noopener">{{
        photo.label
      }}</a>
    </figcaption>
  </figure>
  <div v-else-if="inventory" class="inventory-photo-placeholder">
    暂无参考图片
  </div>
</template>

<style scoped>
figure {
  margin: 0;
}

.photo-plate,
.inventory-photo-placeholder {
  width: 100%;
}

/* 枪械工坊展示位：深色碳纤底 + 展柜聚光灯 + 琥珀辉光 */
.photo-plate {
  position: relative;
  display: grid;
  grid-template: minmax(0, 1fr) / minmax(0, 1fr);
  overflow: hidden;
  place-items: center;
  border: 1px solid #3a4033;
  background:
    radial-gradient(
      ellipse 58% 78% at 50% 42%,
      rgba(255, 226, 168, 0.34),
      rgba(242, 169, 0, 0.1) 52%,
      transparent 72%
    ),
    linear-gradient(180deg, rgba(255, 255, 255, 0.08), transparent 45%),
    repeating-linear-gradient(
      90deg,
      rgba(190, 205, 160, 0.04) 0 1px,
      transparent 1px 26px
    ),
    repeating-linear-gradient(
      0deg,
      rgba(190, 205, 160, 0.04) 0 1px,
      transparent 1px 26px
    ),
    linear-gradient(168deg, #2e3429 0%, #181d14 58%, #10130d 100%);
  clip-path: polygon(
    10px 0,
    100% 0,
    100% calc(100% - 10px),
    calc(100% - 10px) 100%,
    0 100%,
    0 10px
  );
}

/* 底部瞄准基线 */
.photo-plate::after {
  position: absolute;
  right: 10%;
  bottom: 6px;
  left: 10%;
  height: 2px;
  background: linear-gradient(
    90deg,
    transparent,
    rgba(242, 169, 0, 0.55),
    transparent
  );
  content: '';
}

img {
  position: relative;
  display: block;
  width: 100%;
  height: 100%;
  object-fit: contain;
  filter: drop-shadow(0 10px 14px rgba(0, 0, 0, 0.65))
    drop-shadow(0 0 16px rgba(242, 169, 0, 0.22)) brightness(1.18) saturate(1.1)
    contrast(1.06);
}

figcaption {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  color: var(--muted);
  line-height: 1.5;
}

.photo-source-label {
  font: 0.58rem var(--mono);
  letter-spacing: 0.24em;
  text-transform: uppercase;
  color: var(--faint);
}

a {
  color: var(--accent-hi);
  font-size: 0.72rem;
  text-underline-offset: 2px;
}

a:hover {
  color: var(--accent);
}

.weapon-photo {
  flex: 1 1 220px;
  min-width: 0;
  max-width: 380px;
}

.weapon-photo .photo-plate {
  aspect-ratio: 2 / 1;
}

.weapon-photo img {
  padding: 12px 18px 16px;
}

.weapon-photo figcaption {
  margin-top: 7px;
}

.inventory-photo .photo-plate,
.inventory-photo-placeholder {
  border-radius: 0;
}

.inventory-photo .photo-plate {
  aspect-ratio: 12 / 5;
}

.inventory-photo img {
  padding: 14px 22px 18px;
}

.inventory-photo-placeholder {
  display: grid;
  aspect-ratio: 12 / 5;
  place-items: center;
  border: 1px dashed #4a5040;
  background: repeating-linear-gradient(
    135deg,
    #14170f 0 12px,
    #181b12 12px 13px
  );
  color: var(--muted);
  font-family: var(--mono);
  font-size: 0.8rem;
  letter-spacing: 0.12em;
}

.inventory-photo figcaption {
  padding: 6px 12px;
  border-bottom: 1px solid var(--edge);
  font-size: 0.6875rem;
}

/* 目录表格中的紧凑缩略图 */
.photo-bare .photo-plate {
  border-color: #333830;
  clip-path: polygon(
    6px 0,
    100% 0,
    100% calc(100% - 6px),
    calc(100% - 6px) 100%,
    0 100%,
    0 6px
  );
}

.photo-bare img {
  aspect-ratio: 12 / 5;
  padding: 3px 8px 6px;
}

.photo-bare .photo-plate::after {
  right: 16%;
  left: 16%;
  bottom: 3px;
}
</style>
