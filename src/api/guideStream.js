/** POST + Bearer 鉴权。分块边界可能落在中文字符或事件行内部。 */
export async function readGuideStream(body, onUpdate) {
  const reader = body.pipeThrough(new TextDecoderStream()).getReader()
  let pending = ''
  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) throw new Error('回答中断，请重试')
      pending = (pending + value).replaceAll('\r\n', '\n')
      let end
      while ((end = pending.indexOf('\n\n')) !== -1) {
        const lines = pending.slice(0, end).split('\n')
        pending = pending.slice(end + 2)
        const event = lines.find(line => line.startsWith('event:'))?.slice(6).trim()
        const raw = lines.filter(line => line.startsWith('data:')).map(line => line.slice(5)).join('\n')
        if (!raw) continue
        const data = JSON.parse(raw)
        if (event === 'done') return data
        if (event === 'preview' || event === 'status') onUpdate(event, data.text)
      }
    }
  } finally {
    await reader.cancel().catch(() => {})
    reader.releaseLock()
  }
}

export async function streamGuide(token, message, signal, onUpdate) {
  const res = await fetch('/api/app/ai/guide/stream', {
    method: 'POST',
    signal,
    headers: {
      Authorization: 'Bearer ' + token,
      Accept: 'text/event-stream',
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({ message })
  })
  if (!res.ok) {
    const error = await res.json().catch(() => null)
    throw new Error(error?.message || '指南服务暂时不可用')
  }
  return readGuideStream(res.body, onUpdate)
}
