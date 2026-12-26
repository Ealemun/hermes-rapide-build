/**
 * Waits that Desktop's main process and its renderer must agree on.
 *
 * Both ends import these (main via a relative path: esbuild bundles electron/ without tsconfig
 * paths), so the main-process work that has to finish inside a renderer wait is checked against
 * the same number the renderer waits for, not a copy of it.
 */

/**
 * The startup deadline Desktop gives `hermes gateway ensure` (`--timeout` seconds, passed by
 * electron/local-gateway.ts primaryGatewayLaunch and main.ts's pooled dial): a hard deadline.
 * A cold start of the gateway runtime on a slow host has been measured at ~160 s, so the CLI's
 * own 60 s default (hermes_cli/gateway_runtime.py DEFAULT_ENSURE_TIMEOUT) ended every cold boot
 * as `starting: deadline` and the retry paid the whole start again.
 */
export const LOCAL_GATEWAY_ENSURE_DEADLINE_MS = 240_000

/**
 * What the ensure client keeps past the protocol deadline for interpreter start and verdict
 * output, as in electron/local-gateway.ts runGatewayEnsure. Main kills its client after the sum.
 */
export const LOCAL_GATEWAY_ENSURE_CLIENT_GRACE_MS = 15_000

/** Main's own bound on the ensure client: the protocol deadline plus the grace. */
export const LOCAL_GATEWAY_ENSURE_CLIENT_TIMEOUT_MS = LOCAL_GATEWAY_ENSURE_DEADLINE_MS + LOCAL_GATEWAY_ENSURE_CLIENT_GRACE_MS

/**
 * The primary backend's cold-boot wait. Main's spawn budget (DEFAULT_BACKEND_READY_TIMEOUT_MS in
 * electron/backend-health.ts) and the renderer's boot await (src/lib/with-timeout.ts) are both
 * this value: the renderer must out-wait main, or it flips to "not connected" and re-drives boot
 * while main is still mid-wait (#63454). It therefore sits past main's ensure client timeout.
 */
export const BACKEND_BOOT_WAIT_TIMEOUT_MS = LOCAL_GATEWAY_ENSURE_CLIENT_TIMEOUT_MS + 15_000

/**
 * The renderer's wait for each bounded step of a source switch, sized for the cold dial of an SSH
 * source (see src/lib/with-timeout.ts). It also covers a pooled local dial's `gateway ensure`
 * (electron/main.ts dialPoolBackend), so it is as long as the boot wait. Main's SSH gateway
 * attach flow keeps its own shorter cap (SSH_GATEWAY_CONNECT_DEADLINE_MS in
 * electron/ssh-gateway-attach.ts) rather than growing with this.
 */
export const SOURCE_SWITCH_DIAL_TIMEOUT_MS = LOCAL_GATEWAY_ENSURE_CLIENT_TIMEOUT_MS + 15_000

/**
 * The longest a user's own open of a scale-to-zero Hermes Cloud machine waits for its cold start, on
 * both shells: the Webapp relay's wake read (src/lib/browser-cloud-open.ts) and Desktop's dial and
 * ticket mint (src/store/gateway.ts, electron/oauth-rest-request.ts). A background read never waits.
 */
export const CLOUD_WAKE_TIMEOUT_MS = 120_000
