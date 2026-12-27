"use client";

/* ============================================
   EduMentorAI — Onboarding Progress Bar
   ============================================ */

interface ProgressBarProps {
  currentStep: number;
  totalSteps: number;
}

export default function ProgressBar({ currentStep, totalSteps }: ProgressBarProps) {
  const percentage = Math.round(((currentStep + 1) / totalSteps) * 100);

  return (
    <div className="w-full" role="progressbar" aria-valuenow={percentage} aria-valuemin={0} aria-valuemax={100}>
      {/* Step counter */}
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs font-medium text-surface-500">
          Step {currentStep + 1} of {totalSteps}
        </span>
        <span className="text-xs font-semibold text-primary-600">
          {percentage}%
        </span>
      </div>

      {/* Progress track */}
      <div className="h-2 rounded-full bg-surface-200 overflow-hidden">
        <div
          className="h-full rounded-full gradient-primary transition-all duration-500 ease-out"
          style={{ width: `${percentage}%` }}
        />
      </div>

      {/* Step dots */}
      <div className="flex justify-between mt-3 px-0.5">
        {Array.from({ length: totalSteps }).map((_, i) => (
          <div
            key={i}
            className={`
              w-2.5 h-2.5 rounded-full transition-all duration-300
              ${
                i < currentStep
                  ? "bg-primary-500 scale-100"
                  : i === currentStep
                  ? "bg-primary-500 scale-125 ring-4 ring-primary-500/20"
                  : "bg-surface-300 scale-100"
              }
            `}
          />
        ))}
      </div>
    </div>
  );
}
