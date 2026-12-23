<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';

/**
 * 奶龙桌宠 —— 透明精灵图（8 列 × 9 行，每格 192×208）
 * 素材来自 GitHub 同人仓库 lizaixi01/nailong-codex-pet（v1 网页兼容版），
 * 角色形象权利归原作者所有，仅作课堂演示的非商业互动装饰。
 */

type PetState = 'idle' | 'wave' | 'jump' | 'laugh';

const PET_W = 144;
const PET_H = 156;
const STORAGE_KEY = 'nailong-pet-pos';

const lines = [
  '奶龙出击！',
  '大吉大利，晚上吃鸡！',
  '听到枪声了吗？',
  'M416 已就位！',
  '摸摸头，继续肝～',
  '别卷啦，喝口水吧',
  '落地成盒也不怕！',
  '今天也要元气满满！',
];

const reactions: PetState[] = ['wave', 'jump', 'laugh'];

const state = ref<PetState>('idle');
const animSeq = ref(0);
const bubble = ref('');
const nearTop = ref(false);
const dragging = ref(false);
const pos = ref<{ x: number; y: number } | null>(null);
const petEl = ref<HTMLDivElement>();

let greetingTimer = 0;
let chatTimer = 0;
let bubbleTimer = 0;
let moved = false;
let reactionIndex = 0;
let dragStart = { x: 0, y: 0, left: 0, top: 0 };

const petStyle = computed(() =>
  pos.value ? { left: `${pos.value.x}px`, top: `${pos.value.y}px` } : {},
);

function clampToViewport(x: number, y: number) {
  return {
    x: Math.min(Math.max(0, x), window.innerWidth - PET_W),
    y: Math.min(Math.max(0, y), window.innerHeight - PET_H),
  };
}

function showBubble(text: string) {
  bubble.value = text;
  window.clearTimeout(bubbleTimer);
  bubbleTimer = window.setTimeout(() => (bubble.value = ''), 1900);
}

function react(force?: PetState, line?: string) {
  state.value = force ?? reactions[reactionIndex++ % reactions.length];
  animSeq.value += 1;
  showBubble(line ?? lines[Math.floor(Math.random() * lines.length)]);
}

function onAnimEnd() {
  if (state.value !== 'idle') state.value = 'idle';
}

function onPointerDown(event: PointerEvent) {
  if (event.button !== 0 || !petEl.value) return;
  petEl.value.setPointerCapture(event.pointerId);
  const rect = petEl.value.getBoundingClientRect();
  dragStart = {
    x: event.clientX,
    y: event.clientY,
    left: rect.left,
    top: rect.top,
  };
  dragging.value = true;
  moved = false;
}

function onPointerMove(event: PointerEvent) {
  if (!dragging.value) return;
  const dx = event.clientX - dragStart.x;
  const dy = event.clientY - dragStart.y;
  if (!moved && Math.hypot(dx, dy) > 6) moved = true;
  if (moved) {
    pos.value = clampToViewport(dragStart.left + dx, dragStart.top + dy);
    nearTop.value = pos.value.y < 130;
  }
}

function onPointerUp() {
  if (!dragging.value) return;
  dragging.value = false;
  if (!moved) {
    react();
    return;
  }
  if (pos.value) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(pos.value));
    } catch {
      /* 私密模式下忽略写入失败 */
    }
  }
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault();
    react();
  }
}

function onResize() {
  if (pos.value) pos.value = clampToViewport(pos.value.x, pos.value.y);
}

onMounted(() => {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved) {
      const parsed = JSON.parse(saved) as { x: number; y: number };
      if (Number.isFinite(parsed.x) && Number.isFinite(parsed.y)) {
        pos.value = clampToViewport(parsed.x, parsed.y);
        nearTop.value = pos.value.y < 130;
      }
    }
  } catch {
    /* 无本地存储时使用默认右下角 */
  }
  window.addEventListener('resize', onResize);
  chatTimer = window.setInterval(() => {
    if (!document.hidden && !dragging.value && !bubble.value) react();
  }, 15000);
  greetingTimer = window.setTimeout(
    () => react('wave', '奶龙来啦，大吉大利！'),
    900,
  );
});

onBeforeUnmount(() => {
  window.clearTimeout(greetingTimer);
  window.clearInterval(chatTimer);
  window.clearTimeout(bubbleTimer);
  window.removeEventListener('resize', onResize);
});
</script>

