interface Props {
  message?: string;
  onRetry: () => void;
}

export default function ErrorState({ message = 'Something went wrong.', onRetry }: Props) {
  return (
    <div
      role="alert"
      className="flex flex-col items-center gap-3 text-center rounded-xl border-2 border-amber-300 bg-amber-50 px-4 py-6"
    >
      <span className="text-2xl" aria-hidden="true">
        ⚠️
      </span>
      <p className="text-sm text-amber-800">{message}</p>
      <button
        type="button"
        onClick={onRetry}
        className="px-4 py-2 rounded-lg bg-amber-600 text-white text-sm font-semibold hover:bg-amber-700 transition-colors"
      >
        Retry
      </button>
    </div>
  );
}
