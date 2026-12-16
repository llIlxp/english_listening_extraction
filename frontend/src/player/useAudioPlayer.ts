// 播放入口是 togglePlayback 和 seek。媒体事件回写界面，播放不依赖识别服务。
import { useEffect, useRef, useState } from 'react'

export const PLAYBACK_RATES = [0.5, 0.75, 1, 1.25, 1.5, 1.75, 2] as const

export function formatTime(seconds: number): string {
  const value = Number.isFinite(seconds) ? Math.max(0, Math.floor(seconds)) : 0
  const hours = Math.floor(value / 3600)
  const minutes = Math.floor(value / 60) % 60
  const rest = String(value % 60).padStart(2, '0')
  return hours > 0 ? `${hours}:${String(minutes).padStart(2, '0')}:${rest}` : `${minutes}:${rest}`
}

export function useAudioPlayer(file: File | null) {
  const [loop, setLoop] = useState<{ start: number; end: number } | null>(null)
  const audioRef = useRef<HTMLAudioElement | null>(null)
  const [playing, setPlaying] = useState(false)
  const [duration, setDuration] = useState(0)
  const [currentTime, setCurrentTime] = useState(0)
  const [ready, setReady] = useState(false)
  const [error, setError] = useState('')
  const [playbackRate, setPlaybackRate] = useState(1)

  useEffect(() => {
    setLoop(null)
    setPlaying(false)
    setDuration(0)
    setCurrentTime(0)
    setReady(false)
    setError('')
    if (!file) return

    // 每次导入独占元素和 URL，清理时先解绑回调，避免旧文件的事件改写新进度。
    const url = URL.createObjectURL(file)
    const audio = new Audio()
    audioRef.current = audio
    audio.preload = 'metadata'
    const syncDuration = () => {
      if (Number.isFinite(audio.duration) && audio.duration > 0) {
        setDuration(audio.duration)
        setReady(true)
      }
    }
    audio.onloadedmetadata = syncDuration
    audio.ondurationchange = syncDuration
    audio.ontimeupdate = () => setCurrentTime(audio.currentTime)
    audio.onplay = () => setPlaying(true)
    audio.onpause = () => setPlaying(false)
    audio.onended = () => setPlaying(false)
    audio.onerror = () => {
      setReady(false)
      setPlaying(false)
      setError('无法读取此音频：文件可能损坏，或当前浏览器不支持其编码。请尝试其他文件或转换为 MP3 / WAV。')
    }
    audio.src = url
    audio.load()

    return () => {
      audioRef.current = null
      audio.onloadedmetadata = null
      audio.ondurationchange = null
      audio.ontimeupdate = null
      audio.onplay = null
      audio.onpause = null
      audio.onended = null
      audio.onerror = null
      audio.pause()
      audio.removeAttribute('src')
      audio.load()
      URL.revokeObjectURL(url)
    }
  }, [file])

  // 倍速单独同步，调速不会重建音频，换文件也能沿用本次选择。
  useEffect(() => {
    const audio = audioRef.current
    if (!audio) return
    audio.defaultPlaybackRate = playbackRate
    audio.playbackRate = playbackRate
    audio.preservesPitch = true
  }, [file, playbackRate])

  useEffect(() => {
    const audio = audioRef.current
    if (!audio || !loop) return
    // timeupdate 间隔较长，用更短的间隔检查句尾。末句可能先触发 ended。
    function repeat() {
      if (!audio) return
      audio.currentTime = loop!.start
      setCurrentTime(audio.currentTime)
      if (audio.paused) void audio.play().catch(() => setError('循环播放失败，请重新播放。'))
    }
    const timer = window.setInterval(() => {
      if (!audio.paused && audio.currentTime >= loop.end) repeat()
    }, 20)
    audio.addEventListener('ended', repeat)
    return () => {
      window.clearInterval(timer)
      audio.removeEventListener('ended', repeat)
    }
  }, [loop, file])

  function changePlaybackRate(rate: number) {
    if (PLAYBACK_RATES.some(value => value === rate)) setPlaybackRate(rate)
  }

  async function togglePlayback() {
    const audio = audioRef.current
    if (!audio || !ready) return
    if (!audio.paused) {
      audio.pause()
      return
    }
    setError('')
    try {
      await audio.play()
    } catch (cause) {
      if (audioRef.current !== audio || (cause instanceof DOMException && cause.name === 'AbortError')) return
      setError('播放未能开始，请再次点击播放；若仍失败，请检查音频文件和浏览器播放权限。')
    }
  }

  function seek(time: number) {
    const audio = audioRef.current
    if (!audio || !ready || !Number.isFinite(time)) return
    setLoop(null)
    audio.currentTime = Math.min(duration, Math.max(0, time))
    setCurrentTime(audio.currentTime)
  }

  function skip(seconds: number) {
    seek((audioRef.current?.currentTime ?? 0) + seconds)
  }

  return { loop, setLoop, playing, duration, currentTime, ready, error, playbackRate, changePlaybackRate, togglePlayback, seek, skip }
}
