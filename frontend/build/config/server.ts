import process from 'node:process';

export const DEFAULT_WEB_PORT = 9527;
export const DEFAULT_E2E_PORT = 9528;

function parsePort(value: string | undefined) {
  const port = Number(value);

  return Number.isInteger(port) && port > 0 && port < 65536 ? port : null;
}

/** 前端开发服务端口，默认 9527，可用 VITE_PORT 覆盖。 */
export function getWebPort() {
  return parsePort(process.env.VITE_PORT) ?? DEFAULT_WEB_PORT;
}

/** E2E 使用独立端口，避免误连到同机其他项目的开发服务。 */
export function getE2EPort() {
  return parsePort(process.env.E2E_PORT) ?? DEFAULT_E2E_PORT;
}
