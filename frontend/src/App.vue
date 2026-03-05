<template>
  <div class="page">
    <div class="bg-grid"></div>
    <header class="header">
      <div class="header-kicker">MARKET INTELLIGENCE CONSOLE</div>
      <h1>通用资讯热点自动生成系统</h1>
      <p>本地 Web UI（Vue + Ant Design Vue）</p>
      <div class="header-strip">
        <span>定时执行</span>
        <span class="mono">{{ status.schedule_times?.join(", ") || "未配置" }}</span>
      </div>
    </header>

    <div class="grid">
      <section class="panel">
        <h2 class="panel-title">参数配置</h2>
        <div class="toolbar">
          <a-select
            v-model:value="config.manual_category"
            :options="categoryOptions"
            class="category-select"
            placeholder="选择类目"
          />
          <a-button class="action-btn glow" type="primary" :loading="saving" @click="saveConfig">保存配置</a-button>
          <a-button class="action-btn danger" type="primary" danger :loading="running" @click="runNow">立即生成</a-button>
          <a-button class="action-btn" :loading="switchingScheduler" @click="startScheduler">启动定时</a-button>
          <a-button class="action-btn" :loading="switchingScheduler" @click="stopScheduler">停止定时</a-button>
          <a-button class="action-btn" @click="refreshAll">刷新状态</a-button>
        </div>

        <a-form layout="vertical">
          <a-row :gutter="12">
            <a-col :span="12">
              <a-form-item label="Base URL">
                <a-input v-model:value="config.model.base_url" />
              </a-form-item>
            </a-col>
            <a-col :span="12">
              <a-form-item label="Model">
                <a-input v-model:value="config.model.model" />
              </a-form-item>
            </a-col>
          </a-row>

          <a-row :gutter="12">
            <a-col :span="12">
              <a-form-item label="API Key">
                <a-input-password v-model:value="config.model.api_key" />
              </a-form-item>
            </a-col>
            <a-col :span="6">
              <a-form-item label="Temperature">
                <a-input-number v-model:value="config.model.temperature" :step="0.1" :min="0" :max="2" style="width: 100%" />
              </a-form-item>
            </a-col>
            <a-col :span="6">
              <a-form-item label="Timeout(秒)">
                <a-input-number v-model:value="config.model.timeout_sec" :min="10" :max="180" style="width: 100%" />
              </a-form-item>
            </a-col>
          </a-row>

          <a-row :gutter="12">
            <a-col :span="8">
              <a-form-item label="执行时间（逗号分隔）">
                <a-input v-model:value="scheduleText" placeholder="09:00,11:30,15:00" />
              </a-form-item>
            </a-col>
            <a-col :span="8">
              <a-form-item label="抓取数量">
                <a-input-number v-model:value="config.fetch.top_n" :min="3" :max="30" style="width: 100%" />
              </a-form-item>
            </a-col>
            <a-col :span="8">
              <a-form-item label="输出目录">
                <a-input v-model:value="config.output_dir" />
              </a-form-item>
            </a-col>
          </a-row>

          <a-row :gutter="12">
            <a-col :span="16">
              <a-form-item label="启用类目（用于定时任务）">
                <a-select
                  v-model:value="config.categories_enabled"
                  :options="categoryOptions"
                  mode="multiple"
                  placeholder="请选择启用类目"
                />
              </a-form-item>
            </a-col>
            <a-col :span="8">
              <a-form-item label="手动生成默认类目">
                <a-select
                  v-model:value="config.manual_category"
                  :options="categoryOptions"
                  placeholder="请选择默认类目"
                />
              </a-form-item>
            </a-col>
          </a-row>

          <a-form-item label="系统提示词（文章要求：500字以内）">
            <a-textarea v-model:value="config.prompt_template" :rows="6" />
          </a-form-item>
        </a-form>
      </section>

      <section class="panel">
        <h2 class="panel-title">状态与结果</h2>
        <div class="status-grid">
          <div class="status-card">
            <div class="status-label">定时器状态</div>
            <a-tag :color="status.scheduler_running ? 'green' : 'default'">
              {{ status.scheduler_running ? "运行中" : "已停止" }}
            </a-tag>
          </div>
          <div class="status-card">
            <div class="status-label">当前任务</div>
            <a-tag :color="status.task_running ? 'orange' : 'blue'">
              {{ status.task_running ? "执行中" : "空闲" }}
            </a-tag>
          </div>
        </div>
        <div v-if="currentResult">
          <a-divider />
          <p class="title-line"><b>标题：</b>{{ currentResult.title }}</p>
          <p class="subtle">
            类目：{{ currentResult.category_label }} |
            触发：{{ currentResult.trigger }} |
            时间：{{ currentResult.timestamp }}
          </p>
          <p class="subtle">
            字数：{{ scriptLength }}
            <span v-if="scriptLength > 500" style="color: #cf1322">(超过500字)</span>
          </p>
          <div class="script-box">{{ currentResult.script }}</div>
          <p class="subtle">标签：{{ (currentResult.tags || []).join(" ") }}</p>
          <p class="subtle">配图文案：{{ currentResult.image_caption }}</p>
          <p class="mono subtle">TXT: {{ currentResult.text_path }}</p>
          <p class="mono subtle">JSON: {{ currentResult.json_path }}</p>
          <p class="mono subtle">PNG: {{ currentResult.image_path || "未生成" }}</p>
          <a-image
            v-if="imagePreviewUrl"
            :src="imagePreviewUrl"
            :width="320"
            style="margin-top: 10px; border: 1px solid #d6dde8; border-radius: 10px"
          />
        </div>
        <div v-else class="subtle">暂无生成结果</div>
      </section>
    </div>

    <section class="panel">
      <h2 class="panel-title">运行日志</h2>
      <div class="log-box mono">{{ logs.join("\n") || "暂无日志" }}</div>
    </section>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from "vue";
