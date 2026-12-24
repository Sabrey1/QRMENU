<script setup>
import { defineAsyncComponent } from 'vue'
import { isLandingHost } from '../services/hosts'

const Landing = defineAsyncComponent(() => import('../landing/Landing.vue'))
const Home = defineAsyncComponent(() => import('./Home/home.vue'))
</script>

<template>
  <Landing v-if="isLandingHost" />
  <Home v-else />
</template>
