import { appendFile, mkdir, readFile, readdir, rm, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { SESSIONS_DIR } from "./dataRoot";

export interface SessionMeta {
  id: string;
  title: string;
  createdAt: string;
  updatedAt: string;
  cwd?: string;
}

export interface SessionMessage {
  key: string;
  role: "user" | "ai";
  content: string;
  thoughts?: unknown[];
}

/** 会话存储：每个会话一个目录，含 meta.json 与 append-only 的 messages.jsonl。 */
export class SessionStore {
  constructor(private readonly root: string = SESSIONS_DIR) {}

  private dir(id: string): string {
    return join(this.root, id);
  }

  async list(): Promise<SessionMeta[]> {
    let ids: string[];
    try {
      ids = await readdir(this.root);
    } catch {
      return [];
    }
    const metas = await Promise.all(ids.map((id) => this.readMeta(id)));
    return metas
      .filter((meta): meta is SessionMeta => meta !== null)
      .sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
  }

  async readMeta(id: string): Promise<SessionMeta | null> {
    try {
      const raw = await readFile(join(this.dir(id), "meta.json"), "utf-8");
      return JSON.parse(raw) as SessionMeta;
    } catch {
      return null;
    }
  }

  async readMessages(id: string): Promise<SessionMessage[]> {
    try {
      const raw = await readFile(join(this.dir(id), "messages.jsonl"), "utf-8");
      return raw
        .split("\n")
        .filter((line) => line.trim().length > 0)
        .map((line) => JSON.parse(line) as SessionMessage);
    } catch {
      return [];
    }
  }

  async saveMeta(meta: SessionMeta): Promise<void> {
    const dir = this.dir(meta.id);
    await mkdir(dir, { recursive: true });
    await writeFile(join(dir, "meta.json"), JSON.stringify(meta, null, 2), "utf-8");
  }

  async appendMessage(id: string, message: SessionMessage): Promise<void> {
    const dir = this.dir(id);
    await mkdir(dir, { recursive: true });
    await appendFile(join(dir, "messages.jsonl"), `${JSON.stringify(message)}\n`, "utf-8");
  }

  async delete(id: string): Promise<void> {
    await rm(this.dir(id), { recursive: true, force: true });
  }
}
