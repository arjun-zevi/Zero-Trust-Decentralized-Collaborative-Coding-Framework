import { recordAuditVersion } from "./api";
import { sha256, toUtf8Bytes } from "ethers";

const CONTRACT_ADDRESS = import.meta.env.VITE_AUDIT_CONTRACT_ADDRESS || "";

export function auditEnabled() {
  return Boolean(CONTRACT_ADDRESS);
}

export async function hashSourceCode(sourceCode) {
  // Web Crypto is unavailable in browsers opening this Vite app over plain
  // HTTP from another laptop. ethers provides the same SHA-256 result without
  // depending on a secure browser context.
  if (!globalThis.crypto?.subtle) {
    return sha256(toUtf8Bytes(sourceCode)).slice(2);
  }

  const bytes = new TextEncoder().encode(sourceCode);
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

export async function anchorCodeVersion({ projectId, codeHash }) {
  if (!auditEnabled()) return { skipped: true, reason: "VITE_AUDIT_CONTRACT_ADDRESS is not configured" };
  return recordAuditVersion({ projectId, codeHash: `0x${codeHash}` });
}
