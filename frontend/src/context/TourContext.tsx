import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type ReactNode,
} from "react";

interface TourContextValue {
  /** Increments each time the tour is requested — GuidedTour reacts to it. */
  tourNonce: number;
  /** Start (or restart) the guided tour from step 1. */
  startTour: () => void;
}

const TourContext = createContext<TourContextValue>({
  tourNonce: 0,
  startTour: () => {},
});

export function TourProvider({ children }: { children: ReactNode }) {
  const [tourNonce, setTourNonce] = useState(0);
  const startTour = useCallback(() => setTourNonce((n) => n + 1), []);
  const value = useMemo(
    () => ({ tourNonce, startTour }),
    [tourNonce, startTour],
  );
  return <TourContext.Provider value={value}>{children}</TourContext.Provider>;
}

export function useGuidedTour(): TourContextValue {
  return useContext(TourContext);
}