import { message } from "ant-design-vue";
import axios from "axios";

const api = axios.create({
  baseURL: "/api",
  timeout: 60000
});

const config = reactive({
  schedule_times: ["09:00", "11:30", "15:00"],
  categories_enabled: ["stock", "sports", "ai", "webnovel"],
  manual_category: "stock",
  output_dir: "output",
  prompt_template: "",
  model: {
    base_url: "https://open.bigmodel.cn/api/paas/v4",
    api_key: "",
    model: "glm-4-plus",
    temperature: 0.6,
    timeout_sec: 90
  },
  fetch: {
    top_n: 12
  },
  image: {
    width: 1080,
    height: 1440,
    title_color: "#111111",
    text_color: "#1d1d1f",
    accent_color: "#d93a1d",
    background_top: "#fff8e8",
    background_bottom: "#f5f7fa"
  }
});

const scheduleText = ref("09:00,11:30,15:00");
const categoryOptions = ref([]);
const status = reactive({
  scheduler_running: false,
  task_running: false,
  schedule_times: [],
  categories_enabled: [],
  manual_category: "stock"
});
const logs = ref([]);
const latestResult = ref(null);
const latestResults = ref({});
const saving = ref(false);
const running = ref(false);
const switchingScheduler = ref(false);

const currentResult = computed(() => {
  const current = latestResults.value?.[config.manual_category];
  if (current) return current;
  return latestResult.value;
});

const scriptLength = computed(() => (currentResult.value?.script || "").length);
const imagePreviewUrl = computed(() => {
  const imagePath = currentResult.value?.image_path || "";
  if (!imagePath) return "";
  const chunks = imagePath.replaceAll("\\", "/").split("/");
  const filename = chunks[chunks.length - 1] || "";
  return filename ? `/api/output/${filename}` : "";
});

let pollTimer = null;

