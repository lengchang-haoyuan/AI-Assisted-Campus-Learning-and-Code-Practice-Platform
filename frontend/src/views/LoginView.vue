<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElInput } from 'element-plus'
import 'element-plus/theme-chalk/el-input.css'
import 'element-plus/theme-chalk/el-icon.css'

import desk from '@/assets/campus-studio/research.webp'
import brandMark from '@/assets/campus-studio/brand-mark.png'
import '@/styles/campus-studio.css'
import { getApiErrorMessage } from '@/api/errors'
import SliderCaptcha from '@/components/SliderCaptcha.vue'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const form = reactive({ identifier: '', password: '' })
const errorMessage = ref<string | null>(null)
const fieldErrors = ref<Record<string, string>>({})
const successMessage = ref<string | null>(null)
const sliderToken = ref<string | null>(null)
const showPassword = ref(false)
const captcha = ref<InstanceType<typeof SliderCaptcha> | null>(null)
const formSurface = ref<HTMLElement | null>(null)
const enteringWorkspace = ref(false)
const busy = computed(() => authStore.loading || enteringWorkspace.value)
let exitAnimation: Animation | undefined
let disposed = false

onMounted(() => {
  if (typeof route.query.identifier === 'string') form.identifier = route.query.identifier
  if (route.query.registered === '1') successMessage.value = '账号创建成功，请登录'
  if (typeof route.query.notice === 'string') successMessage.value = route.query.notice
})

onBeforeUnmount(() => { disposed = true; exitAnimation?.cancel() })

function safeRedirect(): string {
  const redirect = route.query.redirect
  if (typeof redirect === 'string' && redirect.startsWith('/') && !redirect.startsWith('//')) {
    return redirect
  }
  return '/'
}

function validate(): boolean {
  const errors: Record<string, string> = {}
  if (form.identifier.trim().length < 3) errors.identifier = '请输入用户名或邮箱'
  if (!form.password) errors.password = '请输入密码'
  if (!sliderToken.value) errors.slider = '请先完成下方滑块验证'
  fieldErrors.value = errors
  return Object.keys(errors).length === 0
}

async function submit(): Promise<void> {
  if (busy.value) return
  if (!validate()) {
    await nextTick()
    if (fieldErrors.value.identifier || fieldErrors.value.password) {
      document.getElementById(fieldErrors.value.identifier ? 'login-identifier' : 'login-password')?.focus()
    } else {
      captcha.value?.focus()
    }
    return
  }
  if (!sliderToken.value) return
  errorMessage.value = null
  try {
    await authStore.login({
      identifier: form.identifier.trim(),
      password: form.password,
      slider_token: sliderToken.value,
    })
    if (disposed) return
    enteringWorkspace.value = true
    // 仅在认证成功后衔接工作区；减少动态效果时直接导航。
    if (formSurface.value && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      exitAnimation = formSurface.value.animate([
        { opacity: 1, transform: 'translateY(0)' },
        { opacity: 0, transform: 'translateY(-6px)' },
      ], { duration: 180, easing: 'ease-in', fill: 'forwards' })
      await exitAnimation.finished.catch(() => {})
    }
    if (!disposed) await router.replace(safeRedirect())
  } catch (error: unknown) {
    if (disposed) return
    errorMessage.value = getApiErrorMessage(error, '登录失败，请检查账号和密码')
    void captcha.value?.reset()
    await nextTick()
    document.getElementById('login-password')?.focus()
  } finally {
    exitAnimation?.cancel()
    enteringWorkspace.value = false
  }
}
</script>

<template>
  <main class="login-page campus-studio">
    <div class="login-body">
      <img class="login-desk" :src="desk" alt="" />
      <section ref="formSurface" class="login-form-surface" aria-labelledby="login-title">
        <RouterLink class="app-brand" to="/"><img :src="brandMark" alt="" />ScholarHub</RouterLink>
        <h1 id="login-title">欢迎回来</h1>
        <p class="login-form-intro">登录后继续你的学习与实践。</p>

        <form class="login-form" :aria-busy="busy" novalidate @submit.prevent="submit">
          <Transition name="feedback">
            <div v-if="successMessage && !errorMessage" class="inline-alert is-success" role="status">{{ successMessage }}</div>
            <div v-else-if="errorMessage" class="inline-alert is-error" role="alert">{{ errorMessage }}</div>
          </Transition>

          <div class="login-field">
            <label for="login-identifier">用户名或邮箱</label>
            <ElInput
              id="login-identifier"
              v-model="form.identifier"
              name="identifier"
              autocomplete="username"
              maxlength="255"
              placeholder="输入你的用户名或邮箱"
              :disabled="busy"
              :aria-invalid="Boolean(fieldErrors.identifier)"
              :aria-describedby="fieldErrors.identifier ? 'identifier-error' : undefined"
              autofocus
            />
            <small id="identifier-error" class="field-error">
              {{ fieldErrors.identifier }}
            </small>
          </div>

          <div class="login-field">
            <label for="login-password">密码</label>
            <ElInput
              id="login-password"
              v-model="form.password"
              :type="showPassword ? 'text' : 'password'"
              name="password"
              autocomplete="current-password"
              maxlength="128"
              placeholder="输入你的密码"
              :disabled="busy"
              :aria-invalid="Boolean(fieldErrors.password)"
              :aria-describedby="fieldErrors.password ? 'password-error' : undefined"
            >
              <template #suffix>
                <button
                  class="login-password-toggle"
                  type="button"
                  :aria-label="showPassword ? '隐藏密码' : '显示密码'"
                  :aria-pressed="showPassword"
                  :disabled="busy"
                  @click="showPassword = !showPassword"
                >{{ showPassword ? '隐藏' : '显示' }}</button>
              </template>
            </ElInput>
            <small id="password-error" class="field-error">{{ fieldErrors.password }}</small>
          </div>

          <div>
            <SliderCaptcha ref="captcha" v-model="sliderToken" :disabled="busy" :validation-message="fieldErrors.slider" />
          </div>

          <button class="login-submit" type="submit" :disabled="busy">
            <span v-if="authStore.loading" class="login-spinner" aria-hidden="true" />
            <span aria-live="polite">{{ enteringWorkspace ? '登录成功，正在进入' : authStore.loading ? '正在登录…' : '登录' }}</span>
            <span v-if="!busy" class="login-submit__arrow" aria-hidden="true" />
          </button>
        </form>

        <p class="login-switch">还没有账号？<RouterLink to="/register">创建账号</RouterLink></p>
        <RouterLink class="login-reset" to="/reset-password">重置密码</RouterLink>
      </section>
    </div>

  </main>
