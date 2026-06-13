import { useEffect, useState } from 'react';
import AppLayout, { type AppPage } from './layouts/AppLayout';
import Centers from './pages/Centers';
import Dashboard from './pages/Dashboard';
import ImportExcel from './pages/ImportExcel';
import ReviewErrors from './pages/ReviewErrors';
import RenewalImport from './pages/RenewalImport';
import Subscriptions from './pages/Subscriptions';

export default function App() {
  const [activePage, setActivePage] = useState<AppPage>('dashboard');

  useEffect(() => {
    function handleNavigate(event: Event) {
      const page = (event as CustomEvent<AppPage>).detail;
      setActivePage(page);
    }

    window.addEventListener('app:navigate', handleNavigate);
    return () => window.removeEventListener('app:navigate', handleNavigate);
  }, []);

  function renderPage() {
    switch (activePage) {
      case 'centers':
        return <Centers />;
      case 'subscriptions':
        return <Subscriptions />;
      case 'import-excel':
        return <ImportExcel />;
      case 'renewal-import':
        return <RenewalImport />;
      case 'review-errors':
        return <ReviewErrors />;
      case 'dashboard':
      default:
        return <Dashboard />;
    }
  }

  return (
    <AppLayout activePage={activePage} onNavigate={setActivePage}>
      {renderPage()}
    </AppLayout>
  );
}
