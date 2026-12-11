import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AppProvider } from './context/AppContext';
import { useApp } from './context/useApp';
import { ToastContainer } from './components/ToastContainer';

import { LandingPage } from './pages/LandingPage';
import { Dashboard } from './pages/Dashboard';
import { NewInspection } from './pages/NewInspection';
import { InspectionProcessing } from './pages/InspectionProcessing';
import { InspectionResults } from './pages/InspectionResults';
import { InspectionHistory } from './pages/InspectionHistory';
import { Products } from './pages/Products';
import { ProductDetails } from './pages/ProductDetails';
import { Reports } from './pages/Reports';
import { Analytics } from './pages/Analytics';
import { Settings } from './pages/Settings';

function AppRoutes() {
  const { settings } = useApp();

  return (
    <div className={settings.compactTables ? 'compact-tables' : ''}>
      <Routes>
        <Route path="/" element={<LandingPage />} />

        <Route path="/app" element={<Dashboard />} />
        <Route path="/app/new-inspection" element={<NewInspection />} />
        <Route path="/app/processing" element={<InspectionProcessing />} />
        <Route path="/app/results" element={<Navigate to="/app/history" replace />} />
        <Route path="/app/results/:id" element={<InspectionResults />} />
        <Route path="/app/history" element={<InspectionHistory />} />
        <Route path="/app/products" element={<Products />} />
        <Route path="/app/products/:id" element={<ProductDetails />} />
        <Route path="/app/reports" element={<Reports />} />
        <Route path="/app/analytics" element={<Analytics />} />
        <Route path="/app/settings" element={<Settings />} />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      <ToastContainer />
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppProvider>
        <AppRoutes />
      </AppProvider>
    </BrowserRouter>
  );
}
