import type { Answer, ClarificationQuestion } from './types/api'

export function changedAnswers(questions: ClarificationQuestion[], drafts: Record<string, string>, history: Answer[]) {
  return questions.filter(q => {
    const answer = drafts[q.id]
    if (!answer?.trim()) return false
    const previous = [...history].reverse().find(a => a.question_id === q.id)
    return !previous || previous.answer.trim() !== answer.trim()
  }).map(q => ({ question_id: q.id, answer: drafts[q.id] }))
}
