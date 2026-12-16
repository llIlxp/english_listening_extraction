// 分组、定位与证据来自解析器。没有时间的入口保持可见，但禁止跳转。
import { useState } from 'react'
import { formatTime, type useAudioPlayer } from './player/useAudioPlayer'

type Entry = { source: string; label: string; ranges: { start: number; end: number }[]; status: string; evidence: string }
export type Exam = { taskId: string; kind: string; sections: { title: string; materials: (Entry & { questions: Entry[] })[] }[] }

export function questionTimes(exam?: Exam | null) {
  return exam?.sections.flatMap(section => section.materials.flatMap(material =>
    material.questions.flatMap(question => question.ranges.map(range => range.start))
  )).sort((a, b) => a - b) ?? []
}

export function Navigation({ exam, player, onChange }: {
  exam: Exam
  player: ReturnType<typeof useAudioPlayer>
  onChange: (update: (current: Exam | null) => Exam | null) => void
}) {
  const [editing, setEditing] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  async function correct(label: string, start: number | null) {
    setSaving(true)
    setError('')
    try {
      const response = await fetch('/api/asr/tasks/' + exam.taskId + '/correction', {
        method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ label, start }), signal: AbortSignal.timeout(10000),
      })
      if (!response.ok) throw new Error()
      const updated = await response.json()
      // 保存期间可能已换文件或重新识别，不能用旧索引替换新任务。
      onChange(current => current?.taskId === exam.taskId ? { ...updated, taskId: exam.taskId } : current)
    } catch {
      setError('保存失败，请检查本地服务并重新载入识别结果。')
    } finally {
      setSaving(false)
    }
  }

  function entry(item: Entry) {
    const range = item.ranges[0]
    return <div key={item.label}>
      <button disabled={!range || !player.ready} title={item.evidence} onClick={() => player.seek(range.start)}>
        {item.label} <small>{range && formatTime(range.start)} {item.status}</small>
      </button>
      {editing && <div className="correction">
        <button disabled={saving || !player.ready} aria-label={'设置' + item.label + '起点'}
          onClick={() => void correct(item.label, player.currentTime)}>设为当前</button>
        {item.source === 'manual' && <button disabled={saving} aria-label={'恢复' + item.label + '自动定位'}
          onClick={() => void correct(item.label, null)}>恢复自动</button>}
      </div>}
    </div>
  }
  return <nav className="exam" aria-label={exam.kind}>
    <button aria-pressed={editing} onClick={() => setEditing(!editing)}>{editing ? '完成校正' : '校正起点'}</button>
    {editing && <p>暂停在目标位置，点击对应项下的“设为当前”。修改自动保存到本机。</p>}
    {error && <p role="alert" className="error">{error}</p>}
    {exam.sections.map(section => <div key={section.title}>
      <h3>{section.title}</h3>
      {section.materials.map(material => <div className="material" key={material.label}>
        {entry(material)}
        {material.questions.map(entry)}
      </div>)}
    </div>)}
  </nav>
}
