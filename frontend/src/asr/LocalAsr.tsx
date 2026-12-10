import { useEffect, useRef, useState } from 'react'
import { formatTime } from '../player/useAudioPlayer'

type Segment = { start: number; end: number; text: string; words: { start: number; end: number; text: string; confidence: number | null }[] }
type Task = { id: string; status: 'uploading' | 'running' | 'completed' | 'cancelled' | 'failed'; message: string; segments: Segment[] }
type Run = { id: string; stopped: boolean; upload?: Promise<Response>; timer?: number }

async function readResponse(response: Response): Promise<Task> {
  if (!response.ok) {
    const data = await response.json().catch(() => null)
    throw new Error(typeof data?.detail === 'string' ? data.detail : `本地识别请求失败（${response.status}），请确认后端已启动。`)
  }
  return response.json()
}

async function cancel(run: Run) {
  run.stopped = true
  window.clearTimeout(run.timer)
  const remove = () => fetch(`/api/asr/tasks/${run.id}`, { method: 'DELETE', keepalive: true, signal: AbortSignal.timeout(15000) })
  // Cancellation can race the upload reaching the server. Repeat after upload
  // finishes, so a late POST cannot leave an orphan inference task running.
  await remove().catch(() => undefined)
  if (run.upload) await run.upload.catch(() => undefined)
  const result = await remove()
  if (!result.ok && result.status !== 404) throw new Error('取消失败，请检查本地服务。')
}

export function LocalAsr({ file }: { file: File }) {
  const [models, setModels] = useState<string[]>(['tiny.en', 'base.en', 'small.en', 'medium.en'])
  const [model, setModel] = useState('small.en')
  const [task, setTask] = useState<Task | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [cancelling, setCancelling] = useState(false)
  const runRef = useRef<Run | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    void fetch('/api/asr/models', { signal: controller.signal }).then(r => r.ok ? r.json() : null)
      .then(data => { if (!controller.signal.aborted && Array.isArray(data?.models)) setModels(data.models) })
      .catch(() => undefined)
    const onPageHide = () => { if (runRef.current) void cancel(runRef.current).catch(() => undefined) }
    window.addEventListener('pagehide', onPageHide)
    return () => {
      controller.abort()
      window.removeEventListener('pagehide', onPageHide)
      if (runRef.current) void cancel(runRef.current).catch(() => undefined)
    }
  }, [])

  async function start() {
    if (busy) return
    if (file.size > 300 * 1024 * 1024) {
      setError('本地识别暂限 300 MB 以内，基础播放仍可使用。')
      return
    }
    const run: Run = { id: crypto.randomUUID(), stopped: false }
    runRef.current = run
    setBusy(true)
    setError('')
    setTask({ id: run.id, status: 'uploading', message: '正在将音频传至本机后端…', segments: [] })
    const current = () => runRef.current === run && !run.stopped

    async function poll() {
      try {
        const result = await readResponse(await fetch(`/api/asr/tasks/${run.id}`, { signal: AbortSignal.timeout(15000) }))
        if (!current()) return
        setTask(result)
        if (result.status === 'running' || result.status === 'uploading') run.timer = window.setTimeout(poll, 800)
        else setBusy(false)
      } catch (cause) {
        if (!current()) return
        setError(cause instanceof Error ? cause.message : '读取识别任务失败。')
        void cancel(run).catch(() => undefined)
        setBusy(false)
      }
    }

    try {
      run.upload = fetch(`/api/asr/tasks/${run.id}?model=${encodeURIComponent(model)}`, {
        method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: file,
        signal: AbortSignal.timeout(120000),
      })
      const result = await readResponse(await run.upload)
      if (!current()) { void cancel(run).catch(() => undefined); return }
      setTask(result)
      await poll()
    } catch (cause) {
      if (!current()) return
      setError(cause instanceof Error ? cause.message : '识别启动失败，请检查后端。')
      void cancel(run).catch(() => undefined)
      setBusy(false)
    }
  }

  async function stop() {
    const run = runRef.current
    if (!run) return
    setCancelling(true)
    try {
      await cancel(run)
      if (runRef.current !== run) return
      setTask(previous => previous ? { ...previous, status: 'cancelled', message: '识别已取消，已返回片段仅供参考。' } : null)
    } catch {
      setError('未能确认取消，请检查本地服务；基础播放仍可使用。')
    } finally {
      if (runRef.current === run) { setBusy(false); setCancelling(false) }
    }
  }

  return (
    <div className="asr-panel">
      <div className="asr-controls">
        <label>本地模型 <select aria-label="本地识别模型" value={model} disabled={busy} onChange={e => setModel(e.target.value)}>
          {models.map(name => <option key={name} value={name}>{name}{name === 'small.en' ? '（推荐）' : ''}</option>)}
        </select></label>
        <button disabled={busy} onClick={() => void start()}>{task ? '重新识别' : '开始本地识别'}</button>
        {busy && <button disabled={cancelling} onClick={() => void stop()}>{cancelling ? '正在取消…' : '取消识别'}</button>}
      </div>
      <p className="asr-note">首次使用所选模型需要联网下载，下载后可离线识别。音频仅传至本机后端，使用 CPU / INT8；不开始识别也可正常播放。</p>
      <p className="asr-note">以下原文由 ASR 生成，可能与官方原文不同。目前显示识别片段及时间范围，尚未精确分句或解析题号。</p>
      {task && <p role="status">{task.message}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {task?.status === 'failed' && <p className="error" role="alert">识别失败，可检查原因后重新识别。音频播放不受影响。</p>}
      <ol className="asr-segments" aria-label="识别片段">
        {task?.segments.map((segment, index) => <li key={index}>
          <span className="segment-time">{formatTime(segment.start)}–{formatTime(segment.end)}</span>
          <span lang="en">{segment.text}</span>
        </li>)}
      </ol>
    </div>
  )
}
