/**
 * JSZip 在浏览器里仍会探测 Node 的 stream.Readable。
 * 显式返回空实现，让探测结果为 false，避免 Vite 对 Node 内置模块打警告。
 */
export const Readable = undefined;

export default { Readable };
