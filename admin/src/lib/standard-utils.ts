export function suggestStandardKey(title: string): string {
  const trimmed = title.trim();
  if (!trimmed) return `std_${Date.now().toString(36)}`;
  const ascii = trimmed
    .toLowerCase()
    .replace(/[\s/]+/g, "_")
    .replace(/[^a-z0-9_\u4e00-\u9fff]/g, "")
    .slice(0, 40);
  if (ascii.length >= 3) return ascii;
  return `std_${Date.now().toString(36)}`;
}

export function splitCsv(text: string): string[] {
  return text
    .split(/[,，;；、\n]+/)
    .map((s) => s.trim())
    .filter(Boolean);
}

export function joinCsv(items?: string[]): string {
  return (items ?? []).join("、");
}