function assignConfig(nextConfig) {
  config.schedule_times = nextConfig.schedule_times || [];
  config.categories_enabled = nextConfig.categories_enabled || [];
  config.manual_category = nextConfig.manual_category || "stock";
  config.output_dir = nextConfig.output_dir || "output";
  config.prompt_template = nextConfig.prompt_template || "";
  config.model = { ...config.model, ...(nextConfig.model || {}) };
  config.fetch = { ...config.fetch, ...(nextConfig.fetch || {}) };
  config.image = { ...config.image, ...(nextConfig.image || {}) };
  scheduleText.value = (config.schedule_times || []).join(",");
}

function parseScheduleTimes() {
  return scheduleText.value
    .replaceAll("，", ",")
    .split(",")
    .map((v) => v.trim())
    .filter((v) => v.length > 0);
}

async function loadConfig() {
  const { data } = await api.get("/config");
  assignConfig(data);
}

async function loadCategories() {
  const { data } = await api.get("/categories");
  categoryOptions.value = data.items || [];
}

async function loadStatus() {
  const { data } = await api.get("/status");
  status.scheduler_running = data.scheduler_running;
  status.task_running = data.task_running;
  status.schedule_times = data.schedule_times || [];
  status.categories_enabled = data.categories_enabled || [];
  status.manual_category = data.manual_category || "stock";
  latestResult.value = data.latest_result || null;
  latestResults.value = data.latest_results || {};
}

async function loadLogs() {
  const { data } = await api.get("/logs", { params: { limit: 300 } });
  logs.value = data.items || [];
}

async function refreshAll() {
  try {
    await Promise.all([loadCategories(), loadConfig(), loadStatus(), loadLogs()]);
  } catch (err) {
    message.error(err?.response?.data?.detail || err.message || "刷新失败");
  }
}

async function saveConfig() {
  const times = parseScheduleTimes();
  if (times.length === 0) {
    message.error("请至少填写一个执行时间");
    return false;
  }
  if (!config.categories_enabled?.length) {
    message.error("请至少启用一个类目");
    return false;
  }
  if (!config.categories_enabled.includes(config.manual_category)) {
    config.manual_category = config.categories_enabled[0];
  }
  saving.value = true;
  try {
    const payload = {
      ...config,
      schedule_times: times
    };
    const { data } = await api.put("/config", payload);
    assignConfig(data);
    message.success("配置已保存");
    await loadStatus();
    await loadLogs();
    return true;
  } catch (err) {
    message.error(err?.response?.data?.detail || err.message || "保存失败");
    return false;
  } finally {
    saving.value = false;
  }
}

async function runNow() {
  running.value = true;
  try {
    const ok = await saveConfig();
    if (!ok) return;
    const { data } = await api.post("/run-now", null, {
      params: { category: config.manual_category }
    });
    latestResult.value = data;
    latestResults.value = { ...latestResults.value, [data.category]: data };
    message.success("生成完成");
    await loadStatus();
    await loadLogs();
  } catch (err) {
    message.error(err?.response?.data?.detail || err.message || "执行失败");
  } finally {
    running.value = false;
  }
}

async function startScheduler() {
  switchingScheduler.value = true;
  try {
    const ok = await saveConfig();
    if (!ok) return;
    const { data } = await api.post("/scheduler/start");
    status.scheduler_running = data.scheduler_running;
    status.task_running = data.task_running;
    message.success("定时器已启动");
    await loadLogs();
  } catch (err) {
    message.error(err?.response?.data?.detail || err.message || "启动失败");
  } finally {
    switchingScheduler.value = false;
  }
}

async function stopScheduler() {
  switchingScheduler.value = true;
  try {
    const { data } = await api.post("/scheduler/stop");
    status.scheduler_running = data.scheduler_running;
    status.task_running = data.task_running;
    message.success("定时器已停止");
    await loadLogs();
  } catch (err) {
    message.error(err?.response?.data?.detail || err.message || "停止失败");
  } finally {
    switchingScheduler.value = false;
  }
}

onMounted(async () => {
  await refreshAll();
  pollTimer = window.setInterval(async () => {
    await loadStatus();
    await loadLogs();
  }, 8000);
});

onBeforeUnmount(() => {
  if (pollTimer) {
    window.clearInterval(pollTimer);
  }
});
</script>
