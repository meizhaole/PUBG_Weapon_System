<script setup lang="ts">
import { computed } from 'vue';
import { weaponPhotos } from './weaponPhotos';

const props = defineProps<{ name: string; inventory?: boolean }>();
const photo = computed(() => weaponPhotos.get(props.name.trim().toUpperCase()));
</script>

<template>
  <figure v-if="photo" :class="inventory ? 'inventory-photo' : 'weapon-photo'">
    <img
      :src="photo.image"
      :alt="`${name} 游戏图鉴`"
      :decoding="inventory ? undefined : 'async'"
    />
    <figcaption>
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

img,
.inventory-photo-placeholder {
  width: 100%;
}

img {
  display: block;
  object-fit: contain;
}

figcaption {
  color: var(--muted);
  line-height: 1.5;
}

a {
  color: var(--accent-hover);
  text-underline-offset: 2px;
}

.weapon-photo {
  flex: 1 1 200px;
  min-width: 0;
  max-width: 345px;
}

.weapon-photo img {
  aspect-ratio: 5 / 2;
  padding: 6px;
  background: #fcfcfa;
  border-radius: 3px;
}

.weapon-photo figcaption {
  margin-top: 6px;
  font-size: 0.75rem;
}

.inventory-photo img,
.inventory-photo-placeholder {
  aspect-ratio: 12 / 5;
  border-radius: 2px 2px 0 0;
}

.inventory-photo img {
  padding: 14px;
  background:
    repeating-linear-gradient(90deg, #55544013 0 1px, transparent 1px 24px),
    repeating-linear-gradient(0deg, #55544013 0 1px, transparent 1px 24px),
    radial-gradient(ellipse, #edece1, #bdbdaf);
}

.inventory-photo-placeholder {
  display: grid;
  place-items: center;
  background: repeating-linear-gradient(
    135deg,
    #20231b 0 12px,
    #24271e 12px 13px
  );
  color: var(--muted);
  font-size: 0.875rem;
}

.inventory-photo figcaption {
  padding: 5px 12px;
  border-bottom: 1px solid var(--edge);
  font-size: 0.6875rem;
}
</style>
