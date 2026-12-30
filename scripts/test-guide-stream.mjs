import test from 'node:test'
import assert from 'node:assert/strict'
import { readGuideStream } from '../src/api/guideStream.js'

function chunks(text) {
  return new ReadableStream({
    start(controller) {
      for (const byte of new TextEncoder().encode(text)) controller.enqueue(Uint8Array.of(byte))
      controller.close()
    }
  })
}

test('split UTF-8 and CRLF frames, final result supersedes preview', async () => {
  const events = []
  const result = await readGuideStream(chunks(
    'event: preview\r\ndata: {"text":"生成中"}\r\n\r\nevent: done\ndata: {"mode":"extract"}\n\n'
  ), (...args) => events.push(args))
  assert.deepEqual(events, [['preview','生成中']])
  assert.equal(result.mode, 'extract')
})

test('incomplete SSE is never accepted as final', async () => {
  await assert.rejects(readGuideStream(chunks('event: done\n'), () => {}), /中断/)
})
