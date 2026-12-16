// 从 importFiles 看一次导入：文件交给播放器，递增的 key 让旧识别面板卸载并取消任务。
import { useEffect, useRef, useState } from 'react'
import type { DragEvent } from 'react'
import { useAudioPlayer } from './player/useAudioPlayer'
import { PlayerControls } from './player/PlayerControls'
import { CacheSettings } from './CacheSettings'
import { Navigation, type Exam } from './Navigation'
import { LocalAsr } from './asr/LocalAsr'

type Connection = 'checking' | 'connected' | 'unavailable'

export default function App() {
  const [exam, setExam] = useState<Exam | null>(null)
  const [connection, setConnection] = useState<Connection>('checking')
  const [file, setFile] = useState<File | null>(null)
  const [importId, setImportId] = useState(0)
  const [importError, setImportError] = useState('')
  const [dragging, setDragging] = useState(false)
  const dragDepth = useRef(0)
  const fileInput = useRef<HTMLInputElement>(null)
  const player = useAudioPlayer(file)

  function importFiles(files: FileList) {
    if (files.length !== 1) {
      setImportError('请每次选择一个音频文件，当前音频保持不变。')
      return
    }
    const next = files[0]
    if (!next.size) {
      setImportError('此文件为空，请选择有效音频。')
      return
    }
    if (!next.type.startsWith('audio/') && !/\.(mp3|wav|m4a|flac|ogg|aac|opus|webm)$/i.test(next.name)) {
      setImportError('请选择音频文件，例如 MP3、WAV、M4A 或 FLAC。')
      return
    }
    setImportError('')
    setExam(null)
    setFile(next)
    setImportId(value => value + 1)
  }

  function isFileDrag(event: DragEvent) {
    return event.dataTransfer.types.includes('Files')
  }

  useEffect(() => {
    const controller = new AbortController()
    const timeout = window.setTimeout(() => controller.abort(), 5000)
    let active = true

    async function checkBackend() {
      try {
        const response = await fetch('/api/health', { signal: controller.signal })
        if (!response.ok) throw new Error('Health check failed')
        const data: unknown = await response.json()
        if (typeof data !== 'object' || data === null || !('status' in data) || data.status !== 'ok') {
          throw new Error('Unexpected health response')
        }
        if (active) setConnection('connected')
      } catch {
        if (active) setConnection('unavailable')
      } finally {
        window.clearTimeout(timeout)
      }
    }

    void checkBackend()
    return () => {
      active = false
      window.clearTimeout(timeout)
      controller.abort()
    }
  }, [])

  return (
    <div className={`app${dragging ? ' dragging' : ''}`}
      onDragEnter={(event) => {
        if (!isFileDrag(event)) return
        event.preventDefault()
        dragDepth.current += 1
        setDragging(true)
      }}
      onDragOver={(event) => {
        if (!isFileDrag(event)) return
        event.preventDefault()
        event.dataTransfer.dropEffect = 'copy'
      }}
      onDragLeave={(event) => {
        if (!isFileDrag(event)) return
        dragDepth.current = Math.max(0, dragDepth.current - 1)
        if (dragDepth.current === 0) setDragging(false)
      }}
      onDrop={(event) => {
        if (!isFileDrag(event)) return
        event.preventDefault()
        dragDepth.current = 0
        setDragging(false)
        importFiles(event.dataTransfer.files)
      }}
    >
      <header className="topbar">
        <div className="file-info">
          <h1>English Listening</h1>
          <div className="filename" title={file?.name}>{file ? `${file.name} · ${(file.size / 1024 / 1024).toFixed(1)} MB` : '本地英语听力播放器'}</div>
        </div>
        <input ref={fileInput} className="file-input" type="file"
          aria-label="选择音频文件" accept="audio/*,.mp3,.wav,.m4a,.flac,.ogg,.aac,.opus,.webm"
          onChange={(event) => {
            if (event.target.files?.length) importFiles(event.target.files)
            event.target.value = ''
          }}
        />
        <button onClick={() => fileInput.current?.click()}>打开音频</button>
        <CacheSettings />
        <span className="connection" role="status">
          {connection === 'checking' && '正在连接本地服务…'}
          {connection === 'connected' && '本地服务已连接'}
          {connection === 'unavailable' && '本地服务未连接 · 基础播放仍可用'}
        </span>
      </header>
      {importError && <div className="import-error error" role="alert">{importError}</div>}
      <main className="workspace">
        <aside aria-label="听力导航">
          <h2>听力导航</h2>
          {exam ? <Navigation key={exam.taskId} exam={exam} player={player} onChange={setExam} /> : <p>识别完成后显示四级材料与题号。</p>}
        </aside>
        <section className="transcript" aria-labelledby="transcript-title">
          <h2 id="transcript-title">听力原文</h2>
          {file ? <LocalAsr key={importId} file={file} player={player} exam={exam} onExam={setExam} /> : <div className="empty-state">
            <p className="empty-title">拖入一段听力</p>
            <p>将音频拖到窗口中，或点击“打开音频”。</p>
            <p>MP3 / WAV / M4A / FLAC · 每次一个文件</p>
            <p>基础播放无需识别；本地识别仅将音频传至本机后端。</p>
          </div>}
        </section>
      </main>
      <PlayerControls player={player} hasFile={Boolean(file)} />
      {dragging && <div className="drop-overlay">松开以载入音频</div>}
    </div>
  )
}
