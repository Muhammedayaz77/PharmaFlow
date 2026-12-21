// API overrides are development-only. Never allow a production URL to redirect bearer tokens.
const isLocalHost = location.hostname === '127.0.0.1' || location.hostname === 'localhost';
const localApi = isLocalHost ? new URLSearchParams(location.search).get('api') : null;

export const API_BASE_URL = localApi || (isLocalHost
  ? 'http://127.0.0.1:8000/api'
  : `${location.origin}/api`);
export const USE_LOCAL_API = false;
