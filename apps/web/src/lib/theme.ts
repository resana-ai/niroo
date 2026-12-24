export type Theme = "light" | "dark" | "system";
export const THEME_COOKIE = "niroo_theme";

export function themeScript(): string {
  return `(()=>{try{var m=document.cookie.match(/(?:^|; )${THEME_COOKIE}=(light|dark|system)/);var t=m?m[1]:"dark";var d=t==="dark"||(t==="system"&&matchMedia("(prefers-color-scheme: dark)").matches);document.documentElement.dataset.theme=d?"dark":"light";}catch(e){}})();`;
}
