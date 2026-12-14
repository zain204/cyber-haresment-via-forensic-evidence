import { AuthApiError } from '../auth/auth-api'
import { caseError, isCaseId } from './cases-api'

export function uploadAttachment(
  token: string, caseId: string, data: FormData, signal: AbortSignal,
  onProgress: (percent: number) => void,
): Promise<'uploaded' | 'already-uploaded'> {
  return new Promise((resolve, reject) => {
    signal.throwIfAborted()
    if (!isCaseId(caseId)) throw new AuthApiError(404)

    const xhr = new XMLHttpRequest()
    const abort = () => xhr.abort()
    xhr.upload.onprogress = event => {
      if (event.lengthComputable && event.total > 0) {
        onProgress(Math.floor(event.loaded / event.total * 100))
      }
    }
    xhr.upload.onload = () => onProgress(100)
    xhr.onload = () => {
      if (xhr.status === 201) {
        resolve('uploaded')
        return
      }
      const detail: unknown = xhr.response?.detail
      // The API uses 409 for closed cases too. Only the duplicate response confirms storage.
      if (xhr.status === 409 && typeof detail === 'string'
        && /^This file was already uploaded to this case \(EVD-\d{4}-[A-F0-9]{6}\)$/.test(detail)) {
        resolve('already-uploaded')
        return
      }
      reject(new AuthApiError(xhr.status))
    }
    xhr.onerror = () => reject(new Error('Upload connection failed.'))
    xhr.ontimeout = () => reject(new Error('Upload timed out.'))
    xhr.onabort = () => reject(signal.reason)
    xhr.onloadend = () => signal.removeEventListener('abort', abort)
    xhr.open('POST', `/api/v1/cases/${caseId}/evidence`)
    xhr.responseType = 'json'
    xhr.timeout = 150_000
    xhr.setRequestHeader('Authorization', `Bearer ${token}`)
    signal.addEventListener('abort', abort, { once: true })
    xhr.send(data)
  })
}

export function attachmentError(error: unknown) {
  if (error instanceof AuthApiError) {
    if (error.status === 400) return 'The file contents may not match its extension. Select the original file in a supported format.'
    if (error.status === 409) return 'The case cannot accept this file. Open the saved case to review its status.'
    if (error.status === 503) return 'Upload service is busy. Wait a moment and retry.'
  }
  return caseError(error, 'Upload could not be confirmed. Retry for this case or check its evidence list.')
}
