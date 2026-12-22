<script setup lang="ts">
import { ElAlert } from 'element-plus';
import 'element-plus/es/components/alert/style/css';

withDefaults(
  defineProps<{ title: string; type?: 'error' | 'warning' | 'success' }>(),
  {
    type: 'error',
  },
);
</script>

<template>
  <ElAlert
    v-if="title"
    :title="title"
    :type="type"
    :closable="false"
    show-icon
  />
</template>
