/**
 * Chevron de alta/baixa. Ícones: Icons8 (https://icons8.com.br), estilo "ios-glyphs",
 * baixados para /public/icons. Usa máscara CSS para herdar a cor do texto (currentColor),
 * respeitando tema e a forma (não só a cor) como indicador de direção.
 */
export function TrendIcon({ dir, className = "" }: { dir: "up" | "down"; className?: string }) {
  const url = `url(/icons/chevron-${dir}.png)`;
  return (
    <span
      aria-hidden="true"
      className={`inline-block h-[1em] w-[1em] shrink-0 bg-current align-[-0.15em] ${className}`}
      style={{ WebkitMask: `${url} center / contain no-repeat`, mask: `${url} center / contain no-repeat` }}
    />
  );
}
