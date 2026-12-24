/**
 * Central environment configuration for PharmaFlow frontend.
 *
 * LOCAL:    Local frontend -> local FastAPI.
 * GITHUB:   GitHub Pages frontend -> production FastAPI API.
 * PRODUCTION: cPanel frontend -> same-origin FastAPI API.
 *
 * Never put credentials or secrets in this file.
 */
const hostname = window.location.hostname;

const isLocalEnvironment =
  hostname === 'localhost' ||
  hostname === '127.0.0.1';

const isGitHubEnvironment =
  hostname === 'github.io' ||
  hostname.endsWith('.github.io');

export const APP_ENV = isLocalEnvironment
  ? 'local'
  : isGitHubEnvironment
    ? 'github'
    : 'production';

const localApiOverride = isLocalEnvironment
  ? new URLSearchParams(window.location.search).get('api')
  : null;

const API_URLS = {
  local: 'http://127.0.0.1:8000/api',
  github: 'https://pharmaflow.hindtechgroup.co.in/api',
  production: '/api'
};

export const API_BASE_URL = localApiOverride || API_URLS[APP_ENV];
