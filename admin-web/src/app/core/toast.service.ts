import { Injectable, signal } from '@angular/core';

export interface Toast {
  id: number;
  message: string;
  undo?: () => void;
}

const SHOWN_FOR_MS = 6000;

/** Short messages at the bottom of the screen, optionally with a way to undo what was done. */
@Injectable({ providedIn: 'root' })
export class ToastService {
  readonly toasts = signal<Toast[]>([]);
  private nextId = 0;

  show(message: string, undo?: () => void): void {
    const id = ++this.nextId;
    this.toasts.update((list) => [...list, { id, message, undo }]);
    setTimeout(() => this.dismiss(id), SHOWN_FOR_MS);
  }

  undo(toast: Toast): void {
    this.dismiss(toast.id);
    toast.undo?.();
  }

  dismiss(id: number): void {
    this.toasts.update((list) => list.filter((toast) => toast.id !== id));
  }

  clear(): void {
    this.toasts.set([]);
  }
}
