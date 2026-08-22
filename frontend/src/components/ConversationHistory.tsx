import { useLearnerStore } from '@/store/learnerStore';

interface Props {
  typing?: boolean;
}

/**
 * Always-visible conversation history for the free-text chat, backed by the
 * global store (`chatHistory`) instead of a component-local strip that was
 * hidden until the first message. Renders a placeholder when empty so the
 * history area has real, persistent presence in the left panel.
 */
export default function ConversationHistory({ typing = false }: Props) {
  const chatHistory = useLearnerStore((s) => s.chatHistory);

  return (
    <div className="border-t border-border bg-card px-4 pt-3">
      <div className="max-h-64 min-h-[4rem] overflow-y-auto space-y-2 pb-2">
        {chatHistory.length === 0 && !typing ? (
          <p className="text-xs text-muted-foreground italic py-2">
            No messages yet — ask a question below.
          </p>
        ) : (
          chatHistory.map((m, i) => (
            <div
              key={i}
              className={
                m.role === 'user'
                  ? 'ml-auto max-w-[85%] bg-blue-600 text-white text-xs rounded-2xl rounded-br-sm px-3 py-2 w-fit'
                  : 'mr-auto max-w-[85%] bg-muted text-foreground text-xs rounded-2xl rounded-bl-sm px-3 py-2 w-fit'
              }
            >
              {m.text}
            </div>
          ))
        )}
        {typing && (
          <div className="mr-auto max-w-[85%] bg-muted text-muted-foreground text-xs rounded-2xl rounded-bl-sm px-3 py-2 w-fit animate-pulse">
            Aether is typing…
          </div>
        )}
      </div>
    </div>
  );
}
