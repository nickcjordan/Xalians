/** Explicit terminal behavior shared by the reader and offline validator. */
export function playbackIssue(clip, clips) {
  if (clip.terminal !== undefined && clip.terminal !== 'hold') return 'terminal must be hold';
  if (clip.terminal === 'hold' && (clip.loop || clip.then)) return 'terminal hold cannot loop or have then';
  if (!clip.loop && !clip.then && clip.terminal !== 'hold') return 'a nonloop must have then or explicit terminal hold';
  if (clip.entry?.boundary !== undefined && clip.entry.boundary !== 'nextLoop') return 'entry boundary must be nextLoop';
  if (clip.entry?.boundary === 'nextLoop' && clips && (!clips[clip.entry.clip]?.loop || clip.entry.frame !== 0)) return 'nextLoop entry must target frame zero of a loop';
  return null;
}

/** Optional frame overrides let a side-facing clip turn its head toward the camera. */
export function frameVisibilityIssue(manifest, frame) {
  const visibility = frame.socketVisibility;
  if (manifest.socketVisibilityPerFrame !== undefined && typeof manifest.socketVisibilityPerFrame !== 'boolean') return 'socketVisibilityPerFrame must be boolean';
  if (visibility === undefined && !manifest.socketVisibilityPerFrame) return null;
  if (!Array.isArray(manifest.sockets)) return 'frame socketVisibility requires declared sockets';
  if (!visibility || typeof visibility !== 'object' || Array.isArray(visibility)) return 'frame socketVisibility must be an object';
  for (const [socket, value] of Object.entries(visibility)) {
    if (!manifest.sockets.includes(socket) || !['visible', 'hidden'].includes(value)) return `frame socketVisibility ${socket}`;
  }
  if (manifest.socketVisibilityPerFrame && manifest.sockets.some((socket) => !(socket in visibility))) return 'frame socketVisibility must cover every declared socket';
  return null;
}
