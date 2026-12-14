<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { captchaApi, sendSmsApi, smsLoginApi } from '../api/auth.js'

const emit = defineEmits(['success'])

const phone = ref('')
const captchaCode = ref('')
const smsCode = ref('')
const captchaId = ref('')
const captchaImage = ref('')
const agreed = ref(false)
const loading = ref(false)
const sending = ref(false)
const countdown = ref(0)
let timer = null

const phoneValid = computed(() => /^1[3-9]\d{9}$/.test(phone.value.trim()))

async function loadCaptcha() {
  try {
    const data = await captchaApi()
    captchaId.value = data.captchaId
    captchaImage.value = data.image
    captchaCode.value = ''
  } catch (e) {
    // 拦截器已提示
  }
}

function startCountdown(seconds = 60) {
  countdown.value = seconds
  clearInterval(timer)
  timer = setInterval(() => {
    countdown.value -= 1
    if (countdown.value <= 0) clearInterval(timer)
  }, 1000)
}

async function sendSms() {
  if (sending.value || countdown.value > 0) return
  if (!phoneValid.value) {
    ElMessage.warning('请输入正确的手机号')
    return
  }
  if (!captchaCode.value.trim()) {
    ElMessage.warning('请输入图形验证码')
    return
  }
  if (!agreed.value) {
    ElMessage.warning('请先阅读并同意用户协议和隐私政策')
    return
  }

  sending.value = true
  try {
    await sendSmsApi({
      phone: phone.value.trim(),
      captchaId: captchaId.value,
      captchaCode: captchaCode.value.trim(),
    })
    ElMessage.success('验证码已发送')
    startCountdown(60)
  } catch (e) {
    // 验证码发送失败，强制换一张
    await loadCaptcha()
  } finally {
    sending.value = false
  }
}

async function submit() {
  if (!phoneValid.value) {
    ElMessage.warning('请输入正确的手机号')
    return
  }
  if (!/^\d{6}$/.test(smsCode.value.trim())) {
    ElMessage.warning('请输入 6 位短信验证码')
    return
  }
  if (!agreed.value) {
    ElMessage.warning('请先阅读并同意用户协议和隐私政策')
    return
  }

  loading.value = true
  try {
    const data = await smsLoginApi({
      phone: phone.value.trim(),
      code: smsCode.value.trim(),
    })
    localStorage.setItem('token', data.token)
    emit('success')
  } catch (e) {
    // 拦截器已提示
  } finally {
    loading.value = false
  }
}

onMounted(loadCaptcha)
onUnmounted(() => clearInterval(timer))
</script>

<template>
  <div class="min-h-screen flex items-center justify-center bg-slate-50 px-4">
    <div class="w-full max-w-sm bg-white border border-slate-200 rounded-2xl p-8 shadow-sm">
      <h1 class="text-xl font-semibold text-slate-800 text-center mb-1">
        医疗知识图谱问答助手
      </h1>
      <p class="text-xs text-slate-400 text-center mb-6">
        手机号验证码登录，未注册手机号将自动创建账号
      </p>

      <div class="space-y-3">
        <el-input
          v-model="phone"
          maxlength="11"
          placeholder="手机号"
          size="large"
        />

        <div class="flex gap-2 items-center">
          <el-input
            v-model="captchaCode"
            maxlength="4"
            placeholder="图形验证码"
            size="large"
            class="flex-1"
          />
          <img
            v-if="captchaImage"
            :src="captchaImage"
            alt="图形验证码"
            class="h-10 w-28 shrink-0 rounded border border-slate-200 cursor-pointer"
            title="点击刷新"
            @click="loadCaptcha"
          />
          <div v-else class="h-10 w-28 shrink-0 rounded bg-slate-100" />
        </div>

        <div class="flex gap-2 items-center">
          <el-input
            v-model="smsCode"
            maxlength="6"
            placeholder="短信验证码"
            size="large"
            class="flex-1"
            @keyup.enter="submit"
          />
          <el-button
            size="large"
            class="shrink-0"
            :disabled="sending || countdown > 0 || !phoneValid"
            @click="sendSms"
          >
            {{ countdown > 0 ? `${countdown}s 后重发` : '获取验证码' }}
          </el-button>
        </div>
      </div>

      <div class="mt-4 flex items-start gap-2 text-xs text-slate-500">
        <el-checkbox v-model="agreed" size="small" />
        <span class="leading-5">
          我已阅读并同意
          <span class="text-blue-600 cursor-pointer">《用户协议》</span>
          和
          <span class="text-blue-600 cursor-pointer">《隐私政策》</span>
        </span>
      </div>

      <el-button
        type="primary"
        size="large"
        class="w-full mt-5"
        :loading="loading"
        @click="submit"
      >
        登录 / 注册
      </el-button>

      <p class="mt-4 text-center text-xs text-slate-400">
        测试环境短信验证码固定为 123456
      </p>
    </div>
  </div>
</template>
