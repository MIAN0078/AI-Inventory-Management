import type { Config } from "tailwindcss";
const config: Config = { content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"], theme: { extend: { colors: { ink: "#17211f", muted: "#77827e", canvas: "#f5f7f5", forest: "#235c48", mint: "#e8f4ed" }, boxShadow: { card: "0 3px 18px rgba(29, 52, 43, .045)" } } }, plugins: [] };
export default config;
