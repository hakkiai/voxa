import { API_BASE_URL } from "./config";

export type DubStage =
  | "queued"
  | "downloading"
  | "translating"
  | "speaking"
  | "rendering"
  | "streaming"
  | "finishing"
  | "done"
  | "failed";

export interface DubJob {
  id: string;
  stage: DubStage;
  error: string | null;
  /** Length of the whole video, in seconds (0 until known). */
  duration: number;
  /** How much of the video, from the start, is dubbed and watchable. */
  readySeconds: number;
  /** Where each ~1 minute chunk of the stream ends, in seconds. */
  chunkEnds: number[];
}

export interface Voice {
  id: string;
  name: string;
  description: string;
  gender: "male" | "female";
  default: boolean;
}

export const TERMINAL_STAGES: DubStage[] = ["done", "failed"];

export function emptyJob(id: string, stage: DubStage, error: string | null = null): DubJob {
  return { id, stage, error, duration: 0, readySeconds: 0, chunkEnds: [] };
}

async function errorMessage(response: Response, fallback: string): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") return body.detail;
  } catch {
    // Not JSON; use the fallback.
  }
  return fallback;
}

export async function startDub(url: string, voice: string | null): Promise<string> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/api/dub`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url, voice }),
    });
  } catch {
    throw new Error("Couldn't reach the Voxa server. Is the backend running?");
  }
  if (!response.ok) throw new Error(await errorMessage(response, "Couldn't start dubbing."));
  const body = (await response.json()) as { job_id: string };
  return body.job_id;
}

export async function listVoices(): Promise<Voice[]> {
  const response = await fetch(`${API_BASE_URL}/api/voices`);
  if (!response.ok) throw new Error("couldn't load voices");
  return (await response.json()) as Voice[];
}

export function voicePreviewUrl(id: string): string {
  return `${API_BASE_URL}/api/voices/${encodeURIComponent(id)}/preview`;
}

export async function getJob(id: string): Promise<DubJob> {
  const response = await fetch(`${API_BASE_URL}/api/jobs/${id}`);
  if (response.status === 404) {
    return emptyJob(id, "failed", "This dub was lost. Please try again.");
  }
  if (!response.ok) throw new Error("status check failed");
  const body = (await response.json()) as {
    stage: DubStage;
    error: string | null;
    duration: number;
    ready_seconds: number;
    chunk_ends: number[];
  };
  return {
    id,
    stage: body.stage,
    error: body.error,
    duration: body.duration,
    readySeconds: body.ready_seconds,
    chunkEnds: body.chunk_ends ?? [],
  };
}

/** Live HLS playlist that grows as more of the video is dubbed. */
export function streamUrl(id: string): string {
  return `${API_BASE_URL}/api/jobs/${id}/stream.m3u8`;
}

export function videoUrl(id: string, download = false): string {
  return `${API_BASE_URL}/api/jobs/${id}/video${download ? "?download=true" : ""}`;
}
