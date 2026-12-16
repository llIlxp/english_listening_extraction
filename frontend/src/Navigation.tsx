// 分组、定位与证据来自解析器。没有时间的入口保持可见，但禁止跳转。
import { formatTime } from './player/useAudioPlayer'

type Entry = { label: string; ranges: { start: number; end: number }[]; status: string; evidence: string }
export type Exam = { kind: string; sections: { title: string; materials: (Entry & { questions: Entry[] })[] }[] }

export function questionTimes(exam?: Exam | null) {
  return exam?.sections.flatMap(section => section.materials.flatMap(material =>
    material.questions.flatMap(question => question.ranges.map(range => range.start))
  )).sort((a, b) => a - b) ?? []
}

export function Navigation({ exam, seek }: { exam: Exam; seek: (time: number) => void }) {
  function entry(item: Entry) {
    const range = item.ranges[0]
    return <button key={item.label} disabled={!range} title={item.evidence} onClick={() => seek(range.start)}>
      {item.label} <small>{range && formatTime(range.start)} {item.status}</small>
    </button>
  }
  return <nav className="exam" aria-label={exam.kind}>
    {exam.sections.map(section => <div key={section.title}>
      <h3>{section.title}</h3>
      {section.materials.map(material => <div className="material" key={material.label}>
        {entry(material)}
        {material.questions.map(entry)}
      </div>)}
    </div>)}
  </nav>
}
