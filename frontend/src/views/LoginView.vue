<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElInput } from 'element-plus'
import 'element-plus/theme-chalk/el-input.css'
import 'element-plus/theme-chalk/el-icon.css'

import featuredCover from '@/assets/projects/featured-cover-720.webp'
import featuredCoverSmall from '@/assets/projects/featured-cover-360.webp'
import classroomCover from '@/assets/projects/classroom-cover-720.webp'
import classroomCoverSmall from '@/assets/projects/classroom-cover-360.webp'
import communityCover from '@/assets/projects/lost-found-cover-720.webp'
import communityCoverSmall from '@/assets/projects/lost-found-cover-360.webp'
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
const activeScene = ref(0)
const formSurface = ref<HTMLElement | null>(null)
const enteringWorkspace = ref(false)
const busy = computed(() => authStore.loading || enteringWorkspace.value)
let exitAnimation: Animation | undefined
let disposed = false
const scenes = [
  { id: 'projects', label: '项目实践', image: featuredCover, small: featuredCoverSmall, height: 720, alt: '绿色文档与放大镜插画', title: '把灵感，写成自己的作品。', caption: '每一个认真开始的小项目，都有成长的可能。' },
  { id: 'learning', label: '学习工作台', image: classroomCover, small: classroomCoverSmall, height: 541, alt: '学习空间插画', title: '按自己的节奏，积累进步。', caption: '今天的一点专注，会成为明天的底气。' },
  { id: 'community', label: '校园代码社区', image: communityCover, small: communityCoverSmall, height: 720, alt: '校园地图与定位图钉插画', title: '好想法，值得和同学分享。', caption: '在校园里找到同行的人，一起探索更多可能。' },
]

async function changeScene(event: KeyboardEvent): Promise<void> {
  if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return
  event.preventDefault()
  if (event.key === 'Home') activeScene.value = 0
  else if (event.key === 'End') activeScene.value = scenes.length - 1
  else activeScene.value = (activeScene.value + (event.key === 'ArrowRight' ? 1 : -1) + scenes.length) % scenes.length
  await nextTick()
  document.getElementById(`story-tab-${activeScene.value}`)?.focus()
}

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
    <header class="login-header">
      <RouterLink class="app-brand" to="/"><img :src="brandMark" alt="" />ScholarHub</RouterLink>
      <span>校园里的灵感，在这里生长。</span>
    </header>
    <div class="login-body">
      <section class="login-story" aria-labelledby="auth-product-title">
        <h1 id="auth-product-title">把想法，<br />做成作品。</h1>
        <p class="login-story__intro">从一个校园灵感开始，记录每一步学习与实践。</p>
        <div class="story-tabs" role="tablist" aria-label="校园实践主题" @keydown="changeScene">
          <span class="story-tabs__indicator" :style="{ transform: `translateX(${activeScene * 100}%)` }" aria-hidden="true" />
          <button
            v-for="(item, index) in scenes"
            :id="`story-tab-${index}`"
            :key="item.id"
            type="button"
            role="tab"
            :aria-selected="activeScene === index"
            aria-controls="story-panel"
            :tabindex="activeScene === index ? 0 : -1"
            @click="activeScene = index"
          >{{ item.label }}</button>
        </div>
        <figure id="story-panel" class="story-panel" role="tabpanel" :aria-labelledby="`story-tab-${activeScene}`">
          <div class="story-art">
            <img v-for="(item, index) in scenes" :key="item.id" :class="{ 'is-current': activeScene === index }" :src="item.image" :srcset="`${item.small} 360w, ${item.image} 720w`" sizes="(max-width: 800px) 360px, 480px" width="720" :height="item.height" :alt="activeScene === index ? item.alt : ''" :aria-hidden="activeScene !== index" :fetchpriority="index === 0 ? 'high' : 'auto'" />
          </div>
          <figcaption>
            <div v-for="(item, index) in scenes" :key="item.id" class="story-caption" :class="{ 'is-current': activeScene === index }" :aria-hidden="activeScene !== index">
              <strong>{{ item.title }}</strong>
              <span>{{ item.caption }}</span>
            </div>
          </figcaption>
        </figure>
      </section>

      <section ref="formSurface" class="login-form-surface" aria-labelledby="login-title">
        <h2 id="login-title">登录 ScholarHub</h2>
        <p class="login-form-intro">欢迎回来，继续你的学习与实践。</p>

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
    <footer class="login-footer"><span>ScholarHub · 学习与代码实践</span><span>保持好奇，持续创造。</span></footer>
  </main>
</template>

