import { useMemo, useState } from "react";
import type { ItemFluxo } from "./api";
import { IconeBusca, IconeSeta } from "./icones";

// Environment labels for the badge. The viewer sends the config name (dev, stg); the badge shows the team's name.
const AMBIENTE: Record<string, string> = { dev: "QA", stg: "STG", prd: "PRD" };

type Props = {
  fluxos: ItemFluxo[];
  nomeAtual: string | null;
  ambiente: string | null;
  ocupado: boolean;
  onAbrir: (arn: string) => void;
};

// Flow picker: search the known flows by name, or paste an ARN. Only flows with a local snapshot can be opened.
export function SeletorFluxo({ fluxos, nomeAtual, ambiente, ocupado, onAbrir }: Props) {
  const [aberto, setAberto] = useState(false);
  const [busca, setBusca] = useState("");
  const [colado, setColado] = useState("");

  const filtrados = useMemo(() => {
    const termo = busca.trim().toLowerCase();
    return fluxos.filter((f) => f.nome.toLowerCase().includes(termo));
  }, [fluxos, busca]);

  function escolher(arn: string) {
    setAberto(false);
    setBusca("");
    setColado("");
    onAbrir(arn);
  }

  return (
    <div className="seletor">
      <button className="btn seletor-botao" onClick={() => setAberto((v) => !v)} aria-expanded={aberto}>
        <span className="seletor-nome">{nomeAtual ?? "Choose a flow"}</span>
        {ambiente && <span className={`badge ${ambiente}`}>{AMBIENTE[ambiente] ?? ambiente}</span>}
        <IconeSeta />
      </button>
      {aberto && (
        <div className="seletor-painel" role="dialog">
          <div className="campo-busca-linha">
            <IconeBusca />
            <input
              className="campo-busca"
              autoFocus
              placeholder="Search flows by name"
              value={busca}
              onChange={(e) => setBusca(e.target.value)}
            />
          </div>
          <div className="seletor-lista">
            {filtrados.map((f) => (
              <button
                key={f.arn}
                className="seletor-item"
                disabled={!f.conteudo || ocupado}
                title={f.conteudo ? f.arn : "Only a summary is local. Download the flow to open it."}
                onClick={() => escolher(f.arn)}
              >
                <span>{f.nome}</span>
                <span className={`tag ${f.conteudo ? "ok" : ""}`}>{f.conteudo ? "local" : "summary only"}</span>
              </button>
            ))}
            {filtrados.length === 0 && <p className="vazio">No flow matches this name.</p>}
          </div>
          <div className="seletor-colar">
            <input
              className="campo-busca"
              placeholder="Or paste a flow ARN and press Enter"
              value={colado}
              onChange={(e) => setColado(e.target.value.trim())}
              onKeyDown={(e) => {
                if (e.key === "Enter" && colado) escolher(colado);
              }}
            />
          </div>
        </div>
      )}
    </div>
  );
}
