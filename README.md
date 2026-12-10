# English Listening

本地英语听力增强播放器，第一版面向 CET-4。采用 React + TypeScript + Vite、Python + FastAPI，MIT 开源。

## 当前进度

已完成前后端骨架和基础播放器：文件选择、窗口内拖放、播放/暂停、进度拖动、当前时间/总时长、前后 5 秒、换文件时释放旧音频资源，以及异常文件提示。界面随系统切换浅色/深色。

**尚未实现 ASR、考试解析、原文交互、缓存、快捷键、倍速和手动主题设置。** 页面不包含模拟识别结果。后续按可独立验证的小步交付。

## 基础播放使用

1. 点击“打开音频”选择文件，或将一个音频文件拖入窗口。
2. 读取音频元数据后即可点击“播放”，不自动发声，也不等待后端或语音识别。
3. 拖动底部进度条跳转；使用“−5 秒”“+5 秒”微调位置。
4. 导入新文件会停止旧音频并从零开始；空文件、非音频文件或一次拖入多个文件会被拒绝，保留当前音频。编码损坏或无法解码则显示错误，可重新选择文件恢复。

音频通过浏览器本地 Object URL 播放，本步骤不上传文件、不保存音频副本或播放进度。仅启动前端也能使用基础播放；后端连接状态不影响播放器。

文件选择器接受 MP3、WAV、M4A、FLAC 等格式，实际解码取决于浏览器与文件编码。**目前仅实测 PCM WAV，尚未验证其他格式，尚未实现后端转码兜底。** 不支持的编码会明确报错。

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

基础播放验证（2026-12-10）：在 Microsoft Edge 158 无界面浏览器中使用本机生成的 6/8/12 秒 PCM WAV，验证实际解码与播放时间推进、暂停、跳转及边界、结束重播、播放中换文件、重复选择同一文件、拖放、空/损坏/非音频/多文件处理、Object URL 回收、无后端播放和无 JavaScript 运行错误。检查了浅色/深色桌面截图及窄屏横向溢出。生成音频与临时验证工具位于被 Git 忽略的 `.local/verify`，不是产品依赖。

可手动复查：选择一段本机 WAV，播放后暂停，拖动进度条并尝试前后 5 秒；播放中换文件应停止旧音频并归零；将文本文件或两个文件一起拖入，当前音频应保留；选择损坏的音频应显示错误。以上验证不等同于真实 CET-4 音频或听感验收，后续仍需完成。

## 模块边界与后续步骤

- `frontend/src`：播放与界面；通用播放器不包含四级规则。
- `backend/app`：本地 HTTP 服务；后续加入独立 ASR Provider、原文标准化、Exam Parser 和 SQLite 存储。
- ASR 与播放独立，识别失败不得阻断播放。
- 自动索引与手动修正分别存储，定位不可靠时不生成猜测时间戳。
- 不永久保存原始音频，不记录播放历史或学习记录。

后续按小步继续完善播放器，再接入 ASR；每步验证后暂停，由用户提交。

技术文档：[Vite](https://vite.dev/guide/)、[FastAPI](https://fastapi.tiangolo.com/tutorial/first-steps/)。
