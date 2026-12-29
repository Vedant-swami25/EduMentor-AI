/* ============================================
   EduMentorAI — Loading Spinner
   ============================================ */

interface LoadingSpinnerProps {
  size?: "sm" | "md" | "lg" | "xl";
  label?: string;
  className?: string;
}

const sizeClasses = {
  sm: "w-5 h-5",
  md: "w-8 h-8",
  lg: "w-12 h-12",
  xl: "w-16 h-16",
};

export default function LoadingSpinner({
  size = "md",
  label,
  className = "",
}: LoadingSpinnerProps) {
  return (
    <div className={`flex flex-col items-center justify-center gap-3 ${className}`} role="status">
      <div className="relative">
        <div
          className={`
            ${sizeClasses[size]}
            rounded-full border-[3px] border-surface-200 dark:border-white/10
          `}
        />
        <div
          className={`
            absolute inset-0
            ${sizeClasses[size]}
            rounded-full border-[3px] border-transparent border-t-[#d4af37]
            animate-spin
          `}
        />
      </div>
      {label && (
        <p className="text-sm text-surface-500 animate-pulse-soft">{label}</p>
      )}
      <span className="sr-only">{label || "Loading…"}</span>
    </div>
  );
}
