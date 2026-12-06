import { Routes } from '@angular/router';
import { pendingGuard, signedInGuard, signedOutGuard, temporaryPasswordGuard } from './core/guards';
import { ChangePasswordPageComponent } from './features/auth/change-password-page.component';
import { CodePageComponent } from './features/auth/code-page.component';
import { LoginPageComponent } from './features/auth/login-page.component';
import { ClientsPageComponent } from './features/clients/clients-page.component';
import { ShellComponent } from './features/shell/shell.component';
import { TodayPageComponent } from './features/today/today-page.component';

export const routes: Routes = [
  {
    path: 'login',
    title: 'Sign in · Phoenix Admin',
    component: LoginPageComponent,
    canActivate: [signedOutGuard],
  },
  {
    path: 'mfa',
    title: 'Code · Phoenix Admin',
    component: CodePageComponent,
    canActivate: [pendingGuard('code')],
  },
  {
    path: 'mfa/setup',
    title: 'Set up · Phoenix Admin',
    // Loaded only when needed, because of the QR code library.
    loadComponent: () =>
      import('./features/auth/setup-page.component').then((m) => m.SetupPageComponent),
    canActivate: [pendingGuard('setup')],
  },
  {
    path: 'change-password',
    title: 'New password · Phoenix Admin',
    component: ChangePasswordPageComponent,
    canActivate: [temporaryPasswordGuard],
  },
  {
    path: '',
    component: ShellComponent,
    canActivate: [signedInGuard],
    children: [
      { path: '', title: 'Today · Phoenix Admin', component: TodayPageComponent },
      { path: 'clients', title: 'Clients · Phoenix Admin', component: ClientsPageComponent },
      {
        path: 'more',
        title: 'More · Phoenix Admin',
        loadComponent: () =>
          import('./features/more/more-page.component').then((m) => m.MorePageComponent),
      },
    ],
  },
  { path: '**', redirectTo: '' },
];
