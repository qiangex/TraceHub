import { readFileSync } from 'node:fs';
import { expect, test } from './fixtures';

interface OfflineIconManifest {
  icons: string[];
}

interface IconSetFile {
  icons: Record<string, unknown>;
  aliases?: Record<string, unknown>;
}

const manifest = JSON.parse(
  readFileSync(new URL('../../src/constants/offline-icons.json', import.meta.url), 'utf8')
) as OfflineIconManifest;

test('离线图标包覆盖清单中的全部图标', async ({ appPage, request }) => {
  await appPage.goto('/inbox');
  expect(manifest.icons.length).toBeGreaterThan(0);
  expect(manifest.icons).toContain('mdi:menu');

  const iconsByPrefix = new Map<string, string[]>();
  for (const icon of manifest.icons) {
    const [prefix, ...nameParts] = icon.split(':');
    const name = nameParts.join(':');
    const names = iconsByPrefix.get(prefix) ?? [];
    names.push(name);
    iconsByPrefix.set(prefix, names);
  }

  for (const [prefix, names] of iconsByPrefix) {
    const response = await request.get(`/iconify/${prefix}.json`);
    expect(response.ok(), `${prefix} 图标集应可访问`).toBeTruthy();

    const iconSet = (await response.json()) as IconSetFile;
    for (const name of names) {
      expect(iconSet.icons[name] ?? iconSet.aliases?.[name], `${prefix}:${name} 应包含在离线包内`).toBeTruthy();
    }
  }
});
