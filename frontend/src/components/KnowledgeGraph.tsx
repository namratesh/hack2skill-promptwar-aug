import { useMemo, useCallback } from 'react';
import ReactFlow, {
  Background,
  Controls,
  Handle,
  Position,
  type Edge as RFEdge,
  type Node as RFNode,
  type NodeProps,
  MarkerType,
} from 'reactflow';
import 'reactflow/dist/style.css';
import { useLearnerStore } from '@/store/learnerStore';
import type { NodeStatus } from '@/types/api';
import { cn } from '@/lib/utils';

const STATUS_STYLES: Record<NodeStatus, { bg: string; border: string; text: string; label: string }> = {
  locked: { bg: 'bg-gray-200', border: 'border-gray-400', text: 'text-gray-600', label: 'Undiagnosed' },
  gap: { bg: 'bg-red-100', border: 'border-red-500', text: 'text-red-700', label: 'Gap' },
  in_progress: {
    bg: 'bg-yellow-100',
    border: 'border-yellow-500',
    text: 'text-yellow-700',
    label: 'In Progress',
  },
  mastered: { bg: 'bg-green-100', border: 'border-green-500', text: 'text-green-700', label: 'Mastered' },
  recommended: { bg: 'bg-blue-100', border: 'border-blue-500', text: 'text-blue-700', label: 'Recommended' },
};

function CurriculumNode({
  data,
}: NodeProps<{ label: string; status: NodeStatus; shakeKey: number; popKey: number }>) {
  const s = STATUS_STYLES[data.status];
  return (
    <div
      key={
        data.status === 'gap'
          ? `shake-${data.shakeKey}`
          : data.status === 'mastered'
            ? `pop-${data.popKey}`
            : undefined
      }
      className={cn(
        'rounded-lg border-2 px-3 py-2 shadow-sm min-w-[140px] text-center transition-all duration-300',
        s.bg,
        s.border,
        s.text,
        data.status === 'gap' && 'animate-shake',
        data.status === 'mastered' && 'animate-node-pop',
        data.status === 'recommended' && 'shadow-blue-400 shadow-lg animate-pulse-glow',
      )}
      data-testid={`graph-node-${data.status}`}
    >
      <Handle type="target" position={Position.Left} className="!bg-gray-400" />
      <div className="text-xs font-semibold leading-tight">{data.label}</div>
      <div className="text-[10px] uppercase tracking-wide opacity-70 mt-0.5">{s.label}</div>
      <Handle type="source" position={Position.Right} className="!bg-gray-400" />
    </div>
  );
}

const nodeTypes = { curriculum: CurriculumNode };

/** Simple BFS-level auto-layout — no external layout lib needed. */
function layoutNodes(
  nodes: { id: string; label: string; status: NodeStatus }[],
  edges: { source: string; target: string }[],
): RFNode[] {
  const incoming = new Map<string, number>();
  nodes.forEach((n) => incoming.set(n.id, 0));
  edges.forEach((e) => {
    if (incoming.has(e.target)) incoming.set(e.target, (incoming.get(e.target) ?? 0) + 1);
  });

  const childrenOf = new Map<string, string[]>();
  edges.forEach((e) => {
    if (!childrenOf.has(e.source)) childrenOf.set(e.source, []);
    childrenOf.get(e.source)!.push(e.target);
  });

  const level = new Map<string, number>();
  const roots = nodes.filter((n) => (incoming.get(n.id) ?? 0) === 0);
  const queue: { id: string; lvl: number }[] = roots.map((r) => ({ id: r.id, lvl: 0 }));
  const visited = new Set<string>();
  while (queue.length) {
    const { id, lvl } = queue.shift()!;
    if (visited.has(id) && (level.get(id) ?? 0) >= lvl) continue;
    visited.add(id);
    level.set(id, Math.max(level.get(id) ?? 0, lvl));
    (childrenOf.get(id) ?? []).forEach((c) => queue.push({ id: c, lvl: lvl + 1 }));
  }
  // Any disconnected nodes default to level 0
  nodes.forEach((n) => {
    if (!level.has(n.id)) level.set(n.id, 0);
  });

  const perLevelCount = new Map<number, number>();
  return nodes.map((n) => {
    const lvl = level.get(n.id) ?? 0;
    const idx = perLevelCount.get(lvl) ?? 0;
    perLevelCount.set(lvl, idx + 1);
    return {
      id: n.id,
      type: 'curriculum',
      position: { x: lvl * 220 + 20, y: idx * 110 + 20 },
      data: { label: n.label, status: n.status, shakeKey: 0 },
    };
  });
}

