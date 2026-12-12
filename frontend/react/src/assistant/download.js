import { api } from "../api.js";
import { toast } from "../components/toast.jsx";

export const FORMATS = [["PDF", "pdf"], ["Word", "docx"], ["Text", "txt"]];

export async function downloadDraft(text, format) {
  if (!text.trim()) {
    toast("The draft is empty.");
    return;
  }
  const result = await api.exportDraft(text, format);
  if (!result.ok) {
    toast(result.error);
    return;
  }
  const url = URL.createObjectURL(result.data);
  const link = document.createElement("a");
  link.href = url;
  link.download = `consumer-complaint-draft.${format}`;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
