import fs from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

const require = createRequire(import.meta.url);
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const iconifyRoot = path.join(root, 'node_modules/@iconify/json');
const publicIconDirectory = path.join(root, 'public/iconify');
const manifestPath = path.join(root, 'src/constants/offline-icons.json');
const checkOnly = process.argv.includes('--check');
const iconNames = new Map();
const sourceExtensions = new Set(['.vue', '.ts', '.tsx', '.css', '.scss']);
const iconPattern = /\b([a-z0-9-]+):([a-z0-9-]+)\b/g;
const envFilePattern = /^\.env(?:\..+)?$/;

function collectionPath(prefix) {
  return path.join(iconifyRoot, 'json', `${prefix}.json`);
}

function addMatches(source) {
  for (const match of source.matchAll(iconPattern)) {
    const [, prefix, name] = match;

    if (!fs.existsSync(collectionPath(prefix))) continue;

    if (!iconNames.has(prefix)) iconNames.set(prefix, new Set());
    iconNames.get(prefix).add(name);
  }
}

function collectIconNames(directory) {
  if (!fs.existsSync(directory)) return;

  for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
    const filePath = path.join(directory, entry.name);

    if (entry.isDirectory()) {
      collectIconNames(filePath);
      continue;
    }

    if (!sourceExtensions.has(path.extname(entry.name))) continue;

    addMatches(fs.readFileSync(filePath, 'utf8'));
  }
}

collectIconNames(path.join(root, 'src'));
collectIconNames(path.join(root, 'build'));

for (const filename of fs.readdirSync(root)) {
  if (!envFilePattern.test(filename)) continue;

  const filePath = path.join(root, filename);
  if (!fs.statSync(filePath).isFile()) continue;

  addMatches(fs.readFileSync(filePath, 'utf8'));
}

const outputs = new Map();
const manifestIcons = [];
const missing = [];

for (const [prefix, names] of [...iconNames].sort(([a], [b]) => a.localeCompare(b))) {
  const collection = require(collectionPath(prefix));
  const icons = {};
  const aliases = {};
  const missingNames = [];

  function addIcon(name) {
    if (icons[name] || aliases[name]) return;

    const icon = collection.icons?.[name];
    if (icon) {
      icons[name] = icon;
      return;
    }

    const alias = collection.aliases?.[name];
    if (!alias) {
      missingNames.push(name);
      return;
    }

    aliases[name] = alias;
    addIcon(alias.parent);
  }

  for (const name of [...names].sort()) addIcon(name);

  if (missingNames.length) {
    missing.push(...missingNames.map(name => `${prefix}:${name}`));
    continue;
  }

  outputs.set(
    `${prefix}.json`,
    JSON.stringify({
      prefix,
      icons,
      aliases,
      width: collection.width,
      height: collection.height
    })
  );
  manifestIcons.push(...[...names].map(name => `${prefix}:${name}`));
}

if (missing.length) {
  process.stderr.write(
    `找不到以下 Iconify 图标，请修正源码中的图标名：\n${missing.map(item => `  ${item}`).join('\n')}\n`
  );
  process.exit(1);
}

manifestIcons.sort();
const manifest = `${JSON.stringify({ icons: manifestIcons }, null, 2)}\n`;
const staleArtifacts = [];

function writeOrCheck(filePath, content, relativePath) {
  if (checkOnly) {
    if (!fs.existsSync(filePath) || fs.readFileSync(filePath, 'utf8') !== content) {
      staleArtifacts.push(relativePath);
    }
    return;
  }

  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  fs.writeFileSync(filePath, content);
}

for (const [filename, content] of outputs) {
  writeOrCheck(path.join(publicIconDirectory, filename), content, `public/iconify/${filename}`);
}
writeOrCheck(manifestPath, manifest, 'src/constants/offline-icons.json');

if (fs.existsSync(publicIconDirectory)) {
  for (const filename of fs.readdirSync(publicIconDirectory)) {
    if (!filename.endsWith('.json') || outputs.has(filename)) continue;

    const relativePath = `public/iconify/${filename}`;
    if (checkOnly) {
      staleArtifacts.push(`${relativePath}（已无对应图标集）`);
    } else {
      fs.rmSync(path.join(publicIconDirectory, filename));
    }
  }
}

if (checkOnly) {
  if (staleArtifacts.length) {
    process.stderr.write(
      `离线图标产物不是最新，请执行 pnpm icons:offline：\n${staleArtifacts.map(item => `  ${item}`).join('\n')}\n`
    );
    process.exit(1);
  }

  process.stdout.write('离线图标产物已是最新。\n');
  process.exit(0);
}

const totalSize = [...outputs.values()].reduce((sum, content) => sum + Buffer.byteLength(content), 0);
const summaries = [...outputs].map(
  ([filename, content]) => `${filename.replace('.json', '')}: ${(Buffer.byteLength(content) / 1024).toFixed(1)} KB`
);

process.stdout.write(
  `Generated ${manifestIcons.length} icons across ${outputs.size} sets (${(totalSize / 1024).toFixed(1)} KB) -> ${publicIconDirectory}\n${summaries.join('\n')}\n`
);
