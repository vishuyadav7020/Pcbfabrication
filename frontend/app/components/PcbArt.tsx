/** Decorative PCB line art: traces, pads and vias. Pure SVG, no images. */

type Props = { className?: string };

export function HeroBoard({ className }: Props) {
  return (
    <svg viewBox="0 0 480 360" className={className} role="img" aria-label="Illustration of a circuit board with traces, pads and vias">
      <defs>
        <pattern id="grid" width="16" height="16" patternUnits="userSpaceOnUse">
          <path d="M16 0H0V16" fill="none" stroke="currentColor" strokeOpacity="0.07" />
        </pattern>
      </defs>
      <rect x="20" y="20" width="440" height="320" rx="18" fill="#1d4f35" stroke="#2f7a52" strokeWidth="2" />
      <rect x="20" y="20" width="440" height="320" rx="18" fill="url(#grid)" className="text-white" />
      {/* mounting holes */}
      {[[44, 44], [436, 44], [44, 316], [436, 316]].map(([x, y]) => (
        <g key={`${x}-${y}`}>
          <circle cx={x} cy={y} r="9" fill="#b5652a" />
          <circle cx={x} cy={y} r="4.5" fill="#12301f" />
        </g>
      ))}
      {/* chip */}
      <rect x="190" y="130" width="100" height="100" rx="6" fill="#15211a" stroke="#0b130e" strokeWidth="2" />
      <text x="240" y="186" textAnchor="middle" fontFamily="IBM Plex Mono, monospace" fontSize="13" fill="#9fb0a4">LXP-01</text>
      {Array.from({ length: 6 }).map((_, i) => {
        const o = 142 + i * 15;
        return (
          <g key={i} fill="#d9a66f">
            <rect x="178" y={o} width="12" height="6" rx="1" />
            <rect x="290" y={o} width="12" height="6" rx="1" />
            <rect x={o + 48} y="118" width="6" height="12" rx="1" />
            <rect x={o + 48} y="230" width="6" height="12" rx="1" />
          </g>
        );
      })}
      {/* traces */}
      <g fill="none" stroke="#b5652a" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round">
        <path d="M178 145H130L100 115H60" />
        <path d="M178 160H120L96 184H60" />
        <path d="M178 190H140V250L120 270H80" />
        <path d="M302 145H350L380 115H420" />
        <path d="M302 175H400V230" />
        <path d="M302 205H340L370 235V290H420" />
        <path d="M199 118V80L220 59H300" />
        <path d="M244 118V70" />
        <path d="M244 242V290L270 316" />
        <path d="M214 242V300H150" />
      </g>
      {/* vias and pads */}
      <g>
        {[[60, 115], [60, 184], [80, 270], [420, 115], [400, 230], [420, 290], [300, 59], [244, 70], [150, 300], [270, 316]].map(([x, y]) => (
          <g key={`v${x}-${y}`}>
            <circle cx={x} cy={y} r="8" fill="#d9a66f" />
            <circle cx={x} cy={y} r="3.2" fill="#12301f" />
          </g>
        ))}
      </g>
      {/* SMD resistors */}
      <g>
        <rect x="350" y="60" width="44" height="18" rx="3" fill="#15211a" />
        <rect x="346" y="60" width="10" height="18" rx="2" fill="#d9a66f" />
        <rect x="388" y="60" width="10" height="18" rx="2" fill="#d9a66f" />
        <rect x="90" y="220" width="18" height="40" rx="3" fill="#15211a" />
        <rect x="90" y="216" width="18" height="10" rx="2" fill="#d9a66f" />
        <rect x="90" y="254" width="18" height="10" rx="2" fill="#d9a66f" />
      </g>
      {/* silkscreen */}
      <g fontFamily="IBM Plex Mono, monospace" fontSize="11" fill="#f6f7f3" opacity="0.85">
        <text x="186" y="112">U1</text>
        <text x="346" y="96">R4</text>
        <text x="62" y="236">C2</text>
        <text x="330" y="330">REV A · DFM OK</text>
      </g>
    </svg>
  );
}

/** Thin horizontal trace used as a section divider. */
export function TraceDivider({ className }: Props) {
  return (
    <svg viewBox="0 0 600 24" preserveAspectRatio="none" className={className} aria-hidden="true">
      <path d="M0 12H220L236 4H364L380 12H600" fill="none" stroke="currentColor" strokeWidth="2" />
      <circle cx="236" cy="4" r="3.5" fill="currentColor" />
      <circle cx="364" cy="4" r="3.5" fill="currentColor" />
    </svg>
  );
}

/** Small icons for service cards. */
export function ServiceIcon({ kind, className }: { kind: "fab" | "dfm" | "qc" | "pcba" | "print"; className?: string }) {
  const common = { fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };
  return (
    <svg viewBox="0 0 40 40" className={className} aria-hidden="true">
      {kind === "fab" && (
        <g {...common}>
          <rect x="5" y="9" width="30" height="22" rx="3" />
          <path d="M11 15h7l4 4h7M11 25h5" />
          <circle cx="29" cy="19" r="1.8" />
          <circle cx="16" cy="25" r="1.8" />
        </g>
      )}
      {kind === "dfm" && (
        <g {...common}>
          <circle cx="18" cy="18" r="9" />
          <path d="M25 25l8 8M14 18l3 3 5-6" />
        </g>
      )}
      {kind === "qc" && (
        <g {...common}>
          <path d="M8 20l8 8 16-16" />
          <rect x="4" y="4" width="32" height="32" rx="4" />
        </g>
      )}
      {kind === "print" && (
        <g {...common}>
          <path d="M6 8h28M10 8v6h20V8M20 14v6" />
          <path d="M17 20h6l-3 4z" />
          <path d="M9 34h22M12 34l3-8h10l3 8" />
        </g>
      )}
      {kind === "pcba" && (
        <g {...common}>
          <rect x="12" y="12" width="16" height="16" rx="2" />
          <path d="M16 12V7M20 12V7M24 12V7M16 33v-5M20 33v-5M24 33v-5M12 16H7M12 20H7M12 24H7M33 16h-5M33 20h-5M33 24h-5" />
        </g>
      )}
    </svg>
  );
}
