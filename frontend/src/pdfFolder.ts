const DB_NAME = 'billing_system_prefs'
const STORE_NAME = 'handles'
const PDF_FOLDER_KEY = 'pdf_folder'

interface PermissionDescriptor {
  mode?: 'read' | 'readwrite'
}

export interface WritableDirectoryHandle extends FileSystemDirectoryHandle {
  queryPermission?: (descriptor?: PermissionDescriptor) => Promise<PermissionState>
  requestPermission?: (descriptor?: PermissionDescriptor) => Promise<PermissionState>
}

interface PickerWindow extends Window {
  showDirectoryPicker?: (options?: { id?: string; mode?: 'read' | 'readwrite' }) => Promise<WritableDirectoryHandle>
}

export function isFolderPickerSupported(): boolean {
  return typeof window !== 'undefined' && typeof (window as PickerWindow).showDirectoryPicker === 'function'
}

function openPrefsDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, 1)
    req.onupgradeneeded = () => {
      if (!req.result.objectStoreNames.contains(STORE_NAME)) {
        req.result.createObjectStore(STORE_NAME)
      }
    }
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => reject(req.error)
  })
}

async function readStoredHandle(): Promise<WritableDirectoryHandle | null> {
  if (typeof indexedDB === 'undefined') return null
  try {
    const db = await openPrefsDb()
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readonly')
      const req = tx.objectStore(STORE_NAME).get(PDF_FOLDER_KEY)
      req.onsuccess = () => resolve((req.result as WritableDirectoryHandle | undefined) ?? null)
      req.onerror = () => reject(req.error)
    })
  } catch {
    return null
  }
}

async function writeStoredHandle(handle: WritableDirectoryHandle | null): Promise<void> {
  if (typeof indexedDB === 'undefined') return
  const db = await openPrefsDb()
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readwrite')
    const store = tx.objectStore(STORE_NAME)
    if (handle) store.put(handle, PDF_FOLDER_KEY)
    else store.delete(PDF_FOLDER_KEY)
    tx.oncomplete = () => resolve()
    tx.onerror = () => reject(tx.error)
  })
}

export async function getSavedPdfFolderName(): Promise<string | null> {
  if (!isFolderPickerSupported()) return null
  const handle = await readStoredHandle()
  return handle?.name ?? null
}

export async function pickPdfFolder(): Promise<string | null> {
  const picker = (window as PickerWindow).showDirectoryPicker
  if (!picker) return null
  try {
    const handle = await picker({ id: 'bill-pdf-folder', mode: 'readwrite' })
    await writeStoredHandle(handle)
    return handle.name
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      return await getSavedPdfFolderName()
    }
    throw err
  }
}

export async function clearPdfFolder(): Promise<void> {
  await writeStoredHandle(null)
}

export async function ensurePdfFolderPermission(): Promise<WritableDirectoryHandle | null> {
  if (!isFolderPickerSupported()) return null
  const handle = await readStoredHandle()
  if (!handle) return null

  try {
    if (handle.queryPermission) {
      const current = await handle.queryPermission({ mode: 'readwrite' })
      if (current === 'granted') return handle
      if (handle.requestPermission) {
        const requested = await handle.requestPermission({ mode: 'readwrite' })
        return requested === 'granted' ? handle : null
      }
      return null
    }
    return handle
  } catch {
    return null
  }
}

export async function writeBlobToDirectory(
  handle: WritableDirectoryHandle,
  filename: string,
  blob: Blob,
): Promise<void> {
  const fileHandle = await handle.getFileHandle(filename, { create: true })
  const writable = await fileHandle.createWritable()
  await writable.write(blob)
  await writable.close()
}
