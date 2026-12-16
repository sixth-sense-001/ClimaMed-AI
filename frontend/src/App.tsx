import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./hooks/useAuthContext";
import { useHealthStatus } from "./hooks/useHealthStatus";
import { AppLayout } from "./layouts/AppLayout";
import { DashboardPage } from "./pages/DashboardPage";
import { DiseaseForecastPage } from "./pages/DiseaseForecastPage";
import { InventoryPage } from "./pages/InventoryPage";
import { MedicineDemandPage } from "./pages/MedicineDemandPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { RecommendationsPage } from "./pages/RecommendationsPage";

function AppRoutes() {
  const health = useHealthStatus();

  return (
    <Routes>
      <Route element={<AppLayout health={health} />}>
        <Route path="/" element={<DashboardPage health={health} />} />
        <Route path="/disease-forecast" element={<DiseaseForecastPage />} />
        <Route path="/medicine-demand" element={<MedicineDemandPage />} />
        <Route path="/inventory" element={<InventoryPage />} />
        <Route path="/recommendations" element={<RecommendationsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
