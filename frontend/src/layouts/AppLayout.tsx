import AssessmentIcon from '@mui/icons-material/Assessment';
import BusinessIcon from '@mui/icons-material/Business';
import CompareArrowsIcon from '@mui/icons-material/CompareArrows';
import DashboardIcon from '@mui/icons-material/Dashboard';
import GridOnIcon from '@mui/icons-material/GridOn';
import MenuIcon from '@mui/icons-material/Menu';
import PictureAsPdfIcon from '@mui/icons-material/PictureAsPdf';
import RuleIcon from '@mui/icons-material/Rule';
import UploadFileIcon from '@mui/icons-material/UploadFile';
import {
  AppBar,
  Box,
  Drawer,
  IconButton,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Toolbar,
  Typography,
} from '@mui/material';
import { useState, type ReactNode } from 'react';

export type AppPage =
  | 'dashboard'
  | 'centers'
  | 'subscriptions'
  | 'subscription-import'
  | 'renewal-import'
  | 'excel-validation'
  | 'excel-management'
  | 'report-generation'
  | 'create-center'
  | 'create-subscription'
  | 'edit-center'
  | 'edit-subscription';

type NavigationItem = {
  id: AppPage;
  label: string;
  icon: ReactNode;
};

const drawerWidth = 248;

const navigationItems: NavigationItem[] = [
  { id: 'dashboard', label: 'Dashboard', icon: <DashboardIcon /> },
  { id: 'centers', label: 'Centers', icon: <BusinessIcon /> },
  { id: 'subscriptions', label: 'Subscriptions', icon: <AssessmentIcon /> },
  { id: 'subscription-import', label: 'Subscription Import', icon: <UploadFileIcon /> },
  { id: 'renewal-import', label: 'Renewal Import', icon: <CompareArrowsIcon /> },
  { id: 'excel-validation', label: 'Excel Validation', icon: <RuleIcon /> },
  { id: 'excel-management', label: 'Excel Management', icon: <GridOnIcon /> },
  { id: 'report-generation', label: 'Report Generation', icon: <PictureAsPdfIcon /> },
];

const pageLabels: Record<AppPage, string> = {
  dashboard: 'Dashboard',
  centers: 'Centers',
  subscriptions: 'Subscriptions',
  'subscription-import': 'Subscription Import',
  'renewal-import': 'Renewal Import',
  'excel-validation': 'Excel Validation',
  'excel-management': 'Excel Management',
  'report-generation': 'Report Generation',
  'create-center': 'Create Center',
  'create-subscription': 'Create Subscription',
  'edit-center': 'Edit Center',
  'edit-subscription': 'Edit Subscription',
};

type AppLayoutProps = {
  activePage: AppPage;
  children: ReactNode;
  onNavigate: (page: AppPage) => void;
};

export default function AppLayout({ activePage, children, onNavigate }: AppLayoutProps) {
  const [mobileOpen, setMobileOpen] = useState(false);

  function handleNavigate(page: AppPage) {
    onNavigate(page);
    setMobileOpen(false);
  }

  const drawer = (
    <Box sx={{ height: '100%', bgcolor: '#17202a', color: '#fff' }}>
      <Box sx={{ px: 2.5, py: 2.25 }}>
        <Typography variant="h6">Manage Subscriptions</Typography>
        <Typography variant="body2" sx={{ color: 'rgba(255,255,255,0.68)' }}>
          Local operations
        </Typography>
      </Box>
      <List sx={{ px: 1 }}>
        {navigationItems.map((item) => (
          <ListItemButton
            key={item.id}
            selected={activePage === item.id}
            onClick={() => handleNavigate(item.id)}
            sx={{
              borderRadius: 1,
              mb: 0.5,
              color: '#fff',
              '&.Mui-selected': {
                bgcolor: '#2f80ed',
                color: '#fff',
              },
              '&.Mui-selected:hover': {
                bgcolor: '#256ec9',
              },
              '&:hover': {
                bgcolor: 'rgba(255,255,255,0.1)',
              },
            }}
          >
            <ListItemIcon sx={{ color: 'inherit', minWidth: 40 }}>{item.icon}</ListItemIcon>
            <ListItemText primary={item.label} />
          </ListItemButton>
        ))}
      </List>
    </Box>
  );

  return (
    <Box sx={{ display: 'flex', minHeight: '100vh', bgcolor: '#f4f6f8' }}>
      <AppBar
        position="fixed"
        color="default"
        elevation={1}
        sx={{
          width: { md: `calc(100% - ${drawerWidth}px)` },
          ml: { md: `${drawerWidth}px` },
        }}
      >
        <Toolbar>
          <IconButton
            color="inherit"
            edge="start"
            onClick={() => setMobileOpen((open) => !open)}
            sx={{ display: { md: 'none' }, mr: 1 }}
          >
            <MenuIcon />
          </IconButton>
          <Typography variant="h6" component="h1">
            {pageLabels[activePage]}
          </Typography>
        </Toolbar>
      </AppBar>

      <Box component="nav" sx={{ width: { md: drawerWidth }, flexShrink: { md: 0 } }}>
        <Drawer
          variant="temporary"
          open={mobileOpen}
          onClose={() => setMobileOpen(false)}
          ModalProps={{ keepMounted: true }}
          sx={{
            display: { xs: 'block', md: 'none' },
            '& .MuiDrawer-paper': { boxSizing: 'border-box', width: drawerWidth },
          }}
        >
          {drawer}
        </Drawer>
        <Drawer
          variant="permanent"
          sx={{
            display: { xs: 'none', md: 'block' },
            '& .MuiDrawer-paper': { boxSizing: 'border-box', width: drawerWidth },
          }}
          open
        >
          {drawer}
        </Drawer>
      </Box>

      <Box component="main" sx={{ flexGrow: 1, minWidth: 0 }}>
        <Toolbar />
        <Box sx={{ p: { xs: 2, md: 3 } }}>{children}</Box>
      </Box>
    </Box>
  );
}
