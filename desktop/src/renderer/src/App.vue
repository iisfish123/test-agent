<script setup lang="ts">
const features = [
  "Electron desktop shell",
  "Vue 3 renderer",
  "Vite-powered development",
  "Ready to connect with app/engine"
];
</script>

<template>
  <main class="app-shell">
    <section class="hero">
      <p class="eyebrow">test-agent desktop</p>
      <h1>Agent 桌面端入口已就绪</h1>
      <p class="description">
        当前桌面端已经使用 Electron、Vue3、Vite 和 TypeScript 初始化。下一步可以接入
        app/engine 执行引擎，构建可视化 Agent 工作台。
      </p>
    </section>

    <section class="cards">
      <article
        v-for="feature in features"
        :key="feature"
        class="card"
      >
        {{ feature }}
      </article>
    </section>
  </main>
</template>
