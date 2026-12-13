export function KaavalBrandMark({ className = "h-10 w-10" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 48 48"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      <path
        d="M24 4L8 10.5V22.4C8 32.5 14.8 41.3 24 44C33.2 41.3 40 32.5 40 22.4V10.5L24 4Z"
        fill="#0B1D33"
        stroke="#16B8A6"
        strokeWidth="2"
      />
      <path
        d="M24 10L13.5 14.3V22.2C13.5 29.4 18 35.8 24 38C30 35.8 34.5 29.4 34.5 22.2V14.3L24 10Z"
        fill="#123454"
        fillOpacity="0.85"
        stroke="#16B8A6"
        strokeOpacity="0.45"
        strokeWidth="1.2"
      />
      <circle cx="24" cy="20" r="2.6" fill="#16B8A6" />
      <circle cx="18.5" cy="27" r="2" fill="#F5F8FC" fillOpacity="0.9" />
      <circle cx="29.5" cy="27" r="2" fill="#F5F8FC" fillOpacity="0.9" />
      <path
        d="M24 22.6V29M22.2 21.6L19.6 25.4M25.8 21.6L28.4 25.4"
        stroke="#16B8A6"
        strokeWidth="1.5"
        strokeLinecap="round"
      />
    </svg>
  );
}
