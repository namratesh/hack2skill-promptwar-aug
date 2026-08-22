import { useState } from 'react';
import { chatFreetext } from '@/lib/api';
import { useLearnerStore } from '@/store/learnerStore';

interface Props {
  nodeId: string | null;
}

interface ChatMessage {
  role: 'user' | 'assistant';
  text: string;
}

export default function FreeTextInput({ nodeId }: Props) {
  const [message, setMessage] = useState('');
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [typing, setTyping] = useState(false);

  const setTemplate = useLearnerStore((s) => s.setTemplate);
  const updateNodeStatus = useLearnerStore((s) => s.updateNodeStatus);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = message.trim();
    if (!trimmed || typing) return;

    const newHistory = [...messages, { role: 'user' as const, text: trimmed }];
    setMessages(newHistory);
    setMessage('');
    setTyping(true);

    const res = await chatFreetext({
      node_id: nodeId,
      message: trimmed,
      history: newHistory,
    });

    setMessages((prev) => [...prev, { role: 'assistant', text: res.reply }]);
    if (res.template) setTemplate(res.template);
    if (res.node_status_update) {
      updateNodeStatus(res.node_status_update.id, res.node_status_update.status);
    }
    setTyping(false);
  }

  return (
    <div className="border-t border-border bg-white">
      {messages.length > 0 && (
        <div className="max-h-40 overflow-y-auto px-4 pt-3 space-y-2">
          {messages.map((m, i) => (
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
          ))}
          {typing && (
            <div className="mr-auto max-w-[85%] bg-muted text-muted-foreground text-xs rounded-2xl rounded-bl-sm px-3 py-2 w-fit animate-pulse">
              Aether is typing…
            </div>
          )}
        </div>
      )}
      <form onSubmit={handleSubmit} className="flex items-center gap-2 p-3">
        <input
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          placeholder="Ask anything — e.g. What happens if my learning rate is too high?"
          className="flex-1 text-sm px-3 py-2.5 rounded-lg border border-border focus:outline-none focus:ring-2 focus:ring-blue-400"
        />
        <button
          type="submit"
          disabled={typing || !message.trim()}
          className="px-4 py-2.5 rounded-lg bg-gray-900 text-white text-sm font-semibold hover:bg-gray-700 transition-colors disabled:opacity-40"
        >
          Send
        </button>
      </form>
    </div>
  );
}
