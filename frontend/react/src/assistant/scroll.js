/* Bring part of the conversation into view. Where the conversation has its own
   scroll area only that area moves, so the toolbar and history stay in place. */
export function reveal(element) {
  if (!element) return;
  const area = element.closest(".chat-scroll");
  if (area && getComputedStyle(area).overflowY === "auto") {
    const offset = element.getBoundingClientRect().top - area.getBoundingClientRect().top;
    area.scrollTo({ top: area.scrollTop + offset - 12, behavior: "smooth" });
  } else {
    element.scrollIntoView({ behavior: "smooth", block: "start" });
  }
}
