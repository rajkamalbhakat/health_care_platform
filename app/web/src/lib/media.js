// Helpers for slow networks and low-literacy users:
//   compressImage  - shrink photos in the phone before uploading
//   startDictation - speech-to-text in the browser (Indian languages)
//   VoiceRecorder  - record a voice note for the doctor
//   offline queue  - keep a case on the phone when there is no network

/** Resize a photo so its longest side is at most `maxSide` px, and save as JPEG. */
export async function compressImage(file, { maxSide = 1280, quality = 0.7 } = {}) {
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  canvas.getContext("2d").drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", quality));
  return new File([blob], (file.name || "photo").replace(/\.\w+$/, "") + ".jpg", { type: "image/jpeg" });
}

/** True if this browser can turn speech into text (Chrome on Android can). */
export const canDictate = () => !!(window.SpeechRecognition || window.webkitSpeechRecognition);

/**
 * Start listening. Calls onText(text) with each finished sentence.
 * Returns a function that stops listening.
 */
export function startDictation(langCode, onText, onEnd) {
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const rec = new Recognition();
  rec.lang = langCode; // e.g. "hi-IN"
  rec.continuous = true;
  rec.interimResults = false;
  rec.onresult = (event) => {
    for (let i = event.resultIndex; i < event.results.length; i++) {
      if (event.results[i].isFinal) onText(event.results[i][0].transcript);
    }
  };
  rec.onend = onEnd;
  rec.onerror = onEnd;
  rec.start();
  return () => rec.stop();
}

/** Record audio from the microphone. Call start(), then stop() to get a Blob. */
export class VoiceRecorder {
  async start() {
    this.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    this.chunks = [];
    this.recorder = new MediaRecorder(this.stream);
    this.recorder.ondataavailable = (e) => this.chunks.push(e.data);
    this.recorder.start();
  }
  stop() {
    return new Promise((resolve) => {
      this.recorder.onstop = () => {
        this.stream.getTracks().forEach((t) => t.stop());
        resolve(new Blob(this.chunks, { type: this.recorder.mimeType || "audio/webm" }));
      };
      this.recorder.stop();
    });
  }
}

// ---------------------------------------------------------------- offline queue
// IndexedDB is a database inside the browser that can store files (Blobs).
// If sending a case fails because there is no network, we save it here and
// send it automatically when the phone is back online.

function openQueue() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open("gramcare", 1);
    req.onupgradeneeded = () => req.result.createObjectStore("pending", { autoIncrement: true });
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

export async function saveForLater(item) {
  const db = await openQueue();
  return new Promise((resolve) => {
    const tx = db.transaction("pending", "readwrite");
    tx.objectStore("pending").add(item);
    tx.oncomplete = resolve;
  });
}

/** Try to send every saved case. `send(item)` must throw if it fails. */
export async function flushQueue(send) {
  const db = await openQueue();
  const all = await new Promise((resolve) => {
    const items = [];
    const cursorReq = db.transaction("pending").objectStore("pending").openCursor();
    cursorReq.onsuccess = () => {
      const cursor = cursorReq.result;
      if (!cursor) return resolve(items);
      items.push({ key: cursor.key, value: cursor.value });
      cursor.continue();
    };
  });
  let sent = 0;
  for (const { key, value } of all) {
    try {
      await send(value);
      db.transaction("pending", "readwrite").objectStore("pending").delete(key);
      sent++;
    } catch {
      break; // still offline - try again later
    }
  }
  return sent;
}
