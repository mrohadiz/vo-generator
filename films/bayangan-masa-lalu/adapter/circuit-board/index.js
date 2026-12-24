// Titik sambung engine ↔ adapter: satu-satunya tempat yang tahu gaya visualnya.
import { Board, setSize, camFor } from './render.js';
import { buildWorld } from './layout.js';
import { makePost } from './post.js';

export function create(canvas, plan, W, H) {
  setSize(W, H);
  const world = buildWorld(plan);
  canvas.width = W; canvas.height = H;
  const board = new Board(canvas, world, { unit: 9 });
  const post = makePost(W, H);

  // titik "whole" digeser ke atas: papan utuh harus duduk di atas caption, bukan di bawahnya
  const pts = { whole: [(world.BOARD.x0 + world.BOARD.x1) / 2, 1175], src: [world.SRC.x, world.SRC.y] };
  for (const s of world.STATIONS) pts[s.id] = [s._x, s._y];
  const traces = new Map(world.TRACES.map(t => [t.id, t]));

  return {
    world,
    camFor,
    point: id => pts[id] || pts.whole,
    trace: id => traces.get(id) || null,
    frame(cam, sc) {
      board.frame(cam, sc);
      post(board.ctx, { t: sc.t, dof: cam.z > 6 ? 0.9 : cam.z > 2.5 ? 0.35 : 0.12, motes: cam.z > 2.5 ? 0.9 : 0.4, px: 0, py: 0 });
    },
    texts(cam, sc) { return board.texts(cam, sc); },
  };
}
