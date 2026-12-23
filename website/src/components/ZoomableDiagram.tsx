import React, {useState, useRef} from 'react';

interface Props {
  title?: string;
  children: React.ReactNode;
}

export default function ZoomableDiagram({
  title = 'Interactive Block Diagram (Drag to Pan, Buttons to Zoom)',
  children,
}: Props): React.ReactElement {
  const [scale, setScale] = useState<number>(1);
  const [pos, setPos] = useState<{x: number; y: number}>({x: 0, y: 0});
  const [fullscreen, setFullscreen] = useState<boolean>(false);
  const dragRef = useRef<{dragging: boolean; startX: number; startY: number}>({dragging: false, startX: 0, startY: 0});

  const onMouseDown = (e: React.MouseEvent) => {
    dragRef.current = {dragging: true, startX: e.clientX - pos.x, startY: e.clientY - pos.y};
  };
  const onMouseMove = (e: React.MouseEvent) => {
    if (!dragRef.current.dragging) return;
    setPos({x: e.clientX - dragRef.current.startX, y: e.clientY - dragRef.current.startY});
  };
  const onMouseUp = () => { dragRef.current.dragging = false; };

  const containerStyle: React.CSSProperties = fullscreen
    ? {position: 'fixed', inset: 16, zIndex: 9999, background: '#090e1a', display: 'flex', flexDirection: 'column'}
    : {};

  return (
    <div className="zoom-diagram-card" style={containerStyle}>
      <div className="zoom-diagram-toolbar">
        <span><strong>{title}</strong></span>
        <div className="zoom-diagram-btns">
          <button type="button" onClick={() => setScale((s) => Math.max(0.5, Number((s - 0.2).toFixed(2))))}>- Zoom Out</button>
          <button type="button" onClick={() => { setScale(1); setPos({x: 0, y: 0}); }}>Reset ({Math.round(scale * 100)}%)</button>
          <button type="button" onClick={() => setScale((s) => Math.min(2.8, Number((s + 0.2).toFixed(2))))}>+ Zoom In</button>
          <button type="button" onClick={() => setFullscreen((f) => !f)}>{fullscreen ? 'Exit Fullscreen' : 'Fullscreen'}</button>
        </div>
      </div>
      <div
        className="zoom-diagram-viewport"
        style={fullscreen ? {flex: 1} : {}}
        onMouseDown={onMouseDown}
        onMouseMove={onMouseMove}
        onMouseUp={onMouseUp}
        onMouseLeave={onMouseUp}>
        <div style={{
          transform: `translate(${pos.x}px, ${pos.y}px) scale(${scale})`,
          transformOrigin: 'center center',
          transition: dragRef.current.dragging ? 'none' : 'transform 0.12s ease',
          width: '100%',
        }}>
          {children}
        </div>
      </div>
    </div>
  );
}