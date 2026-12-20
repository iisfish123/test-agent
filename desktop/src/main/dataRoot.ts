import { homedir } from "node:os";
import { join } from "node:path";
import { mkdir } from "node:fs/promises";

/** 产品领域根（与 Electron 默认 userData 并存）。 */
export const DATA_ROOT = join(homedir(), ".test-agent");
export const MEMORY_DIR = join(DATA_ROOT, "memory");
export const SESSIONS_DIR = join(DATA_ROOT, "sessions");
export const USER_PROFILE_PATH = join(MEMORY_DIR, "user_profile.md");

/** 惰性初始化首期所需目录（memory / sessions），其余目录在对应功能落地时再建。 */
export async function ensureDataRoot(root: string = DATA_ROOT): Promise<void> {
  await mkdir(join(root, "memory"), { recursive: true });
  await mkdir(join(root, "sessions"), { recursive: true });
}
