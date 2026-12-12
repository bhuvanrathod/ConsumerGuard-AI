/* Dates from the API are UTC without a zone. */

export function parseTime(value) {
  return new Date(/[zZ]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`);
}

export function formatDate(value) {
  return parseTime(value).toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" });
}

export const GROUPS = ["Today", "Yesterday", "Previous 7 days", "Older"];

export function dateGroup(value, now = new Date()) {
  const start = (date) => new Date(date.getFullYear(), date.getMonth(), date.getDate());
  const days = Math.round((start(now) - start(parseTime(value))) / 86400000);
  if (days <= 0) return GROUPS[0];
  if (days === 1) return GROUPS[1];
  return days <= 7 ? GROUPS[2] : GROUPS[3];
}

export function plural(count, word) {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

export function sourceKind(type) {
  if (type === "supplementary_txt") return "Supplementary note";
  if (type === "admin_upload") return "Administrator upload";
  return "Official publication";
}

export const isWebAddress = (url) => /^https?:\/\//i.test(url || "");
