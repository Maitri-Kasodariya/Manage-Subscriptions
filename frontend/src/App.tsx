import { useEffect, useState } from 'react';
import AppLayout, { type AppPage } from './layouts/AppLayout';
import Centers from './pages/Centers';
import CreateRecord from './pages/CreateRecord';
import Dashboard from './pages/Dashboard';
import ExcelManagement from './pages/ExcelManagement';
import ExcelValidation from './pages/ExcelValidation';
import ReportGeneration from './pages/ReportGeneration';
import RenewalImport from './pages/RenewalImport';
import SubscriptionImport from './pages/SubscriptionImport';
import Subscriptions from './pages/Subscriptions';

export default function App() {
  const [activePage, setActivePage] = useState<AppPage>(() => {
    const page = new URLSearchParams(window.location.search).get('page') as AppPage | null;
    const allowedPages: AppPage[] = [
      'dashboard',
      'centers',
      'subscriptions',
      'subscription-import',
      'renewal-import',
      'excel-validation',
      'excel-management',
      'report-generation',
      'create-center',
      'create-subscription',
      'edit-center',
      'edit-subscription',
    ];
    return page && allowedPages.includes(page) ? page : 'dashboard';
  });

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
      case 'subscription-import':
        return <SubscriptionImport />;
      case 'renewal-import':
        return <RenewalImport />;
      case 'excel-validation':
        return <ExcelValidation />;
      case 'excel-management':
        return <ExcelManagement />;
      case 'report-generation':
        return <ReportGeneration />;
      case 'create-center':
        return <CreateRecord recordType="center" />;
      case 'create-subscription':
        return <CreateRecord recordType="subscription" />;
      case 'edit-center':
        return <CreateRecord recordType="center" mode="edit" recordId={new URLSearchParams(window.location.search).get('id') ?? ''} />;
      case 'edit-subscription':
        return <CreateRecord recordType="subscription" mode="edit" recordId={new URLSearchParams(window.location.search).get('id') ?? ''} />;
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
