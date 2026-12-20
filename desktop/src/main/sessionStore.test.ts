import { describe, expect, it } from "vitest";
import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { SessionStore } from "./sessionStore";

async function tmpStore() {
  const root = await mkdtemp(join(tmpdir(), "test-agent-sessions-"));
  return { root, store: new SessionStore(root) };
}

describe("SessionStore", () => {
  it("空目录返回空列表", async () => {
    const { store } = await tmpStore();
    expect(await store.list()).toEqual([]);
  });

  it("保存 meta 后可列出，且按 updatedAt 倒序", async () => {
    const { store } = await tmpStore();
    await store.saveMeta({ id: "a", title: "会话A", createdAt: "2026-01-01T00:00:00Z", updatedAt: "2026-01-01T00:00:00Z" });
    await store.saveMeta({ id: "b", title: "会话B", createdAt: "2026-01-02T00:00:00Z", updatedAt: "2026-01-02T00:00:00Z" });

    const list = await store.list();
    expect(list.map((m) => m.id)).toEqual(["b", "a"]);
  });

  it("追加消息后可读回，缺失会话返回空数组", async () => {
    const { store } = await tmpStore();
    await store.appendMessage("s1", { key: "m1", role: "user", content: "你好", thoughts: [] });
    await store.appendMessage("s1", { key: "m2", role: "ai", content: "在的", thoughts: [] });

    const messages = await store.readMessages("s1");
    expect(messages).toHaveLength(2);
    expect(messages[1].content).toBe("在的");
    expect(await store.readMessages("nope")).toEqual([]);
  });

  it("删除会话后目录消失", async () => {
    const { store } = await tmpStore();
    await store.saveMeta({ id: "x", title: "X", createdAt: "2026-01-01T00:00:00Z", updatedAt: "2026-01-01T00:00:00Z" });
    await store.delete("x");
    expect(await store.list()).toEqual([]);
  });
});
