// Renderer entry. The whole app (every store that reads localStorage when its
// module evaluates) enters through the dynamic import below, so nothing can
// read a shared preference before this machine's store hydrated it (#145213),
// in the production chunk graph and in dev's unbundled ESM alike. Keep this
// file's static imports free of app modules.
import { showBootFailure } from './lib/boot-failure'
import { bootRenderer } from './lib/ui-preferences/boot'

// The static boot splash lives in index.html inside #root so the window is never
// blank before React's first render. createRoot() replaces #root's children on its
// first commit, so only the failure path has to clear it: showBootFailure() bails
// out when #root already has children.
function clearBootSplash(): void {
  document.getElementById('hermes-boot-splash')?.remove()
}

void bootRenderer(() => import('./main')).catch(error => {
  clearBootSplash()
  showBootFailure(error)
})
