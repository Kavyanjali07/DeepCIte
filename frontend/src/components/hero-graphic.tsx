export function HeroGraphic() {
  return (
    <figure className="hero-graphic" aria-label="Diagram showing a line connecting an answer point to a highlighted sentence on a web page">
      <svg viewBox="0 0 640 180" role="img" aria-hidden="true">
        {/* Left card: Answer point */}
        <rect x="10" y="28" width="224" height="124" rx="6" fill="var(--sheet)" stroke="var(--ink)" strokeWidth="1.5" />
        <text x="28" y="54" fontSize="11" fontWeight="700" letterSpacing="0.06em" fill="var(--good)">
          PROOF FOUND
        </text>
        <rect x="28" y="68" width="176" height="9" rx="2" fill="var(--ink)" opacity="0.85" />
        <rect x="28" y="85" width="152" height="9" rx="2" fill="var(--ink)" opacity="0.85" />
        <rect x="28" y="102" width="110" height="9" rx="2" fill="var(--ink)" opacity="0.45" />
        <text x="28" y="136" fontSize="12" fontWeight="600" fill="var(--ink-soft)">
          Answer point
        </text>

        {/* Animated connecting line */}
        <path
          className="proof-line-base"
          d="M 234 90 C 288 90, 314 96, 376 96"
          fill="none"
          stroke="var(--rule)"
          strokeWidth="2"
        />
        <path
          className="proof-line"
          d="M 234 90 C 288 90, 314 96, 376 96"
          fill="none"
          stroke="var(--ink)"
          strokeWidth="2.5"
          strokeLinecap="round"
        />
        <circle cx="234" cy="90" r="4.5" fill="var(--ink)" />
        <circle className="proof-dot" cx="376" cy="96" r="5" fill="var(--good)" />

        {/* Right card: Web page with highlighted sentence */}
        <rect x="376" y="18" width="254" height="144" rx="6" fill="var(--sheet)" stroke="var(--ink)" strokeWidth="1.5" />
        <line x1="376" y1="42" x2="630" y2="42" stroke="var(--rule)" strokeWidth="1" />
        <circle cx="392" cy="30" r="3.5" fill="var(--rule)" />
        <circle cx="404" cy="30" r="3.5" fill="var(--rule)" />
        <circle cx="416" cy="30" r="3.5" fill="var(--rule)" />
        <text x="430" y="34" fontSize="11" fill="var(--ink-soft)">
          source web page
        </text>
        <rect x="394" y="56" width="198" height="8" rx="2" fill="var(--rule)" />
        <rect x="394" y="71" width="172" height="8" rx="2" fill="var(--rule)" />
        {/* Highlighted exact sentence */}
        <rect className="proof-highlight" x="390" y="86" width="222" height="22" rx="3" fill="var(--marker)" />
        <rect x="396" y="93" width="208" height="8" rx="2" fill="var(--ink)" />
        <rect x="394" y="117" width="186" height="8" rx="2" fill="var(--rule)" />
        <rect x="394" y="132" width="144" height="8" rx="2" fill="var(--rule)" />
      </svg>
    </figure>
  );
}

