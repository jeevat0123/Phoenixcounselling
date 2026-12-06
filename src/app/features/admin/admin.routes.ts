import { Routes } from '@angular/router';
import { AdminRootComponent } from './admin-root.component';
import { ADMIN_PROVIDERS } from './admin.providers';
import { ChangePasswordPageComponent } from './auth/change-password-page.component';
import { CodePageComponent } from './auth/code-page.component';
import { LoginPageComponent } from './auth/login-page.component';
import { ClientNewPageComponent } from './clients/client-new-page.component';
import { ClientPageComponent } from './clients/client-page.component';
import { ClientsPageComponent } from './clients/clients-page.component';
import { freshPageGuard } from './core/fresh-page.guard';
import {
  adminGuard,
  pendingGuard,
  signedInGuard,
  signedOutGuard,
  temporaryPasswordGuard,
} from './core/guards';
import { AddPageComponent } from './sessions/add-page.component';
import { NotePageComponent, unsavedNoteGuard } from './sessions/note-page.component';
import { ShellComponent } from './shell/shell.component';
import { TodayPageComponent } from './today/today-page.component';

export const ADMIN_ROUTES: Routes = [
  {
    path: '',
    component: AdminRootComponent,
    providers: ADMIN_PROVIDERS,
    canActivate: [freshPageGuard],
    children: [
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
          import('./auth/setup-page.component').then((m) => m.SetupPageComponent),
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
          {
            path: 'clients',
            component: ClientsPageComponent,
            // Client names never go into titles or addresses, which the browser keeps in its history.
            children: [
              { path: '', title: 'Clients · Phoenix Admin', children: [] },
              {
                path: 'new',
                title: 'New client · Phoenix Admin',
                component: ClientNewPageComponent,
              },
              { path: ':id', title: 'Client · Phoenix Admin', component: ClientPageComponent },
            ],
          },
          {
            path: 'sessions/:id',
            title: 'Session note · Phoenix Admin',
            component: NotePageComponent,
            canDeactivate: [unsavedNoteGuard],
          },
          {
            path: 'add/note',
            title: 'Quick note · Phoenix Admin',
            component: AddPageComponent,
            data: { kind: 'note' },
          },
          {
            path: 'add/session',
            title: 'New session · Phoenix Admin',
            component: AddPageComponent,
            data: { kind: 'session' },
          },
          {
            path: 'more/accounts',
            title: 'Accounts · Phoenix Admin',
            loadComponent: () =>
              import('./manage/accounts-page.component').then((m) => m.AccountsPageComponent),
            canActivate: [adminGuard],
          },
          {
            path: 'more/log',
            title: 'Access log · Phoenix Admin',
            loadComponent: () =>
              import('./manage/access-log-page.component').then((m) => m.AccessLogPageComponent),
            canActivate: [adminGuard],
          },
          {
            path: 'more',
            title: 'More · Phoenix Admin',
            loadComponent: () =>
              import('./more/more-page.component').then((m) => m.MorePageComponent),
          },
        ],
      },
      { path: '**', redirectTo: '' },
    ],
  },
];
