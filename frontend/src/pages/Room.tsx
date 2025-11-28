import { useParams, useNavigate } from 'react-router-dom';
import { useEffect, useState, useRef, useCallback } from 'react';
import { CodeEditor } from '../components/CodeEditor';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000';

export function Room() {
  const { roomId } = useParams<{ roomId: string }>();
  const [code, setCode] = useState('');
  const [isConnected, setIsConnected] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const ws = useRef<WebSocket | null>(null);
  const navigate = useNavigate();
  const typingTimeout = useRef<number | null>(null);

  useEffect(() => {
    const loadInitial = async () => {
      if (!roomId) return;
      try {
        setIsLoading(true);
        await fetch(`${API_URL}/api/v1/rooms/rooms`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ roomId }),
        }); 
        
      } catch (err) {
        console.warn('Could not call create room endpoint (ok if already exists):', err);
      } finally {
        setIsLoading(false);
      }
    };
    loadInitial();
  }, [roomId]);

  // WebSocket lifecycle
  useEffect(() => {
    if (!roomId) return;
    const url = `${WS_URL.replace(/\/$/, '')}/ws/${roomId}`;
    const socket = new WebSocket(url);
    ws.current = socket;

    socket.onopen = () => {
      setIsConnected(true);
      console.log('WS open', url);
    };
    socket.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data);
        if (msg.type === 'init') {
          setCode(msg.code ?? '');
        } else if (msg.type === 'code_update') {
          setCode(msg.code ?? '');
        }
      } catch (e) {
        console.warn('Malformed WS message', e);
      }
    };
    socket.onclose = () => {
      setIsConnected(false);
      console.log('WS closed');
    };
    socket.onerror = (e) => console.error('WS error', e);

    return () => {
      try {
        socket.close();
      } catch (closeError) {
        console.error('Error closing WebSocket', closeError);
      }
      ws.current = null;
    };
  }, [roomId]);

  const sendCodeUpdate = useCallback((text: string) => {
    setCode(text);
    if (!ws.current || ws.current.readyState !== WebSocket.OPEN) return;
    if (typingTimeout.current) {
      window.clearTimeout(typingTimeout.current);
      typingTimeout.current = null;
    }
    
    typingTimeout.current = window.setTimeout(() => {
      ws.current!.send(JSON.stringify({ type: 'code_update', code: text }));
      typingTimeout.current = null;
    }, 300);
  }, []);

  if (isLoading) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '100vh' }}>
        <div>Loading room…</div>
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, height: '100vh', padding: 16 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <span>Room: {roomId}</span>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <span>{isConnected ? 'Connected' : 'Disconnected'}</span>
          <button
            onClick={() => navigate('/')}
            style={{ padding: '4px 8px', borderRadius: 4, border: '1px solid #ccc', cursor: 'pointer' }}
          >
            Leave
          </button>
        </div>
      </div>

      <div style={{ flex: 1, minHeight: 0 }}>
        <CodeEditor
          code={code}
          onChange={sendCodeUpdate}
          height="70vh"
        />
      </div>
    </div>
  );
}