<template>
  <div
    ref="petEl"
    class="nailong-pet"
    :class="{ 'is-dragging': dragging }"
    :style="petStyle"
    role="button"
    tabindex="0"
    aria-label="奶龙桌宠，点击或按回车互动，可拖拽移动"
    @pointerdown="onPointerDown"
    @pointermove="onPointerMove"
    @pointerup="onPointerUp"
    @pointercancel="onPointerUp"
    @keydown="onKeydown"
  >
    <p
      v-if="bubble"
      class="pet-bubble"
      :class="{ 'bubble-below': nearTop }"
      role="status"
    >
      {{ bubble }}
    </p>
    <div
      :key="`${state}-${animSeq}`"
      class="pet-sprite"
      :class="`is-${state}`"
      aria-hidden="true"
      @animationend="onAnimEnd"
    ></div>
  </div>
</template>

<style scoped>
.nailong-pet {
  position: fixed;
  right: 26px;
  bottom: 18px;
  z-index: 60;
  width: 144px;
  height: 156px;
  cursor: grab;
  touch-action: none;
  user-select: none;
  -webkit-user-select: none;
}

.nailong-pet.is-dragging {
  cursor: grabbing;
}

/* 落地阴影 */
.nailong-pet::after {
  position: absolute;
  right: 14%;
  bottom: -5px;
  left: 14%;
  z-index: -1;
  height: 11px;
  background: radial-gradient(ellipse, rgba(0, 0, 0, 0.42), transparent 70%);
  content: '';
}

.pet-sprite {
  width: 144px;
  height: 156px;
  background-image: url('./assets/pet/nailong.webp');
  background-size: 1152px 1404px;
  background-repeat: no-repeat;
  filter: drop-shadow(0 6px 10px rgba(0, 0, 0, 0.45));
  transition: transform 160ms ease;
}

.nailong-pet:hover .pet-sprite {
  transform: scale(1.06);
}

.nailong-pet:active .pet-sprite {
  transform: scale(0.97);
}

/* 精灵动画：行号 × 156px，steps 按帧数推进 */
.is-idle {
  animation: pet-idle 0.84s steps(6) infinite;
}

@keyframes pet-idle {
  from {
    background-position: 0 0;
  }

  to {
    background-position: -864px 0;
  }
}

.is-wave {
  animation: pet-wave 0.52s steps(4) 1;
}

@keyframes pet-wave {
  from {
    background-position: 0 -468px;
  }

  to {
    background-position: -576px -468px;
  }
}

.is-jump {
  animation: pet-jump 0.6s steps(5) 1;
}

@keyframes pet-jump {
  from {
    background-position: 0 -624px;
  }

  to {
    background-position: -720px -624px;
  }
}

.is-laugh {
  animation: pet-laugh 0.84s steps(6) 1;
}

@keyframes pet-laugh {
  from {
    background-position: 0 -1248px;
  }

  to {
    background-position: -864px -1248px;
  }
}

.pet-bubble {
  position: absolute;
  bottom: calc(100% + 10px);
  left: 50%;
  width: max-content;
  max-width: 200px;
  margin: 0;
  padding: 7px 12px;
  border: 1px solid var(--accent-lo);
  border-left: 3px solid var(--accent);
  background: rgba(13, 16, 12, 0.94);
  box-shadow: 0 10px 26px rgba(0, 0, 0, 0.5);
  color: var(--ink);
  font: 600 0.72rem var(--ui);
  letter-spacing: 0.06em;
  white-space: nowrap;
  pointer-events: none;
  transform: translateX(-50%);
  animation: bubble-pop 180ms cubic-bezier(0.2, 0.9, 0.3, 1.4) both;
}

.pet-bubble::after {
  position: absolute;
  top: 100%;
  left: 50%;
  width: 8px;
  height: 8px;
  border-right: 1px solid var(--accent-lo);
  border-bottom: 1px solid var(--accent-lo);
  background: rgba(13, 16, 12, 0.94);
  content: '';
  transform: translate(-50%, -5px) rotate(45deg);
}

.pet-bubble.bubble-below {
  top: calc(100% + 10px);
  bottom: auto;
}

.pet-bubble.bubble-below::after {
  top: auto;
  bottom: 100%;
  border: 0;
  border-top: 1px solid var(--accent-lo);
  border-left: 1px solid var(--accent-lo);
  transform: translate(-50%, 5px) rotate(45deg);
}

@keyframes bubble-pop {
  from {
    opacity: 0;
    transform: translateX(-50%) translateY(6px) scale(0.9);
  }

  to {
    opacity: 1;
    transform: translateX(-50%) translateY(0) scale(1);
  }
}

@media (max-width: 570px) {
  .nailong-pet {
    right: 14px;
    bottom: 12px;
    transform: scale(0.82);
    transform-origin: bottom right;
  }
}

@media (prefers-reduced-motion: reduce) {
  .pet-sprite,
  .pet-bubble {
    animation: none;
  }

  .pet-sprite {
    transition: none;
  }
}
</style>
