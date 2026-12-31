import { useState, useEffect } from 'react';
import { Outlet } from 'react-router';
import { AccountProvider } from '../../api/currentUser';
import Sidebar from './Sidebar';
import Topbar from './Topbar';
import GlobalSearch from '../common/GlobalSearch';

export default function AppLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault();
        setSearchOpen(true);
      }
    };

    window.addEventListener('keydown', handler);

    return () => {
      window.removeEventListener('keydown', handler);
    };
  }, []);

  return (
    <AccountProvider>
    <div className="flex h-screen overflow-hidden bg-slate-50">
      <Sidebar
        collapsed={collapsed}
        onToggle={() => setCollapsed(!collapsed)}
      />

      <div className="flex flex-col flex-1 min-w-0 overflow-hidden">
        <Topbar onSearchOpen={() => setSearchOpen(true)} />

        <main className="flex-1 overflow-y-auto">
          <Outlet />
        </main>
      </div>

      {searchOpen && (
        <GlobalSearch onClose={() => setSearchOpen(false)} />
      )}
    </div>
    </AccountProvider>
  );
}
