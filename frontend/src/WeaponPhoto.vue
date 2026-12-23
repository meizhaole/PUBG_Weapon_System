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
      <a :href="photo.source" target="_blank" rel="noopener">PUBG Planet</a>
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

.photo-plate {
  position: relative;
  display: block;
  overflow: hidden;
  border: 1px solid #6b675a;
  background:
    radial-gradient(ellipse 90% 80% at 50% 38%, #efece0, #cfccc0 68%, #b3b0a2),
    #d8d5c9;
  clip-path: polygon(
    10px 0,
    100% 0,
    100% calc(100% - 10px),
    calc(100% - 10px) 100%,
    0 100%,
    0 10px
  );
}

/* 战术网格衬线 */
.photo-plate::before {
  position: absolute;
  inset: 0;
  background:
    repeating-linear-gradient(
      90deg,
      rgba(60, 58, 44, 0.12) 0 1px,
      transparent 1px 22px
    ),
    repeating-linear-gradient(
      0deg,
      rgba(60, 58, 44, 0.12) 0 1px,
      transparent 1px 22px
    );
  content: '';
  pointer-events: none;
}

/* 底部琥珀瞄准线 */
.photo-plate::after {
  position: absolute;
  right: 12%;
  bottom: 5px;
  left: 12%;
  height: 2px;
  background: linear-gradient(
    90deg,
    transparent,
    rgba(176, 116, 4, 0.65),
    transparent
  );
  content: '';
}

img {
  position: relative;
  display: block;
  width: 100%;
  object-fit: contain;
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
  flex: 1 1 210px;
  min-width: 0;
  max-width: 360px;
}

.weapon-photo img {
  aspect-ratio: 5 / 2;
  padding: 8px 10px;
}

.weapon-photo figcaption {
  margin-top: 7px;
}

.inventory-photo .photo-plate,
.inventory-photo-placeholder {
  border-radius: 0;
}

.inventory-photo img {
  aspect-ratio: 12 / 5;
  padding: 16px 18px;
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
  border-color: #57544a;
}

.photo-bare img {
  aspect-ratio: 12 / 5;
  padding: 4px 8px;
}
</style>
