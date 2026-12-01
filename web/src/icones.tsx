// Small line icons drawn with SVG, so the front needs no icon package. Each uses currentColor.
type Props = { tamanho?: number };

function base(tamanho: number) {
  return {
    width: tamanho,
    height: tamanho,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 2,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true,
  };
}

export function IconeSeta({ tamanho = 14 }: Props) {
  return (
    <svg {...base(tamanho)}>
      <path d="M6 9l6 6 6-6" />
    </svg>
  );
}

export function IconeVoltar({ tamanho = 14 }: Props) {
  return (
    <svg {...base(tamanho)}>
      <path d="M19 12H5" />
      <path d="M12 19l-7-7 7-7" />
    </svg>
  );
}

export function IconeAtualizar({ tamanho = 14 }: Props) {
  return (
    <svg {...base(tamanho)}>
      <path d="M21 12a9 9 0 1 1-2.64-6.36L21 8" />
      <path d="M21 3v5h-5" />
    </svg>
  );
}

export function IconeBusca({ tamanho = 14 }: Props) {
  return (
    <svg {...base(tamanho)}>
      <circle cx="11" cy="11" r="7" />
      <path d="M21 21l-4.35-4.35" />
    </svg>
  );
}

export function IconeLayout({ tamanho = 14 }: Props) {
  return (
    <svg {...base(tamanho)}>
      <rect x="3" y="3" width="7" height="7" rx="1" />
      <rect x="14" y="3" width="7" height="7" rx="1" />
      <rect x="3" y="14" width="7" height="7" rx="1" />
      <rect x="14" y="14" width="7" height="7" rx="1" />
    </svg>
  );
}

export function IconeDesfazer({ tamanho = 14 }: Props) {
  return (
    <svg {...base(tamanho)}>
      <path d="M3 7v6h6" />
      <path d="M21 17a9 9 0 0 0-15-6.7L3 13" />
    </svg>
  );
}

export function IconeCopiar({ tamanho = 13 }: Props) {
  return (
    <svg {...base(tamanho)}>
      <rect x="9" y="9" width="13" height="13" rx="2" />
      <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
    </svg>
  );
}
