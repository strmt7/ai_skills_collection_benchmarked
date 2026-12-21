---
name: react-flow-title-editor
description: Build or debug an editable React Flow node in TypeScript when title changes disappear, editing drags the canvas, handles disconnect or strict imports fail. Use for @xyflow/react projects with controlled nodes.
license: MIT
---

# Edit a node without moving it

Start with one node in the actual canvas. Identify the owner of the nodes array, the node's persisted type string and how updates reach that owner. Check the installed React Flow major version and TypeScript module settings. Keep the project's existing registry and styling conventions.

## Connect the editor

1. Define the node data shape and its literal type together. Import `Node`, `NodeProps` and `NodeTypes` as types. Keep components and hooks as runtime imports.
2. Register the component once at module scope. Match the registry key to the saved node type. Test loading a saved graph after renaming anything.
3. Choose one writer. The [controlled editor](examples/TaskNode.tsx) uses `updateNodeData` inside the canvas. Pass `nodes` and `onNodesChange` from the same owner to React Flow. If a separate store owns edits, change that store instead and feed its updated nodes back to the canvas.
4. Read the input value during the event. Merge only the changed field. Preserve sibling data, position and unrelated nodes. For a draft editor, specify when drafts commit and how cancel, blur and incoming changes interact.
5. Give the input an accessible label. Keep text selection separate from node dragging and canvas panning. The example uses the default `nodrag` and `nopan` classes. Match any custom interaction class names in the host.
6. Keep handles visible outside clipping containers. Assign stable IDs when several handles share a direction. Validate connections using the node and handle endpoints together. Two different nodes can have matching or absent handle IDs.

## Check the mounted canvas

Use the project's strict compiler and load the package stylesheet. The example uses React Flow 13, React 19 and a node such as `{ id: "a", type: "task", position: { x: 0, y: 0 }, data: { title: "Plan", editable: true } }`.

Edit one title, drag across the text and inspect the controlled nodes after the next render. Verify the title changed, the node stayed put and another node kept its original data. Check read-only rendering and selection separately. If resizing or reconnection matters, exercise those gestures and reopen the saved graph. A read-only label alone does not disable canvas gestures.
