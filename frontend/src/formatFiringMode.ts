export function formatFiringMode(mode: string | null) {
  if (!mode) return '未录入';
  return mode
    .replace(/[{}]/g, '')
    .replace(/single/gi, '单发')
    .replace(/auto/gi, '全自动')
    .replace(/burst/gi, '点射')
    .replace(/,\s*/g, ' / ');
}
