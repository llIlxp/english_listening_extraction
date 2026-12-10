# English Listening

本地英语听力增强播放器，第一版面向 CET-4。采用 React + TypeScript + Vite、Python + FastAPI，MIT 开源。

## 当前进度

第 1 个开发小步：可运行的前后端骨架、单页面布局、本地服务健康检查。

**尚未实现音频导入、播放、ASR、考试解析和缓存。** 页面不包含模拟识别结果。后续按可独立验证的小步交付。

## 开发环境

- Node.js 22.12+（本次使用 24）
- 标准 CPython 3.13（本次环境；faster-whisper 兼容性将在识别阶段单独验证）
- Windows PowerShell

以下命令从项目根目录执行。无需激活 Python 虚拟环境。

### 首次安装

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.lock.txt
npm --prefix frontend ci
```

### 启动

第一个终端启动后端：

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```

第二个终端启动前端：

```powershell
npm --prefix frontend run dev
```

在 Edge 打开 <http://127.0.0.1:5173>。页面右上角应显示“本地服务已连接”。两个服务都仅监听 loopback；前端通过 Vite 将 `/api` 转发至本地后端，不需要开放跨域访问。按 Ctrl+C 停止各终端中的服务。

### 验证

```powershell
npm --prefix frontend run build
Invoke-RestMethod http://127.0.0.1:8000/api/health
Invoke-RestMethod http://127.0.0.1:5173/api/health
```

构建包含 TypeScript 严格类型检查；两个健康检查均应返回 `status: ok`。`vite preview` 仅用于查看静态构建，不包含开发服务器的 API 代理，完整联调请使用 `npm run dev`。

## 模块边界与后续步骤

- `frontend/src`：播放与界面；通用播放器不包含四级规则。
- `backend/app`：本地 HTTP 服务；后续加入独立 ASR Provider、原文标准化、Exam Parser 和 SQLite 存储。
- ASR 与播放独立，识别失败不得阻断播放。
- 自动索引与手动修正分别存储，定位不可靠时不生成猜测时间戳。
- 不永久保存原始音频，不记录播放历史或学习记录。

下一小步：本地文件选择与拖入、立即播放、暂停、进度控制、前后 5 秒。

技术文档：[Vite](https://vite.dev/guide/)、[FastAPI](https://fastapi.tiangolo.com/tutorial/first-steps/)。
