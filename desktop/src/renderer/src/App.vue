<script setup lang="ts">
import { computed, h, onMounted, ref } from 'vue';
import { Bubble, Conversations, Sender, ThoughtChain, XProvider } from 'ant-design-x-vue';
import type { ConversationsProps, RoleType, ThoughtChainItemType } from 'ant-design-x-vue';
import { Button, Tooltip, Tree } from 'ant-design-vue';
import zhCN from 'ant-design-vue/es/locale/zh_CN';
import {
  AudioOutlined,
  BulbOutlined,
  DownOutlined,
  FolderOutlined,
  PaperClipOutlined,
  PlusOutlined,
  RobotOutlined,
} from '@ant-design/icons-vue';
import MarkdownIt from 'markdown-it';
import type { SessionMeta } from './env';

const API_URL = 'http://localhost:8000/api/chat';
// sse-starlette 使用 \r\n 作为分隔符，需同时兼容 \n
const SSE_BOUNDARY = /\r\n\r\n|\n\n|\r\r/;

// 关闭原始 HTML 渲染，避免消息内容注入；linkify 让裸链接可点
const md = new MarkdownIt({ html: false, linkify: true, breaks: true });
const renderMarkdown = (text: string) => md.render(text ?? '');

type ThoughtStatus = 'loading' | 'success' | 'error';

interface ThoughtItem {
  key: string;
  title: string;
  description?: string;
  status: ThoughtStatus;
}

interface ChatMessage {
  key: string;
  role: 'user' | 'ai';
  content: string;
  loading?: boolean;
  thoughts: ThoughtItem[];
}

interface ChatSession {
  key: string;
  label: string;
  threadId: string;
  createdAt: string;
  messages: ChatMessage[];
}

interface TreeNodeData {
  title: string;
  key: string;
  isLeaf: boolean;
  children?: TreeNodeData[];
}

const sessions = ref<ChatSession[]>([]);
const activeKey = ref('');
const running = ref(false);
const draft = ref('');

const workingDir = ref('');
const showWorkspace = ref(true);
const treeData = ref<TreeNodeData[]>([]);
const expandedKeys = ref<string[]>([]);
// 文件系统能力由 Electron preload 注入，纯浏览器环境下不可用
const hasFsApi = typeof window !== 'undefined' && !!window.api;
const hasStoreApi = typeof window !== 'undefined' && !!window.api?.sessions;

