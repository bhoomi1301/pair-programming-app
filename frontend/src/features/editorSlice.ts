import { createSlice } from "@reduxjs/toolkit";
import type { PayloadAction } from "@reduxjs/toolkit";

type EditorState = {
  roomId: string | null;
  code: string;
  suggestions: string[];
};

const initialState: EditorState = {
  roomId: null,
  code: "",
  suggestions: []
};

const slice = createSlice({
  name: "editor",
  initialState,
  reducers: {
    setRoom(state, action: PayloadAction<string | null>) {
      state.roomId = action.payload;
    },
    setCode(state, action: PayloadAction<string>) {
      state.code = action.payload;
    },
    applyRemoteCode(state, action: PayloadAction<string>) {
      state.code = action.payload;
    },
    setSuggestions(state, action: PayloadAction<string[]>) {
      state.suggestions = action.payload;
    },
    clearSuggestions(state) {
      state.suggestions = [];
    }
  }
});

export const { setRoom, setCode, applyRemoteCode, setSuggestions, clearSuggestions } = slice.actions;
export default slice.reducer;
