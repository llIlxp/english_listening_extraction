import { formatTime, PLAYBACK_RATES, useAudioPlayer } from './useAudioPlayer'

type Props = { player: ReturnType<typeof useAudioPlayer>; hasFile: boolean }

export function PlayerControls({ player, hasFile }: Props) {
  return (
    <footer className="player" aria-label="音频播放器">
      <div className="timeline">
        <span className="time">{formatTime(player.currentTime)}</span>
        <input
          aria-label="播放进度"
          aria-valuetext={`${formatTime(player.currentTime)} / ${formatTime(player.duration)}`}
          type="range" min="0" max={player.duration || 1} step="0.01"
          value={player.currentTime} disabled={!player.ready}
          onChange={(event) => player.seek(Number(event.target.value))}
        />
        <span className="time">{formatTime(player.duration)}</span>
      </div>
      <div className="playback-buttons">
        <button disabled={!player.ready} onClick={() => player.skip(-5)} aria-label="后退 5 秒">−5 秒</button>
        <button className="primary" disabled={!player.ready} onClick={() => void player.togglePlayback()}>
          {player.playing ? '暂停' : '播放'}
        </button>
        <button disabled={!player.ready} onClick={() => player.skip(5)} aria-label="前进 5 秒">+5 秒</button>
        <label className="speed-control">
          倍速
          <select aria-label="播放速度" value={player.playbackRate}
            onChange={(event) => player.changePlaybackRate(Number(event.target.value))}>
            {PLAYBACK_RATES.map(rate => <option key={rate} value={rate}>{Number.isInteger(rate) ? rate.toFixed(1) : rate}×</option>)}
          </select>
        </label>
      </div>
      <p className="player-hint">页面快捷键：Space 播放 / 暂停 · ← / → 前后 5 秒</p>
      {!hasFile && <p className="player-hint">选择或拖入音频即可开始</p>}
      {hasFile && !player.ready && !player.error && <p className="player-hint" role="status">正在读取音频…</p>}
      {player.error && <p className="error player-hint" role="alert">{player.error}</p>}
    </footer>
  )
}
