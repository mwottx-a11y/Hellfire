// Optional cloud save, used only when the game is hosted as a Claude artifact (window.claude present).
// Everywhere else this module does nothing. Local storage stays the primary copy; the cloud copy lets
// progress survive cleared storage and follow the player to another device.
import { G } from './state.js';

let doc = null, ready = false, dirty = false, writing = false, timer = 0;

export const cloudActive = () => ready;

/** Look for a cloud save. If it is newer than the local one, hand it to `adopt`. */
export async function initCloud(adopt) {
  try {
    const c = window.claude;
    if (!c || typeof c.use !== 'function') return;
    const [db, user] = await Promise.all([c.use('db'), c.use('user')]);
    if (!db || !user) return;
    const id = await user.id();
    if (!id) return;
    const d = db.doc('data/users/' + id + '/hellfire');
    const snap = await d.get();
    const fromCache = !!(snap.metadata && snap.metadata.fromCache);
    // A cache miss does not prove that no save exists, so never write over it on this visit.
    if (!snap.exists && fromCache) return;
    if (snap.exists) {
      const data = snap.data();
      const remote = data && typeof data.json === 'string' ? JSON.parse(data.json) : null;
      if (remote && (remote.stamp || 0) > ((G.meta && G.meta.stamp) || 0)) adopt(remote);
    }
    doc = d; ready = true;
    if (dirty) queue();
  } catch (e) { doc = null; ready = false; }
}

/** Note that progress changed; it is written a few seconds later, one write at a time. */
export function cloudSave() {
  dirty = true;
  if (ready) queue();
}

function queue() { clearTimeout(timer); timer = setTimeout(flush, 2500); }

async function flush() {
  if (!ready || !doc || writing || !dirty) return;
  writing = true; dirty = false;
  try { await doc.set({ json: JSON.stringify(G.meta), stamp: G.meta.stamp || 0 }); } catch (e) { /* the local copy still holds it */ }
  writing = false;
  if (dirty) queue();
}
