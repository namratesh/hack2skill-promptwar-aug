import { useState } from 'react';
import { chatFreetext } from '@/lib/api';
import { useLearnerStore } from '@/store/learnerStore';

interface Props {
  nodeId: string | null;
  onTypingChange?: (typing: boolean) => void;
}

export default function FreeTextInput({ nodeId, onTypingChange }: Props) {
  const [message, setMessage] = useState('');
  const [typing, setTyping] = useState(false);

  const chatHistory = useLearnerStore((s) => s.chatHistory);
  const addChatMessage = useLearnerStore((s) => s.addChatMessage);
  const setTemplate = useLearnerStore((s) => s.setTemplate);
  const updateNodeStatus = useLearnerStore((s) => s.updateNodeStatus);

  function updateTyping(value: boolean) {
    setTyping(value);
    onTypingChange?.(value);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = message.trim();
    if (!trimmed || typing) return;

    const userMessage = { role: 'user' as const, text: trimmed, timestamp: Date.now() };
    const newHistory = [...chatHistory, userMessage];
    addChatMessage(userMessage);
    setMessage('');
    updateTyping(true);

    const res = await chatFreetext({
      node_id: nodeId,
      message: trimmed,
      history: newHistory,
    });

    addChatMessage({ role: 'assistant', text: res.reply, timestamp: Date.now() });
    if (res.template) setTemplate(res.template);
    if (res.node_status_update) {
      updateNodeStatus(res.node_status_update.id, res.node_status_update.status);
    }
    updateTyping(false);
  }

  return (
    <div className="bg-card">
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
