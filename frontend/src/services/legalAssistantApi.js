import { postJson } from "./httpClient";

export async function askAgent(question) {
  return postJson("/ask", { question }, 60000);
}