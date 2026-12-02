import { api, ApiError } from "../api";
import type { UploadInfo } from "./types";

interface CreateUploadResponse {
  id: string;
  token: string;
  upload: { url: string; fields: Record<string, string> };
}

/** POST the file straight to object storage using the presigned policy, with progress. */
function postToStorage(url: string, fields: Record<string, string>, file: File, onProgress: (pct: number) => void) {
  return new Promise<void>((resolve, reject) => {
    const form = new FormData();
    Object.entries(fields).forEach(([k, v]) => form.append(k, v));
    form.append("file", file); // must be last
    const xhr = new XMLHttpRequest();
    xhr.open("POST", url);
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(Math.round((e.loaded / e.total) * 100));
    xhr.onload = () =>
      xhr.status >= 200 && xhr.status < 300
        ? resolve()
        : reject(
            new ApiError(
              xhr.status === 400 && xhr.responseText.includes("EntityTooLarge")
                ? "The file is too large."
                : `Upload failed (${xhr.status}). Please try again.`,
              xhr.status,
            ),
          );
    xhr.onerror = () => reject(new ApiError("Upload interrupted. Check your connection and try again.", 0));
    xhr.send(form);
  });
}

export type UploadKind = "gerber" | "model";

/** Upload a Gerber ZIP or a 3D model straight to storage, then have the server analyse it. */
export async function uploadFile(
  file: File,
  kind: UploadKind,
  onProgress: (pct: number) => void,
): Promise<{ upload: UploadInfo; token: string }> {
  const created = await api<CreateUploadResponse>("/api/uploads/", { json: { filename: file.name, size: file.size, kind } });
  await postToStorage(created.upload.url, created.upload.fields, file, onProgress);
  const upload = await api<UploadInfo>(`/api/uploads/${created.id}/complete/`, { json: { token: created.token } });
  return { upload, token: created.token };
}

export function uploadGerbers(file: File, onProgress: (pct: number) => void) {
  return uploadFile(file, "gerber", onProgress);
}
