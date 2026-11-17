<script setup lang="ts">
import { computed } from 'vue';
import { loginModuleRecord } from '@/constants/app';
import { $t } from '@/locales';
import { useAppStore } from '@/store/modules/app';
import { useThemeStore } from '@/store/modules/theme';
import PwdLogin from './modules/pwd-login.vue';

interface Props {
  /** The login module */
  module?: UnionKey.LoginModule;
}

const props = defineProps<Props>();

const appStore = useAppStore();
const themeStore = useThemeStore();

const loginModuleLabel = computed(() => loginModuleRecord[props.module ?? 'pwd-login']);
</script>

<template>
  <div class="login-page">
    <div class="login-page__backdrop" aria-hidden="true">
      <div class="login-page__grid"></div>
      <svg class="login-page__network" viewBox="0 0 1440 1000" fill="none">
        <defs>
          <linearGradient id="login-trace-line" x1="140" y1="860" x2="1240" y2="110" gradientUnits="userSpaceOnUse">
            <stop style="stop-color: var(--login-trace-strong)" stop-opacity="0" />
            <stop offset="0.32" style="stop-color: var(--login-brand-bright)" stop-opacity="0.38" />
            <stop offset="0.78" style="stop-color: var(--login-trace-soft)" stop-opacity="0.13" />
            <stop offset="1" style="stop-color: var(--login-trace-faint)" stop-opacity="0" />
          </linearGradient>
          <radialGradient
            id="login-trace-glow"
            cx="0"
            cy="0"
            r="1"
            gradientTransform="translate(1100 250) rotate(90) scale(230)"
            gradientUnits="userSpaceOnUse"
          >
            <stop style="stop-color: var(--login-trace-strong)" stop-opacity="0.12" />
            <stop offset="1" style="stop-color: var(--login-trace-strong)" stop-opacity="0" />
          </radialGradient>
        </defs>
        <circle cx="1100" cy="250" r="360" fill="url(#login-trace-glow)" />
        <path
          d="M-40 870C240 798 338 638 560 606C782 574 846 388 1078 324C1230 282 1358 154 1510 2"
          stroke="url(#login-trace-line)"
          stroke-width="1.2"
        />
        <path
          d="M28 174C258 138 390 280 588 250C786 220 852 62 1110 54"
          stroke="url(#login-trace-line)"
          stroke-width="0.9"
        />
        <path
          d="M206 1050C314 880 520 884 664 724C820 552 960 640 1164 456"
          stroke="url(#login-trace-line)"
          stroke-width="0.8"
        />
        <circle cx="560" cy="606" r="3.5" style="fill: var(--login-trace-soft)" />
        <circle cx="1078" cy="324" r="4" style="fill: var(--login-brand-soft)" />
        <circle cx="588" cy="250" r="2.5" style="fill: var(--login-brand-bright)" />
        <circle cx="1164" cy="456" r="2.5" style="fill: var(--login-brand-bright)" />
        <circle
          cx="1078"
          cy="324"
          r="19"
          style="stroke: var(--login-brand-bright)"
          stroke-opacity="0.17"
        />
        <circle cx="560" cy="606" r="14" style="stroke: var(--login-trace-strong)" stroke-opacity="0.13" />
      </svg>
    </div>

    <div class="login-page__frame">
      <section class="login-brand-panel">
        <div class="login-brand-panel__content">
          <header class="login-brand-header">
            <div class="login-brand-lockup">
              <span class="login-brand-lockup__mark">
                <SystemLogo class="size-42px" />
              </span>
              <span class="login-brand-lockup__copy">
                <strong>{{ $t('system.title') }}</strong>
                <small>{{ $t('system.subtitle') }}</small>
              </span>
            </div>
            <span class="login-brand-header__badge">TRACEABILITY PLATFORM</span>
          </header>

          <div class="login-brand-story">
            <p class="login-brand-story__eyebrow">
              <span aria-hidden="true"></span>
              {{ $t('page.login.brand.eyebrow') }}
            </p>
            <h1>
              <span>{{ $t('page.login.brand.headlineLead') }}</span>
              <strong>{{ $t('page.login.brand.headlineAccent') }}</strong>
            </h1>
            <p class="login-brand-story__description">{{ $t('page.login.brand.description') }}</p>
          </div>

          <div class="login-trace">
            <p class="login-trace__label">{{ $t('page.login.brand.traceLabel') }}</p>
            <ol class="login-trace__steps">
              <li class="login-trace__step">
                <strong>{{ $t('page.login.brand.stepDiscover') }}</strong>
                <small>{{ $t('page.login.brand.stepDiscoverDesc') }}</small>
              </li>
              <li class="login-trace__step">
                <strong>{{ $t('page.login.brand.stepDispose') }}</strong>
                <small>{{ $t('page.login.brand.stepDisposeDesc') }}</small>
              </li>
              <li class="login-trace__step">
                <strong>{{ $t('page.login.brand.stepReview') }}</strong>
                <small>{{ $t('page.login.brand.stepReviewDesc') }}</small>
              </li>
            </ol>
          </div>

          <footer class="login-brand-footer">
            <ul class="login-brand-features">
              <li>
                <SvgIcon icon="mdi:transit-connection-variant" />
                <span>{{ $t('page.login.brand.featureTrace') }}</span>
              </li>
              <li>
                <SvgIcon icon="mdi:database-eye-outline" />
                <span>{{ $t('page.login.brand.featureEvidence') }}</span>
              </li>
              <li>
                <SvgIcon icon="mdi:source-branch-sync" />
                <span>{{ $t('page.login.brand.featureCollaboration') }}</span>
              </li>
            </ul>
            <p class="login-brand-footer__note">{{ $t('page.login.brand.footer') }}</p>
          </footer>
        </div>
      </section>

      <section class="login-form-panel">
        <header class="login-form-topbar">
          <span class="login-workspace">
            <i aria-hidden="true"></i>
            {{ $t('page.login.common.workspace') }}
          </span>
          <div class="login-form-topbar__actions">
            <LangSwitch
              v-if="themeStore.header.multilingual.visible"
              :lang="appStore.locale"
              :lang-options="appStore.localeOptions"
              :show-tooltip="false"
              @change-lang="appStore.changeLocale"
            />
            <ThemeSchemaSwitch
              :theme-schema="themeStore.themeScheme"
              :show-tooltip="false"
              @switch="themeStore.toggleThemeScheme"
            />
          </div>
        </header>

        <div class="login-form-shell">
          <div class="login-form-intro">
            <p class="login-form-intro__kicker">{{ $t(loginModuleLabel) }}</p>
            <h2>{{ $t('page.login.common.title') }}</h2>
            <p>{{ $t('page.login.common.description') }}</p>
          </div>

          <Transition :name="themeStore.page.animateMode" mode="out-in" appear>
            <PwdLogin />
          </Transition>

          <div class="login-form-hints">
            <p>
              <SvgIcon icon="mdi:shield-lock-outline" />
              <span>{{ $t('page.login.common.accessHint') }}</span>
            </p>
            <p>{{ $t('page.login.common.supportHint') }}</p>
          </div>
        </div>

        <footer class="login-form-footer">
          <span>{{ $t('system.title') }}</span>
          <i aria-hidden="true"></i>
          <span>{{ $t('system.subtitle') }}</span>
        </footer>
      </section>
    </div>
  </div>
</template>

<style src="@/styles/pages/login/login.css"></style>
