<script setup lang="ts">
defineOptions({
  name: 'SystemLogo'
});
</script>

<template>
  <div class="app-logo">
    <svg
      width="100%"
      height="100%"
      viewBox="0 0 256 256"
      xmlns="http://www.w3.org/2000/svg"
      role="img"
      aria-label="TraceHub"
    >
      <defs>
        <linearGradient id="tracehub-logo-bar" x1="52" y1="76" x2="204" y2="76" gradientUnits="userSpaceOnUse">
          <stop stop-color="var(--logo-color-300)" />
          <stop offset="0.52" stop-color="var(--logo-color-500)" />
          <stop offset="1" stop-color="var(--logo-color-600)" />
        </linearGradient>
        <linearGradient id="tracehub-logo-stem" x1="128" y1="76" x2="128" y2="208" gradientUnits="userSpaceOnUse">
          <stop stop-color="var(--logo-color-600)" />
          <stop offset="1" stop-color="var(--logo-color-700)" />
        </linearGradient>
        <mask id="tracehub-logo-hub-cut" maskUnits="userSpaceOnUse" x="0" y="0" width="256" height="256">
          <rect width="256" height="256" fill="#fff" />
          <circle cx="128" cy="76" r="33" fill="#000" />
        </mask>
      </defs>

      <g mask="url(#tracehub-logo-hub-cut)">
        <path d="M52 76H204" stroke="url(#tracehub-logo-bar)" stroke-width="28" stroke-linecap="round" />
        <path d="M128 76V208" stroke="url(#tracehub-logo-stem)" stroke-width="28" stroke-linecap="round" />
      </g>
      <circle cx="128" cy="76" r="23" fill="none" stroke="var(--logo-color-700)" stroke-width="8" />
      <circle cx="128" cy="76" r="4.5" fill="var(--logo-color-700)" />
      <circle cx="52" cy="76" r="9" fill="var(--logo-color-300)" />
      <circle cx="204" cy="76" r="9" fill="var(--logo-color-400)" />
      <circle cx="128" cy="208" r="9" fill="var(--logo-color-400)" />
    </svg>
  </div>
</template>

<style scoped>
.app-logo {
  --logo-color-300: rgb(var(--primary-300-color));
  --logo-color-400: rgb(var(--primary-400-color));
  --logo-color-500: rgb(var(--primary-500-color));
  --logo-color-600: rgb(var(--primary-600-color));
  --logo-color-700: rgb(var(--primary-700-color));

  display: block;
}
</style>
