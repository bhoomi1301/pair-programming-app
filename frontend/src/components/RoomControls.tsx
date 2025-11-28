import { useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import { setRoom } from "../features/editorSlice";
import type { RootState } from "../store/store";

export default function RoomControls() {
  const dispatch = useDispatch();
  const roomId = useSelector((s: RootState) => s.editor.roomId);
  const [inputRoom, setInputRoom] = useState("");

  async function createRoom() {
    try {
      const res = await fetch("http://localhost:8000/api/v1/rooms", { method: "POST" });
      if (!res.ok) throw new Error("Failed to create room");
      const data = await res.json();
      dispatch(setRoom(data.roomId));
    } catch (e) {
      alert("Could not create room: " + (e as Error).message);
    }
  }

  function joinRoom() {
    if (inputRoom.trim()) dispatch(setRoom(inputRoom.trim()));
  }

  return (
    <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 12 }}>
      <button onClick={createRoom}>Create Room</button>
      <input value={inputRoom} onChange={(e) => setInputRoom(e.target.value)} placeholder="Paste room id to join" />
      <button onClick={joinRoom}>Join</button>
      <div style={{ marginLeft: 12, fontSize: 12 }}>{roomId ? `Room: ${roomId}` : "Not connected"}</div>
    </div>
  );
}
