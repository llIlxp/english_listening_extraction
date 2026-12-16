// 原文只观察播放位置。所有人工跳转都经过播放器 seek，从而退出旧循环。
import { useEffect, useRef, useState } from 'react'
import { formatTime, type useAudioPlayer } from '../player/useAudioPlayer'
import { usePlayerShortcuts } from '../player/usePlayerShortcuts'

function timestamp(seconds: number) {
  const hundredths = Math.round(seconds * 100)
  return formatTime(hundredths / 100) + '.' + String(hundredths % 100).padStart(2, '0')
}

export type Sentence = { start: number; end: number; text: string; coarse: boolean }

export function Transcript({ rows, player, questions }: { questions: number[]; rows: Sentence[]; player: ReturnType<typeof useAudioPlayer> }) {
  const [hidden, setHidden] = useState(false)
  const [follow, setFollow] = useState(true)
  const list = useRef<HTMLOListElement>(null)
  const time = player.currentTime
  const active = rows.findIndex(row => row.start <= time && time < row.end)
  const current = rows[active]
  const previous = rows.reduce<Sentence | undefined>((last, row) => row.start < (current?.start ?? time) ? row : last, undefined)
  const next = rows.find(row => row.start > time)
  const questionIndex = questions.findIndex(start => start > time)
  const nextQuestion = questions[questionIndex]
  const previousQuestion = questions[(questionIndex < 0 ? questions.length : questionIndex) - 2]
  const canLoop = current && !current.coarse && current.end > current.start

  function toggleLoop() {
    if (player.loop) player.setLoop(null)
    else if (canLoop) player.setLoop(current)
  }

  usePlayerShortcuts(player, key => {
    if (key === 'ArrowUp' && previous) player.seek(previous.start)
    if (key === 'ArrowDown' && next) player.seek(next.start)
    if (key === '[' && previousQuestion !== undefined) player.seek(previousQuestion)
    if (key === ']' && nextQuestion !== undefined) player.seek(nextQuestion)
    if (key === 'r') toggleLoop()
    if (key === 'h') setHidden(value => !value)
  })

  useEffect(() => {
    const box = list.current
    const row = box?.children[active] as HTMLElement | undefined
    if (!box || !row || !follow || hidden) return
    // 只滚动原文，避免 scrollIntoView 连带移走识别和播放控件。
    box.scrollTop = row.offsetTop - (box.clientHeight - row.offsetHeight) / 2
  }, [active, follow, hidden])

  if (!rows.length) return null
  return <>
    <div className="asr-controls">
      {questions.length > 0 && <>
        <button disabled={!player.ready || previousQuestion === undefined} onClick={() => player.seek(previousQuestion)}>上一题</button>
        <button disabled={!player.ready || nextQuestion === undefined} onClick={() => player.seek(nextQuestion)}>下一题</button>
      </>}
      <button disabled={!player.ready || !previous} onClick={() => player.seek(previous!.start)}>上一句</button>
      <button disabled={!player.ready || !next} onClick={() => player.seek(next!.start)}>下一句</button>
      <button disabled={!player.ready || (!player.loop && !canLoop)} aria-pressed={!!player.loop}
        onClick={toggleLoop}>{player.loop ? '退出循环' : '单句循环'}</button>
      <button onClick={() => setHidden(!hidden)}>{hidden ? '显示原文' : '隐藏原文'}</button>
      {!follow && !hidden && <button onClick={() => setFollow(true)}>恢复跟随</button>}
    </div>
    {!hidden && <ol className="asr-segments" aria-label="听力句子" ref={list}
      onWheel={() => setFollow(false)} onTouchMove={() => setFollow(false)}
      onPointerDown={event => { if (event.target === event.currentTarget) setFollow(false) }}
      onKeyDown={event => { if (['PageDown', 'PageUp', 'Home', 'End'].includes(event.key)) setFollow(false) }}>
      {rows.map((row, index) => <li key={index}>
        <button aria-current={index === active} disabled={!player.ready} onClick={() => player.seek(row.start)}>
          <span className="segment-time">{timestamp(row.start)}–{timestamp(row.end)} {row.coarse && '片段'}</span>
          <span lang="en">{row.text}</span>
        </button>
      </li>)}
    </ol>}
  </>
}
