import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export function Home() {
  const [roomId, setRoomId] = useState('');
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);

  const createNewRoom = async () => {
    try {
      setLoading(true);
      const res = await fetch(`${API_URL}/api/v1/rooms/rooms`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({}),
      });
      if (!res.ok) throw new Error('Failed to create room');
      const data = await res.json();
      const id = data.roomId || data.room_id || data.id;
      if (!id) throw new Error('No roomId in response');
      navigate(`/room/${id}`);
    } catch (err) {
      console.error(err);
      alert('Could not create room. See console for details.');
    } finally {
      setLoading(false);
    }
  };

  const joinRoom = () => {
    if (!roomId.trim()) {
      alert('Please enter a room ID');
      return;
    }
    navigate(`/room/${roomId.trim()}`);
  };

  return (
    <div style={{ display: 'flex', justifyContent: 'center', padding: 16 }}>
      <div style={{ width: '100%', maxWidth: 800 }}>
        <h2 style={{ fontSize: 20, marginBottom: 16 }}>Pair Programming</h2>

        <button
          onClick={createNewRoom}
          disabled={loading}
          style={{
            width: '100%',
            padding: '8px 12px',
            marginBottom: 12,
            backgroundColor: '#3182ce',
            color: '#fff',
            border: 'none',
            borderRadius: 4,
            cursor: loading ? 'default' : 'pointer',
            opacity: loading ? 0.7 : 1,
          }}
        >
          {loading ? 'Creating…' : 'Create New Room'}
        </button>

        <h3 style={{ fontSize: 16, margin: '16px 0 8px' }}>Or join an existing room:</h3>
        <input
          placeholder="Enter Room ID"
          value={roomId}
          onChange={(e) => setRoomId(e.target.value)}
          style={{
            width: '100%',
            padding: '8px 12px',
            marginBottom: 8,
            boxSizing: 'border-box',
          }}
        />
        <button
          onClick={joinRoom}
          style={{
            width: '100%',
            padding: '8px 12px',
            backgroundColor: '#2c7a7b',
            color: '#fff',
            border: 'none',
            borderRadius: 4,
            cursor: 'pointer',
          }}
        >
          Join Room
        </button>
      </div>
    </div>
  );
}
