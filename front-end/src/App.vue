<script setup>
import { ref } from 'vue'
import Main from './components/Main.vue'
import Login from './components/Login.vue'

const authed = ref(!!localStorage.getItem('token'))
</script>

<template>
  <Login v-if="!authed" @success="authed = true" />
  <Main v-else />
</template>
