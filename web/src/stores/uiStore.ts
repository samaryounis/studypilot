// Small UI state that never comes from the server.
import { create } from "zustand";

type UiState = {
  /** A request is taking long: the free server is probably waking up. */
  waking: boolean;
  setWaking: (waking: boolean) => void;
};

export const useUiStore = create<UiState>((set) => ({
  waking: false,
  setWaking: (waking) => set({ waking }),
}));
