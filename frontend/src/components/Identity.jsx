// Original Repeatless SVGs. Shared cut corners and offset paths echo the brand's broken loop.
export function IdentityIcon({ name = "mark", size = 24, ...props }) {
  const shapes = {
    mark: (
      <>
        <path
          d="M7 5h9a7 7 0 0 1 0 14h-3l3-4h1a3 3 0 0 0 0-6H7z"
          fill="currentColor"
          stroke="none"
        />
        <path
          d="M17 27H8a7 7 0 0 1 0-14h3l-3 4H7a3 3 0 0 0 0 6h10z"
          fill="currentColor"
          stroke="none"
        />
      </>
    ),
    discover: (
      <>
        <path d="M6 12V7h5M21 7h5v5M26 21v5h-5M11 26H6v-5" />
        <path d="m19 11-8 5 3 5 8-5z" fill="currentColor" fillOpacity=".18" />
        <path d="m19 11-8 5 3 5 8-5z" />
        <circle cx="16.5" cy="16" r="1.5" fill="currentColor" stroke="none" />
      </>
    ),
    automations: (
      <>
        <path d="M6 8h8v7h12M14 15v10h7" />
        <path d="m22 11 4 4-4 4M18 22l3 3-3 3" />
        <circle cx="6" cy="8" r="3" fill="currentColor" stroke="none" />
        <circle cx="14" cy="15" r="2.5" fill="currentColor" stroke="none" />
      </>
    ),
    history: (
      <>
        <path d="M9 5h13l4 4v17H9z" fill="currentColor" fillOpacity=".08" />
        <path d="M9 5h13l4 4v17H9M5 10v17M14 12h7M14 17h7M14 22h3" />
        <path d="M22 5v5h4" />
      </>
    ),
    connections: (
      <>
        <path d="M12 7H7v18h5M20 7h5v18h-5M10 16h12" />
        <rect
          x="3"
          y="3"
          width="8"
          height="8"
          rx="2"
          fill="currentColor"
          stroke="none"
        />
        <rect
          x="21"
          y="21"
          width="8"
          height="8"
          rx="2"
          fill="currentColor"
          stroke="none"
        />
        <circle cx="16" cy="16" r="4" fill="currentColor" fillOpacity=".2" />
      </>
    ),
    sun: (
      <>
        <circle cx="16" cy="16" r="6" fill="currentColor" fillOpacity=".18" />
        <circle cx="16" cy="16" r="6" />
        <path d="M16 3v3M16 26v3M3 16h3M26 16h3M7 7l2 2M23 23l2 2M7 25l2-2M23 9l2-2" />
      </>
    ),
    moon: (
      <>
        <path
          d="M24 21A11 11 0 0 1 11 6a11 11 0 1 0 13 15Z"
          fill="currentColor"
          fillOpacity=".18"
        />
        <path d="M24 21A11 11 0 0 1 11 6a11 11 0 1 0 13 15ZM23 5v6M20 8h6" />
      </>
    ),
    system: (
      <>
        <rect x="4" y="6" width="24" height="17" rx="3" />
        <path d="M12 28h8M16 23v5M4 18h24" />
      </>
    ),
    rail: (
      <>
        <rect x="4" y="5" width="24" height="22" rx="4" />
        <path d="M12 5v22M18 12l4 4-4 4" />
      </>
    ),
    refresh: (
      <>
        <path d="M25 13A10 10 0 0 0 7 10l-3 4M7 19a10 10 0 0 0 18 3l3-4M4 7v7h7M28 25v-7h-7" />
      </>
    ),
    help: (
      <>
        <path d="M7 5h18v18l-6 4H7z" />
        <path d="M12 12a4 4 0 0 1 8 0c0 3-4 3-4 6" />
        <circle cx="16" cy="22" r="1" fill="currentColor" stroke="none" />
      </>
    ),
  };
  return (
    <svg
      viewBox="0 0 32 32"
      width={size}
      height={size}
      fill="none"
      stroke="currentColor"
      strokeWidth="1.65"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      {...props}
    >
      {shapes[name] || shapes.mark}
    </svg>
  );
}

export function OrbitArtwork() {
  return (
    <svg
      viewBox="0 0 200 72"
      fill="none"
      aria-hidden="true"
      className="orbit-art"
    >
      <path
        d="M-10 54h54c30 0 22-38 52-38h40c28 0 28 38 0 38H96c-30 0-22-38-52-38H-10"
        stroke="currentColor"
        strokeOpacity=".3"
      />
      <path
        d="M96 16h40c28 0 28 38 0 38h-14"
        stroke="currentColor"
        strokeWidth="2"
      />
      <circle cx="96" cy="16" r="5" fill="currentColor" />
      <path d="m128 49-6 5 6 5" stroke="currentColor" strokeWidth="2" />
    </svg>
  );
}
