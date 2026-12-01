// elkjs ships no types for its bundled browser build. This declares the small part used in layout.ts.
declare module "elkjs/lib/elk.bundled.js" {
  type ElkChild = { id: string; x?: number; y?: number };
  export default class ELK {
    layout(graph: unknown): Promise<{ children?: ElkChild[]; width?: number; height?: number }>;
  }
}
