import { Routes } from '@angular/router';

/**
 * The private records area, at /admin. The production build, which is what gets deployed, swaps
 * this file for admin.mount.production.ts (see angular.json) until the API has a place to run.
 */
export const ADMIN_MOUNT: Routes = [
  { path: 'admin', loadChildren: () => import('./admin.routes').then((m) => m.ADMIN_ROUTES) },
];
