<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { loginApi, registerApi } from '../api/auth.js'

const emit = defineEmits(['success'])
const mode = ref('login')
const loading = ref(false)
const form = ref({ username: '', password: '', nickname: '' })

async function submit() {
  if (!form.value.username || !form.value.password) {
    ElMessage.warning('请填写用户名和密码')
    return
  }
  loading.value = true
  try {
    if (mode.value === 'register') {
      await registerApi({ ...form.value })
      ElMessage.success('注册成功，请登录')
      mode.value = 'login'
      return
    }
    const data = await loginApi({
      username: form.value.username,
      password: form.value.password,
    })
    localStorage.setItem('token', data.token)
    emit('success')
  } catch (e) {
    // 响应拦截器已经弹过错误提示
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="min-h-screen flex items-center justify-center bg-slate-50 px-4">
    <div class="w-full max-w-sm bg-white border border-slate-200 rounded-2xl p-8 shadow-sm">
      <h1 class="text-xl font-semibold text-slate-800 text-center mb-1">
        医疗知识图谱问答助手
      </h1>
      <p class="text-xs text-slate-400 text-center mb-6">
        {{ mode === 'login' ? '登录后开始对话' : '注册一个新账号' }}
      </p>

      <div class="space-y-3">
        <el-input v-model="form.username" placeholder="用户名" size="large" />
        <el-input
          v-model="form.password"
          type="password"
          placeholder="密码"
          size="large"
          show-password
          @keyup.enter="submit"
        />
        <el-input
          v-if="mode === 'register'"
          v-model="form.nickname"
          placeholder="昵称（可选）"
          size="large"
        />
      </div>

      <el-button
        type="primary"
        size="large"
        class="w-full mt-5"
        :loading="loading"
        @click="submit"
      >
        {{ mode === 'login' ? '登录' : '注册' }}
      </el-button>

      <div class="mt-4 text-center text-sm text-slate-500">
        <template v-if="mode === 'login'">
          还没有账号？
          <el-button link type="primary" @click="mode = 'register'">去注册</el-button>
        </template>
        <template v-else>
          已有账号？
          <el-button link type="primary" @click="mode = 'login'">去登录</el-button>
        </template>
      </div>
    </div>
  </div>
</template>