const uid = () => `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

const currentSession = computed(() => sessions.value.find((s) => s.key === activeKey.value));

const roles: RoleType = {
  ai: { placement: 'start' },
  user: { placement: 'end' },
};

const bubbleItems = computed(() => {
  const session = currentSession.value;
  if (!session) return [];
  return session.messages.map((message) => ({
    key: message.key,
    role: message.role,
    content: message.content,
    loading: message.loading,
    ...(message.thoughts.length
      ? {
          footer: () =>
            h(ThoughtChain, { items: message.thoughts as ThoughtChainItemType[], line: 'dashed' }),
          footerPlacement: 'inner-start' as const,
        }
      : {}),
  }));
});

const conversationItems = computed(() =>
  sessions.value.map((session) => ({ key: session.key, label: session.label })),
);

const creation = {
  label: '新建会话',
  icon: () => h(PlusOutlined),
  onClick: () => createSession(),
};

const conversationMenu: ConversationsProps['menu'] = (conversation) => ({
  items: [{ key: 'delete', label: '删除会话', danger: true }],
  onClick: ({ key }) => {
    if (key === 'delete') deleteSession(conversation.key);
  },
});

function sessionMeta(session: ChatSession): SessionMeta {
  return {
    id: session.key,
    title: session.label,
    createdAt: session.createdAt,
    updatedAt: new Date().toISOString(),
    cwd: workingDir.value || undefined,
  };
}

async function persistMeta(session: ChatSession) {
  if (!hasStoreApi) return;
  try {
    await window.api.sessions.saveMeta(sessionMeta(session));
  } catch (error) {
    console.error('保存会话元数据失败', error);
  }
}

async function persistMessage(session: ChatSession, message: ChatMessage) {
  if (!hasStoreApi) return;
  try {
    // Vue 响应式对象无法通过 Electron IPC 的结构化克隆，需先转为普通对象
    const thoughts = JSON.parse(JSON.stringify(message.thoughts ?? [])) as ThoughtItem[];
    await window.api.sessions.appendMessage(session.key, {
      key: message.key,
      role: message.role,
      content: message.content,
      thoughts,
    });
  } catch (error) {
    console.error('写入会话消息失败', error);
  }
}

async function createSession(label = '新会话') {
  const id = uid();
  const session: ChatSession = {
    key: id,
    label,
    threadId: id,
    createdAt: new Date().toISOString(),
    messages: [],
  };
  sessions.value.unshift(session);
  activeKey.value = session.key;
  await persistMeta(session);
  return session;
}

async function deleteSession(key: string) {
  const index = sessions.value.findIndex((session) => session.key === key);
  if (index === -1) return;
  sessions.value.splice(index, 1);
  if (hasStoreApi) {
    try {
      await window.api.sessions.delete(key);
    } catch {
      // 忽略删除失败
    }
  }
  const next = sessions.value[0];
  if (!next) {
    await createSession();
    return;
  }
  if (activeKey.value === key) activeKey.value = next.key;
}

function handleActiveChange(key: string) {
  activeKey.value = key;
}

async function listNodes(dir: string): Promise<TreeNodeData[]> {
  const entries = await window.api.fs.listDir(dir);
  return entries.map((entry) => ({
    title: entry.name,
    key: entry.path,
    isLeaf: !entry.isDirectory,
  }));
}

async function setWorkingDir(dir: string) {
  workingDir.value = dir;
  try {
    const children = await listNodes(dir);
    treeData.value = [
      { title: dir.split('/').filter(Boolean).pop() ?? dir, key: dir, isLeaf: false, children },
    ];
    expandedKeys.value = [dir];
  } catch {
    treeData.value = [];
  }
}

async function onLoadData(node: any) {
  if (node.dataRef?.children) return;
  try {
    node.dataRef.children = await listNodes(node.key as string);
  } catch {
    node.dataRef.children = [];
  }
}

async function chooseDirectory() {
  if (!hasFsApi) return;
  const dir = await window.api.dialog.selectDirectory();
  if (dir) await setWorkingDir(dir);
}

function refreshWorkspace() {
  if (workingDir.value) setWorkingDir(workingDir.value);
}

function settleThoughts(message: ChatMessage, status: ThoughtStatus) {
  message.thoughts.forEach((thought) => {
    if (thought.status === 'loading') thought.status = status;
  });
}

function addThought(message: ChatMessage, thought: ThoughtItem) {
  message.thoughts.forEach((item) => {
    if (item.status === 'loading') item.status = 'success';
  });
  message.thoughts.push(thought);
}

function applyEvent(event: string, data: any, message: ChatMessage) {
  switch (event) {
    case 'agent_start':
      addThought(message, { key: uid(), title: '接收任务', status: 'loading' });
      break;
    case 'llm_start':
      addThought(message, { key: uid(), title: '模型推理中', status: 'loading' });
      break;
    case 'tool_start':
      addThought(message, {
        key: uid(),
        title: `调用工具 ${data.tool_name}`,
        description: JSON.stringify(data.arguments),
        status: 'loading',
      });
      break;
    case 'tool_end':
      settleThoughts(message, 'success');
      break;
    case 'agent_end':
      settleThoughts(message, 'success');
      message.loading = false;
      message.content = data.content ?? '';
      break;
    case 'error':
      settleThoughts(message, 'error');
      message.loading = false;
      message.content = `发生错误：${data.message ?? data}`;
      break;
  }
}

async function runAgent(session: ChatSession, text: string, message: ChatMessage) {
  const response = await fetch(API_URL, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message: text, thread_id: session.threadId }),
  });

  if (!response.ok || !response.body) throw new Error(`HTTP ${response.status}`);

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const chunks = buffer.split(SSE_BOUNDARY);
    buffer = chunks.pop() ?? '';
    for (const chunk of chunks) handleSseChunk(chunk, message);
  }
  if (buffer.trim()) handleSseChunk(buffer, message);
}

function handleSseChunk(chunk: string, message: ChatMessage) {
  let event = 'message';
  const dataLines: string[] = [];
  for (const line of chunk.split(/\r\n|\r|\n/)) {
    if (line.startsWith('event:')) event = line.slice(6).trim();
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim());
  }
  if (!dataLines.length) return;
  try {
    applyEvent(event, JSON.parse(dataLines.join('\n')), message);
  } catch {
    // 忽略无法解析的数据块
  }
}

async function handleSubmit(value?: string) {
  const text = (value ?? draft.value).trim();
  if (!text || running.value) return;

  draft.value = '';
  const session = currentSession.value ?? (await createSession());
  const userMessage: ChatMessage = { key: uid(), role: 'user', content: text, thoughts: [] };
  const aiMessage: ChatMessage = { key: uid(), role: 'ai', content: '', loading: true, thoughts: [] };
  session.messages.push(userMessage, aiMessage);
  if (session.label === '新会话') session.label = text.slice(0, 18);

  // push 后需从响应式数组中取回代理对象，直接改原始对象不会触发视图更新
  const target = session.messages[session.messages.length - 1] ?? aiMessage;

  await persistMessage(session, userMessage);
  await persistMeta(session);

  running.value = true;
  try {
    await runAgent(session, text, target);
  } catch (error: any) {
    settleThoughts(target, 'error');
    target.loading = false;
    target.content = `请求失败：${error?.message ?? error}`;
  } finally {
    target.loading = false;
    running.value = false;
    await persistMessage(session, target);
    await persistMeta(session);
  }
}

onMounted(async () => {
  if (hasStoreApi) {
    try {
      const metas = await window.api.sessions.list();
      sessions.value = await Promise.all(
        metas.map(async (meta) => ({
          key: meta.id,
          label: meta.title,
          threadId: meta.id,
          createdAt: meta.createdAt,
          messages: (await window.api.sessions.readMessages(meta.id)).map((message) => ({
            key: message.key,
            role: message.role,
            content: message.content,
            loading: false,
            thoughts: (message.thoughts ?? []) as ThoughtItem[],
          })),
        })),
      );
    } catch {
      sessions.value = [];
    }
  }

  const first = sessions.value[0];
  if (!first) await createSession();
  else activeKey.value = first.key;

  try {
    const home = await window.api.fs.homeDir();
    await setWorkingDir(home);
  } catch {
    workingDir.value = '';
  }
});
</script>

<template>
  <XProvider :locale="zhCN">
    <div class="layout">
      <aside class="sidebar">
        <div class="brand">
          <span class="brand-dot"></span>
          <span>Agent 工作台</span>
        </div>
        <Conversations
          class="conversations"
          :items="conversationItems"
          :active-key="activeKey"
          :creation="creation"
          :menu="conversationMenu"
          @active-change="handleActiveChange"
        />
      </aside>

      <main class="chat">
        <header class="chat-header">
          <div class="chat-title">{{ currentSession?.label ?? '新会话' }}</div>
          <div class="chat-status" :class="{ running }">
            {{ running ? 'Agent 正在工作…' : '就绪' }}
          </div>
        </header>

        <section class="chat-body">
          <Bubble.List
            v-if="currentSession?.messages.length"
            class="bubble-list"
            :roles="roles"
            :items="bubbleItems"
          >
            <template #content="{ item }">
              <div class="md-body" v-html="renderMarkdown(item.content)" />
            </template>
          </Bubble.List>
          <div v-else class="empty">
            <RobotOutlined class="empty-icon" />
            <p class="empty-title">开始新的对话</p>
            <p class="empty-desc">支持联网搜索与本地文件读写，直接描述你的需求即可。</p>
          </div>
        </section>

        <footer class="chat-footer">
          <Sender
            v-model:value="draft"
            :loading="running"
            :suffix="false"
            :auto-size="{ minRows: 2, maxRows: 6 }"
            placeholder="输入内容，Enter 发送"
            @submit="handleSubmit"
          >
            <template #footer="{ info }">
              <div class="sender-toolbar">
                <div class="sender-toolbar-left">
                  <Tooltip title="上传文件（待实现）">
                    <Button type="text" size="small">
                      <PaperClipOutlined />
                    </Button>
                  </Tooltip>
                  <Tooltip title="深度思考（待实现）">
                    <Button type="text" size="small">
                      <BulbOutlined />
                    </Button>
                  </Tooltip>
                  <Tooltip title="语音输入（待实现）">
                    <Button type="text" size="small">
                      <AudioOutlined />
                    </Button>
                  </Tooltip>
                </div>
                <div class="sender-toolbar-right">
                  <component :is="running ? info.components.LoadingButton : info.components.SendButton" />
                </div>
              </div>
            </template>
          </Sender>

          <div class="workspace">
            <button class="workspace-header" type="button" @click="showWorkspace = !showWorkspace">
              <FolderOutlined />
              <span class="workspace-label">工作目录</span>
              <span class="workspace-path">{{ workingDir || '未选择' }}</span>
              <DownOutlined class="workspace-arrow" :class="{ open: showWorkspace }" />
            </button>

            <div v-show="showWorkspace" class="workspace-body">
              <div class="workspace-actions">
                <Button size="small" :disabled="!hasFsApi" @click="chooseDirectory">选择目录</Button>
                <Button
                  size="small"
                  type="text"
                  :disabled="!hasFsApi || !workingDir"
                  @click="refreshWorkspace"
                >
                  刷新
                </Button>
                <span v-if="!hasFsApi" class="workspace-hint">仅桌面端可用</span>
              </div>
              <div class="workspace-tree">
                <Tree
                  v-if="treeData.length"
                  v-model:expanded-keys="expandedKeys"
                  :tree-data="treeData"
                  :load-data="onLoadData"
                />
                <div v-else class="workspace-empty">暂无目录内容</div>
              </div>
            </div>
          </div>
        </footer>
      </main>
    </div>
  </XProvider>
</template>

<style scoped>
.layout {
  display: flex;
  height: 100vh;
  overflow: hidden;
}

.sidebar {
  display: flex;
  flex-direction: column;
  width: 260px;
  flex-shrink: 0;
  padding: 16px 12px;
  border-inline-end: 1px solid #f0f0f0;
  background: #fafafa;
}

.brand {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 8px 16px;
  font-size: 15px;
  font-weight: 600;
}

.brand-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #1677ff;
}

.conversations {
  flex: 1;
  overflow-y: auto;
}

.chat {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
}

.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 24px;
  border-bottom: 1px solid #f0f0f0;
}

.chat-title {
  font-size: 15px;
  font-weight: 600;
}

.chat-status {
  font-size: 13px;
  color: #8c8c8c;
}

.chat-status.running {
  color: #1677ff;
}

.chat-body {
  flex: 1;
  min-height: 0;
  padding: 24px;
  display: flex;
  flex-direction: column;
}

.bubble-list {
  flex: 1;
  height: 100%;
}

/* Markdown 渲染样式（内容由 v-html 注入，需用 :deep 穿透作用域） */
.md-body {
  font-size: 14px;
  line-height: 1.7;
  word-break: break-word;
}

.md-body :deep(p) {
  margin: 0 0 8px;
}

.md-body :deep(p:last-child) {
  margin-bottom: 0;
}

.md-body :deep(h1),
.md-body :deep(h2),
.md-body :deep(h3),
.md-body :deep(h4) {
  margin: 12px 0 8px;
  font-weight: 600;
  line-height: 1.4;
}

.md-body :deep(h1) {
  font-size: 20px;
}

.md-body :deep(h2) {
  font-size: 18px;
}

.md-body :deep(h3) {
  font-size: 16px;
}

.md-body :deep(ul),
.md-body :deep(ol) {
  margin: 0 0 8px;
  padding-inline-start: 22px;
}

.md-body :deep(li) {
  margin: 2px 0;
}

.md-body :deep(code) {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 13px;
  background: rgba(0, 0, 0, 0.06);
  padding: 1px 5px;
  border-radius: 4px;
}

.md-body :deep(pre) {
  margin: 0 0 8px;
  padding: 12px;
  border-radius: 8px;
  background: #0d1117;
  color: #e6edf3;
  overflow-x: auto;
}

.md-body :deep(pre code) {
  background: transparent;
  padding: 0;
  color: inherit;
  font-size: 12.5px;
}

.md-body :deep(blockquote) {
  margin: 0 0 8px;
  padding: 4px 12px;
  border-inline-start: 3px solid #d9d9d9;
  color: #8c8c8c;
}

.md-body :deep(table) {
  margin: 0 0 8px;
  border-collapse: collapse;
  font-size: 13px;
}

.md-body :deep(th),
.md-body :deep(td) {
  border: 1px solid #e5e7eb;
  padding: 6px 10px;
}

.md-body :deep(a) {
  color: #1677ff;
}

.md-body :deep(img) {
  max-width: 100%;
}

.empty {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #8c8c8c;
}

.empty-icon {
  font-size: 40px;
  color: #bfbfbf;
}

.empty-title {
  margin: 16px 0 4px;
  font-size: 16px;
  color: #595959;
}

.empty-desc {
  margin: 0;
  font-size: 13px;
}

.chat-footer {
  padding: 16px 24px 24px;
  border-top: 1px solid #f0f0f0;
}

.sender-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 8px;
}

.sender-toolbar-left {
  display: flex;
  align-items: center;
  gap: 4px;
}

.sender-toolbar-right {
  display: flex;
  align-items: center;
}

.workspace {
  margin-top: 12px;
  border: 1px solid #f0f0f0;
  border-radius: 8px;
  overflow: hidden;
}

.workspace-header {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 8px 12px;
  border: none;
  background: #fafafa;
  cursor: pointer;
  font-size: 13px;
  color: #595959;
  text-align: start;
}

.workspace-label {
  font-weight: 500;
  color: #1f2329;
}

.workspace-path {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: #8c8c8c;
}

.workspace-arrow {
  transition: transform 0.2s;
}

.workspace-arrow.open {
  transform: rotate(180deg);
}

.workspace-body {
  padding: 8px;
}

.workspace-actions {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-bottom: 8px;
}

.workspace-hint {
  font-size: 12px;
  color: #bfbfbf;
}

.workspace-tree {
  max-height: 220px;
  overflow: auto;
}

.workspace-empty {
  padding: 16px;
  text-align: center;
  color: #bfbfbf;
  font-size: 13px;
}
</style>
