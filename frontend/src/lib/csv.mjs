/**
 * Quote a CSV cell and neutralize spreadsheet formula-like text.
 * @param {string | number | null | undefined} value
 */
export function escapeCsvCell(value) {
  const text = String(value ?? "");
  const safeText =
    typeof value === "string" && /^[\u0000-\u0020\uFEFF]*[=+\-@]/.test(value)
      ? `'${text}`
      : text;

  return `"${safeText.replaceAll('"', '""')}"`;
}