export default function KnowledgeGraph() {
  const nodes = useLearnerStore((s) => s.nodes);
  const edges = useLearnerStore((s) => s.edges);
  const recommendedNextNodeId = useLearnerStore((s) => s.recommendedNextNodeId);
  const misconceptionTimestamp = useLearnerStore((s) => s.misconceptionTimestamp);
  const masteryTimestamp = useLearnerStore((s) => s.masteryTimestamp);
  const setLoading = useLearnerStore((s) => s.setLoading);

  const rfNodes: RFNode[] = useMemo(() => {
    const laid = layoutNodes(nodes, edges);
    return laid.map((n) => {
      // Visually promote whichever node is currently recommended, even if
      // its raw status hasn't been flipped to 'recommended' yet — the
      // contract only updates node_status_update for the node just
      // answered, not the next one, so on repeat loops (2nd, 3rd lesson)
      // the newly recommended node would otherwise stay grey.
      const isRecommended = recommendedNextNodeId && n.id === recommendedNextNodeId;
      const status = isRecommended && n.data.status === 'locked' ? 'recommended' : n.data.status;
      return {
        ...n,
        data: {
          ...n.data,
          status,
          shakeKey: misconceptionTimestamp ?? 0,
          popKey: masteryTimestamp ?? 0,
        },
      };
    });
  }, [nodes, edges, misconceptionTimestamp, masteryTimestamp, recommendedNextNodeId]);

  const rfEdges: RFEdge[] = useMemo(
    () =>
      edges.map((e) => {
        const isRecommendedPath = recommendedNextNodeId && e.target === recommendedNextNodeId;
        return {
          id: `${e.source}-${e.target}`,
          source: e.source,
          target: e.target,
          animated: !!isRecommendedPath,
          style: isRecommendedPath
            ? { stroke: '#3b82f6', strokeWidth: 2.5, strokeDasharray: '6 4', filter: 'drop-shadow(0 0 4px #60a5fa)' }
            : { stroke: '#cbd5e1', strokeWidth: 1.5 },
          markerEnd: isRecommendedPath
            ? { type: MarkerType.ArrowClosed, color: '#3b82f6' }
            : { type: MarkerType.ArrowClosed, color: '#cbd5e1' },
        };
      }),
    [edges, recommendedNextNodeId],
  );

  // Exposed for future click-to-select wiring by App.tsx via node id data attr;
  // App.tsx reads clicks through onNodeClick below and looks up node.id directly.
  const onNodeClick = useCallback(
    (_: unknown, node: RFNode) => {
      window.dispatchEvent(new CustomEvent('aether:node-click', { detail: node.id }));
    },
    [setLoading],
  );

  if (nodes.length === 0) {
    return (
      <div className="h-full w-full flex items-center justify-center text-muted-foreground text-sm border border-dashed border-border rounded-xl bg-muted/40">
        Your knowledge map will appear here after Question 2.
      </div>
    );
  }

  return (
    <div className="h-full w-full rounded-xl border border-border overflow-hidden bg-card">
      <ReactFlow
        nodes={rfNodes}
        edges={rfEdges}
        nodeTypes={nodeTypes}
        onNodeClick={onNodeClick}
        fitView
        fitViewOptions={{ padding: 0.3, duration: 800 }}
        proOptions={{ hideAttribution: true }}
        nodesDraggable={false}
        nodesConnectable={false}
        elementsSelectable
      >
        <Background gap={16} size={1} color="#e5e7eb" />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
}
