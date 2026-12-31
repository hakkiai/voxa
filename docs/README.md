# Voxa documentation

## System design

[`voxa-system-design.excalidraw`](voxa-system-design.excalidraw) is the full architecture diagram.

**How to open it:** go to [excalidraw.com](https://excalidraw.com), choose the menu, then **Open**, and pick the file. You can also drag the file onto the page. The diagram is large, so use the minimap and zoom to move between sections.

### Sections

1. **The big picture** shows the browser, the FastAPI backend, the external services (YouTube, the LLM gateway, Microsoft Edge TTS) and the local machine (FFmpeg, `backend/storage`).
2. **A dub, step by step** is a sequence diagram of the 17 numbered steps, in phases A to E, across 7 lanes. It also explains the numbers a job carries: `job_id`, `job.number`, `ready_seconds` and `chunk_ends`.
3. **Chunks, look-ahead and in-order publishing** shows how a video is cut into chunks, how 4 chunks are prepared in parallel, and how they are published strictly in order.
4. **Flow control and failure handling** covers the adaptive limiters, retries, fallbacks and where a job gives up.
5. **API surface and job state machine** lists every route and the job stages from `queued` to `done` or `failed`.
6. **Configuration, security and known limits** covers `backend/.env`, the link allow-list, CORS and the current limits, such as jobs living in memory.
