import ELK from "elkjs/lib/elk.bundled.js";

// Node box sizes used by the graph. Keep in step with the .no rules in styles.css.
export const LARGURA = 220;
export const ALTURA = 84;
export const LARGURA_LIGACAO = 220;
export const ALTURA_LIGACAO = 64;

export type NoLayout = { id: string; largura: number; altura: number };
export type ArestaLayout = { id: string; origem: string; destino: string };
export type Posicoes = Record<string, { x: number; y: number }>;

const elk = new ELK();

type Disposicao = { posicoes: Posicoes; largura: number; altura: number };

async function disposicao(nos: NoLayout[], arestas: ArestaLayout[], direcao: string): Promise<Disposicao> {
  const ids = new Set(nos.map((n) => n.id));
  const resultado = await elk.layout({
    id: "raiz",
    layoutOptions: {
      "elk.algorithm": "layered",
      "elk.direction": direcao,
      "elk.spacing.nodeNode": "44",
      "elk.layered.spacing.nodeNodeBetweenLayers": "160",
      "elk.spacing.edgeNode": "24",
    },
    children: nos.map((n) => ({ id: n.id, width: n.largura, height: n.altura })),
    edges: arestas
      .filter((a) => ids.has(a.origem) && ids.has(a.destino))
      .map((a) => ({ id: a.id, sources: [a.origem], targets: [a.destino] })),
  });
  const saida: Posicoes = {};
  for (const filho of resultado.children ?? []) {
    saida[filho.id] = { x: filho.x ?? 0, y: filho.y ?? 0 };
  }
  return { posicoes: saida, largura: resultado.width ?? 0, altura: resultado.height ?? 0 };
}

// Left-to-right layered layout, with room between blocks so each one can be read and moved.
export async function posicoes(nos: NoLayout[], arestas: ArestaLayout[]): Promise<Posicoes> {
  const resultado = await disposicao(nos, arestas, "RIGHT");
  return resultado.posicoes;
}
