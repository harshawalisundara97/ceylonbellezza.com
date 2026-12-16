import { AlertCircle, RotateCw } from "lucide-react";
import Button from "./Button";

export default function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="flex flex-col items-start gap-3 rounded-lg border border-danger/20 bg-danger-light/60 p-5 sm:flex-row sm:items-center">
      <AlertCircle className="h-5 w-5 shrink-0 text-danger" aria-hidden />
      <p className="flex-1 text-sm text-ink" role="alert">
        {message}
      </p>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          <RotateCw className="h-3.5 w-3.5" aria-hidden />
          Try again
        </Button>
      )}
    </div>
  );
}
