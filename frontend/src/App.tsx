import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import type { ReactNode } from "react";
import { SimulationProvider } from "./context/SimulationContext";
import { ThemeProvider } from "./context/ThemeContext";
import { TourProvider } from "./context/TourContext";
import { AuthProvider } from "./hooks/useAuthContext";
import { useAuthContext } from "./hooks/useAuthContext";
import { useHealthStatus } from "./hooks/useHealthStatus";
import { AppLayout } from "./layouts/AppLayout";
import { DashboardPage } from "./pages/DashboardPage";
import { DiseaseForecastPage } from "./pages/DiseaseForecastPage";
import { InventoryPage } from "./pages/InventoryPage";
import { LoginPage } from "./pages/LoginPage";
import { MedicineDemandPage } from "./pages/MedicineDemandPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { RecommendationsPage } from "./pages/RecommendationsPage";
import { ReportsPage } from "./pages/ReportsPage";
import { SimulationPage } from "./pages/SimulationPage";

function RequireAuth({ children }: { children: ReactNode }) {
  const auth = useAuthContext();
  const location = useLocation();
  if (!auth.isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }
  return children;
}

function AppRoutes() {
  const health = useHealthStatus();

  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <RequireAuth>
            <SimulationProvider>
              <AppLayout health={health} />
            </SimulationProvider>
          </RequireAuth>
        }
      >
        <Route path="/" element={<DashboardPage health={health} />} />
        <Route path="/disease-forecast" element={<DiseaseForecastPage />} />
        <Route path="/medicine-demand" element={<MedicineDemandPage />} />
        <Route path="/inventory" element={<InventoryPage />} />
        <Route path="/recommendations" element={<RecommendationsPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/simulation" element={<SimulationPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}

export function App() {
  return (
    <AuthProvider>
      <ThemeProvider>
        <BrowserRouter>
          <TourProvider>
            <AppRoutes />
          </TourProvider>
        </BrowserRouter>
      </ThemeProvider>
    </AuthProvider>
  );
}

export default App;
