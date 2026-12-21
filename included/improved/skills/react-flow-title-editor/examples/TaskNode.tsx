import { memo } from "react";
import { Handle, NodeResizer, Position, useReactFlow } from "@xyflow/react";
import type { Node, NodeProps, NodeTypes } from "@xyflow/react";

export type Task = Node<{ title: string; editable: boolean }, "task">;

export const TaskNode = memo(function TaskNode({ id, data, selected }: NodeProps<Task>) {
  const { updateNodeData } = useReactFlow<Task>();
  return (
    <>
      <NodeResizer isVisible={data.editable && selected} minWidth={180} minHeight={70} />
      <Handle type="target" position={Position.Top} />
      <div style={{ padding: 16, minWidth: 140 }}>
        {data.editable ? (
          <label>
            Task title
            <input
              className="nodrag nopan"
              value={data.title}
              onChange={event => updateNodeData(id, { title: event.currentTarget.value })}
            />
          </label>
        ) : (
          <span>{data.title}</span>
        )}
      </div>
      <Handle type="source" position={Position.Bottom} />
    </>
  );
});

export const nodeTypes = { task: TaskNode } satisfies NodeTypes;
