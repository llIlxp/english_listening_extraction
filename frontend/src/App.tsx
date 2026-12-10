import { useEffect, useState } from 'react'

type Connection = 'checking' | 'connected' | 'unavailable'

export default function App() {
  const [connection, setConnection] = useState<Connection>('checking')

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
    <div className="app">
      <header className="topbar">
        <h1>English Listening</h1>
        <span className="connection" role="status">
          {connection === 'checking' && '正在连接本地服务…'}
          {connection === 'connected' && '本地服务已连接'}
          {connection === 'unavailable' && '本地服务未连接，请启动后端后刷新'}
        </span>
      </header>
      <main className="workspace">
        <aside aria-label="听力导航">
          <h2>听力导航</h2>
          <p>识别后的材料与题号将在这里显示。</p>
        </aside>
        <section className="transcript" aria-labelledby="transcript-title">
          <h2 id="transcript-title">听力原文</h2>
          <div className="empty-state">
            <p className="empty-title">从一段听力开始</p>
            <p>项目骨架已就绪，下一步接入本地音频播放。</p>
          </div>
        </section>
      </main>
      <footer className="player" aria-label="播放器状态">尚未载入音频</footer>
    </div>
  )
}
