import { describe, expect, it } from "vitest";
import { existsSync } from "node:fs";
import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { ensureDataRoot } from "./dataRoot";

describe("ensureDataRoot", () => {
  it("只创建 memory 与 sessions 两个目录", async () => {
    const root = await mkdtemp(join(tmpdir(), "test-agent-root-"));

    await ensureDataRoot(root);

    expect(existsSync(join(root, "memory"))).toBe(true);
    expect(existsSync(join(root, "sessions"))).toBe(true);
    expect(existsSync(join(root, "config"))).toBe(false);
    expect(existsSync(join(root, "permission"))).toBe(false);
  });
});
