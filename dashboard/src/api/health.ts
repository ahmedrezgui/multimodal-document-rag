export interface Health {
  status: 'ok'
  version: string
  environment: 'development' | 'test' | 'production'
}

function isHealth(data: unknown): data is Health {
  return typeof data === 'object' && data !== null
    && 'status' in data && data.status === 'ok'
    && 'version' in data && typeof data.version === 'string'
    && data.version.trim().length > 0 && data.version.length <= 64
    && 'environment' in data
    && (data.environment === 'development' || data.environment === 'test'
      || data.environment === 'production')
}

export async function getHealth(signal: AbortSignal): Promise<Health> {
  const timeout = AbortSignal.timeout(5000)
  let response: Response
  let data: unknown

  try {
    response = await fetch('/api/health', {
      signal: AbortSignal.any([signal, timeout]),
      cache: 'no-store',
    })
    if (response.ok) data = await response.json()
  } catch (error) {
    if (timeout.aborted) {
      throw new Error('No response within 5 seconds. Check the API and retry.', { cause: error })
    }
    if (error instanceof SyntaxError) {
      throw new Error('Expected JSON. Check the API proxy.', { cause: error })
    }
    throw new Error('Cannot reach the API. Check that the server is running on port 8000.', { cause: error })
  }

  if (!response.ok) throw new Error(`HTTP ${response.status}. Check the API server and retry.`)
  if (!isHealth(data)) throw new Error('Unexpected health response. Check the API version.')
  return data
}
