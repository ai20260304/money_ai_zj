# 股市热点自动生成系统（本地 Web UI）

## 架构
- 后端：Python + FastAPI（定时调度、热点抓取、模型生成、图文落盘）
- 前端：Vue 3 + Ant Design Vue（本地浏览器交互）

## 功能
- 每天定时执行（默认 `09:00`、`11:30`、`15:00`，可在 UI 修改）。
- 支持四个类目：`股市`、`体育`、`AI热点`、`最热网文`。
- 定时任务可按配置对多个类目批量生成；手动执行可指定单个类目。
- 按时段自动切换资讯语义：股市使用 `盘前/盘中/盘后`，其它类目使用 `早间/午间/晚间`。
- 自动抓取热点：股市使用东方财富接口，其他类目使用新闻聚合热点。
- 调用可配置模型（OpenAI 兼容协议）自动生成文章。
- 文章长度规则：`500字以内`。
- 自动生成文本、JSON、配图 PNG，并在页面展示最新结果与日志。

## 目录
- `core/`：抓取、生成、渲染、调度核心模块
- `web_backend/`：FastAPI 服务
- `frontend/`：Vue + Ant Design Vue 前端
- `output/`：每次任务的产物文件

## 后端启动
```powershell
cd d:\wordshow
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run_web.py
```
后端默认地址：`http://127.0.0.1:8000`

## 前端启动
```powershell
cd d:\wordshow\frontend
npm install
npm run dev
```
前端默认地址：`http://127.0.0.1:5173`  
已在 `vite.config.js` 配置 `/api -> http://127.0.0.1:8000` 代理。

## 页面操作
1. 填写模型参数（`Base URL`、`API Key`、`Model`）。
2. 设置执行时间与抓取数量。
3. 点击“保存配置”。
4. 点击“立即生成”做手动测试。
5. 点击“启动定时”进入自动模式。

## 产物文件
每次执行会写入 `output/`：
- `YYYYMMDD_HHMMSS_headline.txt`
- `YYYYMMDD_HHMMSS_headline.json`
- `YYYYMMDD_HHMMSS_headline.png`

## 说明
- 如果未配置 `API Key`，系统会自动使用本地降级策略生成文案。
- 原桌面版 `tkinter` 入口文件 `main.py` 保留在仓库中，但当前推荐使用 Web UI。