</template>

<style scoped>
.login-page {
  min-height: 100dvh;
  display: grid;
  place-items: center;
  padding: 24px;
  --login-ease: ease-out;
}
.login-body {
  width: min(960px, 100%);
  display: grid;
  grid-template-columns: 1fr 1fr;
  background: var(--paper);
  border: 1px solid var(--line);
  border-radius: 16px;
  overflow: hidden;
}
.login-desk { width: 100%; height: 100%; object-fit: cover; min-height: 0; }
.login-form-surface { min-width: 0; padding: 36px 48px; }
.login-form-surface .app-brand { width: 100%; justify-content: center; margin-bottom: 24px; font-size: 23px; }
.login-form-surface h1 { margin: 0; font-size: 28px; }
.login-form-intro { color: var(--muted); font-size: 14px; line-height: 1.8; margin-bottom: 26px; }
.login-form { display: grid; gap: 16px; }
.login-field { display: grid; gap: 8px; }
.login-field > label { font-size: 13px; font-weight: 600; }
.login-field :deep(.el-input) { --el-input-height: 48px; --el-input-border-radius: 10px; --el-input-border-color: #d5ded7; --el-input-focus-border-color: var(--mint-strong); --el-input-placeholder-color: var(--muted); --el-input-text-color: var(--ink); }
.login-field :deep(.el-input__wrapper) { padding: 1px 14px; transition: box-shadow 160ms ease; }
.login-field :deep(.el-input__wrapper.is-focus) { box-shadow: 0 0 0 2px var(--mint-strong) inset; }
.login-field :deep(.el-input__inner) { caret-color: var(--mint-strong); font-size: 14px; }
.login-field :deep(.el-input__inner:focus-visible) { outline: none; }
.login-password-toggle { border: 0; background: transparent; align-self: center; min-width: 44px; min-height: 44px; padding: 0 4px; line-height: 1.4; color: var(--ink); font-size: 12px; cursor: pointer; }
.login-form .field-error { display: block; min-height: 18px; font-size: 12px; line-height: 1.5; }
.login-form .field-error:not(:empty) { animation: feedback-arrive 160ms ease; }
.login-form :deep(.slider-captcha__track) { border-radius: 10px; background: #f2f5f2; }
.login-form :deep(.slider-captcha.is-verified .slider-captcha__label) { animation: feedback-arrive 200ms ease; }
.login-submit { display: flex; align-items: center; justify-content: center; gap: 10px; width: 100%; min-height: 48px; padding: 12px 20px; border: 0; border-radius: 7px; background: var(--mint-strong); color: white; font-size: 15px; font-weight: 600; cursor: pointer; transition: background-color 160ms ease, transform 140ms var(--login-ease); }
.login-submit:hover:not(:disabled) { background: #275a43; }
.login-submit:active:not(:disabled) { transform: scale(.98); }
.login-submit:disabled { opacity: .8; }
.login-submit__arrow { position: relative; width: 17px; height: 2px; background: currentColor; transition: transform 200ms var(--login-ease); }
.login-submit__arrow::after { content: ''; width: 7px; height: 7px; border-top: 2px solid currentColor; border-right: 2px solid currentColor; position: absolute; right: 0; top: -2.5px; transform: rotate(45deg); }
.login-submit:hover .login-submit__arrow { transform: translateX(3px); }
.login-spinner { width: 16px; height: 16px; border: 2px solid rgb(255 255 255 / 40%); border-top-color: #fff; border-radius: 50%; animation: login-spin 700ms linear infinite; }
.login-switch { font-size: 13px; text-align: center; color: var(--muted); margin: 22px 0 0; }
.login-switch a { color: var(--ink); font-weight: 600; margin-left: 8px; text-underline-offset: 4px; }
.login-switch a:hover, .login-reset:hover { text-decoration: underline; }
.login-reset { display: flex; align-items: center; justify-content: center; width: fit-content; min-height: 44px; margin: 4px auto 0; padding: 8px; color: var(--muted); font-size: 13px; }

.feedback-enter-active, .feedback-leave-active { transition: opacity 160ms ease; }
.feedback-enter-from, .feedback-leave-to { opacity: 0; }

@keyframes feedback-arrive { from { opacity: 0; } to { opacity: 1; } }
@keyframes login-spin { to { transform: rotate(360deg); } }
@media (max-width: 780px) {
  .login-page { padding: 16px; }
  .login-body { max-width: 480px; grid-template-columns: minmax(0, 1fr); }
  .login-desk { display: none; }
  .login-form-surface { padding: 24px; }
}
@media (prefers-reduced-motion: reduce) {
  .login-page *, .login-page :deep(*) { animation: none !important; transition: none !important; }
}
</style>
