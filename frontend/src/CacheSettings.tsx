import { useRef, useState } from 'react'

export function CacheSettings() {
  const dialog = useRef<HTMLDialogElement>(null)
  const [message, setMessage] = useState('')

  async function update(clear = false) {
    setMessage('正在读取…')
    try {
      const response = await fetch('/api/cache', { method: clear ? 'DELETE' : 'GET' })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail)
      setMessage((clear ? '已清空。' : '') + '本机结果数据库 ' + (data.bytes / 1048576).toFixed(2) + ' MB')
    } catch (error) {
      setMessage(error instanceof Error ? error.message : '本地服务不可用')
    }
  }

  return <>
    <button onClick={() => { dialog.current?.showModal(); void update() }}>设置</button>
    <dialog ref={dialog} aria-label="设置">
      <h2>本地缓存</h2>
      <p role="status">{message}</p>
      <p>仅清除识别原文和自动索引，保留手动修正和模型文件。</p>
      <div className="asr-controls">
        <button onClick={() => { if (confirm('清空所有识别缓存？')) void update(true) }}>清空识别缓存</button>
        <button onClick={() => dialog.current?.close()}>关闭</button>
      </div>
    </dialog>
  </>
}
