# 按操作追踪代码

- 拖入音频 → [App.importFiles](frontend/src/App.tsx) 校验文件 → [useAudioPlayer](frontend/src/player/useAudioPlayer.ts) 创建独立 Audio，媒体事件更新底部进度。换文件时旧元素卸载，倍速保留。
- 点击本地识别 → [LocalAsr.start](frontend/src/asr/LocalAsr.tsx) → [transcribe](backend/app/main.py) → [TaskManager.run](backend/app/tasks.py) 启动 [worker](backend/app/asr/worker.py) → [LocalProvider.transcribe](backend/app/asr/local.py) 逐段返回 [ProviderEvent](backend/app/asr/base.py)。poll 读取快照，current 拦截迟到的结果。
- 收到 segment → [split_sentences](backend/app/transcript.py) 按词时间切分 → Task.snapshot 返回 sentences。片段边界也会断句，以免后续增量改写已发布的区间。
- 点击原文 → [Transcript](frontend/src/asr/Transcript.tsx) 调用 seek 并解除循环。toggleLoop 保存句子区间，useAudioPlayer 在句尾回跳。高亮和滚动通过 currentTime 找到 active 行。
- 识别完成 → [parse_exam](backend/app/exam.py) 先区分正文预告与听后回顾，再检查题号序列 → LocalAsr.onExam 更新 [Navigation](frontend/src/Navigation.tsx)。questionTimes 只收集有时间的播报，供 Transcript 切题。
- 勾选自动识别 → LocalAsr.remember 保存浏览器偏好 → 下次导入重新挂载面板 → start 等 previousCleanup 释放单任务槽，再检查 current，避免连续换文件时启动中间文件。
- 再次导入 → transcribe 在写临时音频时同步计算 SHA-256 → TaskManager.start 调用 [Cache.restore](backend/app/cache.py)。只变更解析器版本时直接对已存句子重新解析，无需启动推理进程。
- 校正起点 → Navigation.correct → [correct_start](backend/app/main.py) 写入 corrections 表 → corrected_exam 在自动结果副本上覆盖起点。恢复自动时仅删除对应修正。
- 取消识别 → LocalAsr 的 cancel 停止轮询并发 DELETE → TaskManager.cancel 终止进程 → run 的 finally 回收临时音频。
