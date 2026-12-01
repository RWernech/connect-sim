// Display names of the block categories. The colors are the .cat-<name> rules in styles.css.
// The viewer's model sends each block's category (interacao, logica, integracao, fluxo, fim, outro).
export const CATEGORIA_NOME: Record<string, string> = {
  interacao: "Interaction",
  logica: "Logic",
  integracao: "Integration",
  fluxo: "Routing",
  fim: "End",
  outro: "Other",
};
