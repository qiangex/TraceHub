// @unocss-include
import { getColorPalette, getRgb } from '@sa/color';
import { DARK_CLASS } from '@/constants/app';
import { toggleHtmlClass } from '@/utils/common';
import { localStg } from '@/utils/storage';
import { $t } from '@/locales';

export function setupLoading() {
  const themeColor = localStg.get('themeColor') || '#646cff';
  const darkMode = localStg.get('darkMode') || false;
  const palette = getColorPalette(themeColor);

  const { r, g, b } = getRgb(themeColor);

  const primaryColor = `--primary-color: ${r} ${g} ${b}`;

  const svgCssVars = Array.from(palette.entries())
    .map(([key, value]) => `--logo-color-${key}: ${value}`)
    .join(';');

  const cssVars = `${primaryColor}; ${svgCssVars}`;

  if (darkMode) {
    toggleHtmlClass(DARK_CLASS).add();
  }

  const loadingClasses = [
    'left-0 top-0',
    'left-0 bottom-0 animate-delay-500',
    'right-0 top-0 animate-delay-1000',
    'right-0 bottom-0 animate-delay-1500'
  ];

  const dot = loadingClasses
    .map(item => {
      return `<div class="absolute w-16px h-16px bg-primary rounded-8px animate-pulse ${item}"></div>`;
    })
    .join('\n');

  const loading = `
<div class="fixed-center flex-col bg-layout" style="${cssVars}">
  <div class="w-128px h-128px">
    ${getLogoSvg()}
  </div>
  <div class="w-56px h-56px my-36px">
    <div class="relative h-full animate-spin">
      ${dot}
    </div>
  </div>
  <h2 class="m-0 text-28px font-500 text-primary">${$t('system.title')}</h2>
  <p class="m-0 mt-4px text-12px text-muted">${$t('system.subtitle')}</p>
</div>`;

  const app = document.getElementById('app');

  if (app) {
    app.innerHTML = loading;
  }
}

function getLogoSvg() {
  const logoSvg = `<svg
        width="100%"
        height="100%"
        viewBox="0 0 256 256"
        xmlns="http://www.w3.org/2000/svg"
      >
        <defs>
          <linearGradient
            id="tracehub-loading-bar"
            x1="52"
            y1="76"
            x2="204"
            y2="76"
            gradientUnits="userSpaceOnUse"
          >
            <stop stop-color="var(--logo-color-300)" />
            <stop offset="0.52" stop-color="var(--logo-color-500)" />
            <stop offset="1" stop-color="var(--logo-color-600)" />
          </linearGradient>
          <linearGradient
            id="tracehub-loading-stem"
            x1="128"
            y1="76"
            x2="128"
            y2="208"
            gradientUnits="userSpaceOnUse"
          >
            <stop offset="0" stop-color="var(--logo-color-600)" />
            <stop offset="1" stop-color="var(--logo-color-700)" />
          </linearGradient>
          <mask id="tracehub-loading-hub-cut" maskUnits="userSpaceOnUse" x="0" y="0" width="256" height="256">
            <rect width="256" height="256" fill="#fff" />
            <circle cx="128" cy="76" r="33" fill="#000" />
          </mask>
        </defs>
        <g mask="url(#tracehub-loading-hub-cut)">
          <path d="M52 76H204" stroke="url(#tracehub-loading-bar)" stroke-width="28" stroke-linecap="round" />
          <path d="M128 76V208" stroke="url(#tracehub-loading-stem)" stroke-width="28" stroke-linecap="round" />
        </g>
        <circle cx="128" cy="76" r="23" fill="none" stroke="var(--logo-color-700)" stroke-width="8" />
        <circle cx="128" cy="76" r="4.5" fill="var(--logo-color-700)" />
        <circle cx="52" cy="76" r="9" fill="var(--logo-color-300)" />
        <circle cx="204" cy="76" r="9" fill="var(--logo-color-400)" />
        <circle cx="128" cy="208" r="9" fill="var(--logo-color-400)" />
      </svg>
  `;

  return logoSvg;
}
