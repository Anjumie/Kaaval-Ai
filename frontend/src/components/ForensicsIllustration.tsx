export function ForensicsIllustration() {
  return (
    <div
      className="relative overflow-hidden rounded-xl border border-[#123454] bg-[#0B1D33]/80 p-4"
      aria-hidden="true"
    >
      <svg
        viewBox="0 0 460 156"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="h-auto w-full"
      >
        <defs>
          <pattern
            id="forensics-grid"
            width="20"
            height="20"
            patternUnits="userSpaceOnUse"
          >
            <path
              d="M 20 0 L 0 0 0 20"
              fill="none"
              stroke="#123454"
              strokeWidth="0.8"
            />
          </pattern>
          <linearGradient id="path-glow" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#16B8A6" stopOpacity="0.2" />
            <stop offset="50%" stopColor="#16B8A6" stopOpacity="0.85" />
            <stop offset="100%" stopColor="#8FA3B8" stopOpacity="0.3" />
          </linearGradient>
        </defs>

        <rect width="460" height="156" rx="8" fill="#071426" />
        <rect width="460" height="156" rx="8" fill="url(#forensics-grid)" />

        {/* Communication and evidence paths */}
        <path
          d="M52 108 C 110 108, 120 48, 178 48 C 230 48, 232 94, 286 94 C 334 94, 350 46, 408 46"
          stroke="url(#path-glow)"
          strokeWidth="1.6"
        />
        <path
          d="M52 52 C 118 52, 130 112, 198 112 C 254 112, 266 56, 326 56 C 362 56, 376 106, 408 106"
          stroke="#123454"
          strokeWidth="1.4"
          strokeDasharray="4 4"
        />
        <line x1="178" y1="48" x2="198" y2="112" stroke="#16B8A6" strokeOpacity="0.35" strokeWidth="1.2" />
        <line x1="286" y1="94" x2="326" y2="56" stroke="#16B8A6" strokeOpacity="0.4" strokeWidth="1.2" />

        {/* Outer custody nodes */}
        <circle cx="52" cy="52" r="5" fill="#123454" stroke="#8FA3B8" strokeWidth="1.5" />
        <circle cx="52" cy="108" r="6" fill="#0B1D33" stroke="#16B8A6" strokeWidth="1.8" />
        <circle cx="178" cy="48" r="7" fill="#0B1D33" stroke="#16B8A6" strokeWidth="2" />
        <circle cx="198" cy="112" r="5" fill="#123454" stroke="#8FA3B8" strokeWidth="1.5" />
        <circle cx="286" cy="94" r="7" fill="#0B1D33" stroke="#16B8A6" strokeWidth="2" />
        <circle cx="326" cy="56" r="5" fill="#123454" stroke="#8FA3B8" strokeWidth="1.5" />
        <circle cx="408" cy="46" r="6" fill="#0B1D33" stroke="#16B8A6" strokeWidth="1.8" />
        <circle cx="408" cy="106" r="5" fill="#123454" stroke="#8FA3B8" strokeWidth="1.5" />

        {/* Central verification shield node */}
        <g transform="translate(216, 62)">
          <path
            d="M14 0L2 4.8V13.8C2 21.4 7 28 14 30C21 28 26 21.4 26 13.8V4.8L14 0Z"
            fill="#0B1D33"
            stroke="#16B8A6"
            strokeWidth="1.8"
          />
          <path
            d="M9.5 14.5L12.6 17.6L18.8 11.4"
            stroke="#16B8A6"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </g>

        {/* Subtle telemetry labels */}
        <text x="20" y="140" fill="#8FA3B8" fontSize="9.5" fontFamily="monospace">
          HASH-CHAIN · TIMELINE GRAPH · INDICATOR VERIFICATION
        </text>
      </svg>
    </div>
  );
}
