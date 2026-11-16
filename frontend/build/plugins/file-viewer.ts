import type { PluginOption } from 'vite';
import { fileViewerRenderers } from '@file-viewer/vite-plugin';

/** 只装配运维附件需要的 Word / Excel / PowerPoint 渲染器。 */
export function setupFileViewer(): PluginOption {
  return fileViewerRenderers({
    renderers: ['word', 'spreadsheet', 'presentation'],
    inject: false,
    missingRenderer: 'error',
    copyAssets: {
      baseDir: 'file-viewer',
      mode: 'both'
    }
  });
}
