import { API_BASE_URL } from "./config";

export type DubStage =
  "queued" | "downloading" | "translating" | "speaking" | "finishing" | "done" | "failed";

export interface DubJob {
  id: string;
  stage: DubStage;
  error: string | null;
}

export const TERMINAL_STAGES: DubStage[] = ["done", "failed"];

async function errorMessage(response: Response, fallback: string): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") return body.detail;
  } catch {
    // Not JSON; use the fallback.
  }
  return fallback;
}

export async function startDub(url: string): Promise<string> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/api/dub`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    });
  } catch {
    throw new Error("Couldn't reach the Voxa server. Is the backend running?");
  }
  if (!response.ok) throw new Error(await errorMessage(response, "Couldn't start dubbing."));
  const body = (await response.json()) as { job_id: string };
  return body.job_id;
}

export async function getJob(id: string): Promise<DubJob> {
  const response = await fetch(`${API_BASE_URL}/api/jobs/${id}`);
  if (response.status === 404) {
    return { id, stage: "failed", error: "This dub was lost. Please try again." };
  }
  if (!response.ok) throw new Error("status check failed");
  const body = (await response.json()) as { stage: DubStage; error: string | null };
  return { id, ...body };
}

export function videoUrl(id: string, download = false): string {
  return `${API_BASE_URL}/api/jobs/${id}/video${download ? "?download=true" : ""}`;
}
