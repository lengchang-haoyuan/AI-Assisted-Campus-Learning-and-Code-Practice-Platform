<script setup lang="ts">
defineProps<{
  value: number | string
}>()

</script>

<template>
  <span class="number-roller">{{ value }}</span>
</template>