<style scoped>
.login-page {
  --ink: #193b2d;
  --muted: #586b60;
  --canvas: #f2f5f2;
  --login-ease: cubic-bezier(0.16, 1, 0.3, 1);
  min-height: 100svh;
  background: var(--canvas);
  color: var(--ink);
}
.login-header { max-width: 1320px; min-height: 88px; margin: 0 auto; padding: 22px 48px; display: flex; align-items: center; justify-content: space-between; gap: 20px; }
.login-header .app-brand { font-size: 25px; }
.login-header > span { color: var(--muted); font-size: 13px; }
.login-body { max-width: 1260px; min-height: calc(100svh - 152px); padding: 36px 48px 48px; margin: 0 auto; display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, .9fr); gap: 64px; align-items: center; }
.login-story { min-width: 0; }
.login-story h1 { font-size: clamp(42px, 4.2vw, 60px); line-height: 1.15; font-weight: 700; letter-spacing: -.03em; margin: 0 0 20px; animation: title-arrive 480ms var(--login-ease); }
.login-story__intro { color: var(--muted); font-size: 15px; line-height: 1.8; margin: 0 0 28px; animation: title-arrive 520ms var(--login-ease); }
.story-tabs { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); position: relative; padding: 4px; background: #e5ece6; border-radius: 12px; max-width: 480px; margin-bottom: 20px; isolation: isolate; }
.story-tabs__indicator { position: absolute; z-index: -1; top: 4px; bottom: 4px; left: 4px; width: calc((100% - 8px) / 3); background: #fff; border-radius: 9px; transition: transform 340ms var(--login-ease); }
.story-tabs button { border: 0; background: transparent; min-height: 44px; padding: 6px 8px; color: var(--muted); font-size: 13px; cursor: pointer; border-radius: 9px; transition: color 160ms ease; }
.story-tabs button[aria-selected="true"] { color: var(--ink); font-weight: 700; }
.story-tabs button:hover { color: var(--ink); }
.story-panel { margin: 0; max-width: 480px; }
.story-art { position: relative; width: 100%; aspect-ratio: 1.45; overflow: hidden; border-radius: 18px; background: #e3ece3; animation: artwork-arrive 550ms var(--login-ease); }
/* 保留三层图片，使连续快速切换从当前画面继续，不排队播放进出动画。 */
.story-art img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: 0; transform: translateX(12px) scale(1.025); transition: opacity 300ms ease, transform 400ms var(--login-ease); pointer-events: none; }
.story-art img.is-current { opacity: 1; transform: none; }
.story-panel figcaption { display: grid; padding-top: 18px; }
.story-caption { grid-area: 1 / 1; display: grid; align-content: start; gap: 7px; opacity: 0; transform: translateY(5px); transition: opacity 220ms ease, transform 300ms var(--login-ease); pointer-events: none; }
.story-caption.is-current { opacity: 1; transform: none; }
.story-caption strong { font-size: 16px; font-weight: 600; }
.story-caption span { font-size: 13px; line-height: 1.7; color: var(--muted); }
.login-form-surface { width: 100%; max-width: 460px; padding: 40px 36px 30px; justify-self: end; border-radius: 22px; background: #fff; animation: form-arrive 460ms var(--login-ease); }
.login-form-surface h2 { font-size: 28px; line-height: 1.3; letter-spacing: -.02em; margin: 0 0 10px; font-weight: 600; }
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
.login-submit { display: flex; align-items: center; justify-content: center; gap: 10px; width: 100%; min-height: 48px; padding: 12px 20px; border: 0; border-radius: 12px; background: var(--ink); color: white; font-size: 15px; font-weight: 600; cursor: pointer; transition: background-color 160ms ease, transform 140ms var(--login-ease); }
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
.login-footer { max-width: 1320px; min-height: 64px; margin: 0 auto; padding: 18px 48px; display: flex; align-items: center; justify-content: space-between; gap: 12px; color: var(--muted); font-size: 12px; }
.feedback-enter-active, .feedback-leave-active { transition: opacity 160ms ease; }
.feedback-enter-from, .feedback-leave-to { opacity: 0; }
@keyframes title-arrive { from { opacity: .75; transform: translateY(8px); } to { opacity: 1; transform: none; } }
@keyframes artwork-arrive { from { opacity: .8; transform: scale(.98); } to { opacity: 1; transform: none; } }
@keyframes form-arrive { from { opacity: .85; transform: translateY(10px); } to { opacity: 1; transform: none; } }
@keyframes feedback-arrive { from { opacity: 0; } to { opacity: 1; } }
@keyframes login-spin { to { transform: rotate(360deg); } }
@media (max-width: 1100px) {
  .login-body { gap: 36px; padding-right: 32px; padding-left: 32px; }
  .login-form-surface { padding: 32px 24px 24px; }
}
@media (max-width: 800px) {
  .login-header { min-height: 76px; padding: 18px 24px; }
  .login-header > span { display: none; }
  .login-body { max-width: 520px; min-height: calc(100svh - 140px); display: flex; flex-direction: column; gap: 28px; padding: 12px 24px 24px; }
  .login-form-surface { order: 0; max-width: none; padding: 28px 24px 20px; }
  .login-story { order: 1; width: 100%; padding: 12px 8px 0; }
  .login-story h1 { font-size: 28px; margin-bottom: 12px; }
  .login-story h1 br { display: none; }
  .login-story__intro { margin-bottom: 0; font-size: 14px; }
  .story-tabs, .story-panel { display: none; }
  .login-footer { padding: 16px 24px; font-size: 11px; }
}
@media (max-width: 380px) {
  .login-header { padding: 16px; }
  .login-body { padding: 8px 16px 24px; }
  .login-form-surface { padding: 24px 18px 18px; border-radius: 16px; }
  .login-form-surface h2 { font-size: 24px; }
  .login-story h1 { font-size: 24px; }
  .login-footer { flex-wrap: wrap; padding: 16px; }
}
@media (prefers-reduced-motion: reduce) {
  .login-page *, .login-page *::before, .login-page *::after { animation: none !important; transition: none !important; }
  .story-art img, .story-caption, .login-submit:active:not(:disabled), .login-submit:hover .login-submit__arrow { transform: none; }
}
</style>
